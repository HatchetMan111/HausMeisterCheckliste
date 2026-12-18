from __future__ import annotations

import io
import os
import sqlite3
import zipfile
from pathlib import Path
from datetime import date, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db, reinitialize
from ..models import Task, TaskCompletion, TaskInstance
from ..services import recurrence, scheduler

router = APIRouter(prefix="/api/maintenance", tags=["maintenance"])


def serialize_instance(inst: TaskInstance, status: str) -> dict:
    task = inst.task
    window_end = None
    if task.schedule_type == "annual_window":
        _, window_end_dt = recurrence.window_bounds(task, inst.year)
        window_end = window_end_dt.isoformat()
    return {
        "instance_id": inst.id,
        "task_id": task.id,
        "slug": task.slug,
        "title": task.title,
        "description": task.description,
        "guide": task.guide,
        "area": task.area.slug if task.area else None,
        "area_name": task.area.name if task.area else None,
        "category": task.category.slug if task.category else None,
        "category_name": task.category.name if task.category else None,
        "priority": task.priority,
        "schedule_type": task.schedule_type,
        "due_date": inst.due_date.isoformat(),
        "window_end": window_end,
        "status": status,
        "estimated_minutes": task.estimated_minutes,
    }


def dashboard_buckets(db: Session, today: date) -> dict:
    buckets: dict[str, list] = {"overdue": [], "today": [], "week": [], "upcoming": []}
    rows = (
        db.query(TaskInstance)
        .join(Task)
        .filter(Task.active.is_(True), TaskInstance.status == "open")
        .all()
    )
    for inst in rows:
        status = recurrence.status_for(inst.task, inst, today)
        if status in ("done", "skipped"):
            continue
        if status == "overdue":
            bucket = "overdue"
        elif status == "due":
            bucket = "today"
        elif inst.due_date <= today + timedelta(days=7):
            bucket = "week"
        elif inst.due_date <= today + timedelta(days=30):
            bucket = "upcoming"
        else:
            continue
        buckets[bucket].append(serialize_instance(inst, status))
    for bucket in buckets.values():
        bucket.sort(key=lambda item: item["due_date"])
    return buckets


class CompletePayload(BaseModel):
    note: str | None = None
    completed_by: str | None = None


def _get_open_instance(db: Session, instance_id: int) -> TaskInstance:
    inst = db.query(TaskInstance).filter(TaskInstance.id == instance_id).one_or_none()
    if inst is None:
        raise HTTPException(status_code=404, detail="Fälligkeit nicht gefunden.")
    return inst


def _schedule_next_interval(
    db: Session, task: Task, from_date: date, exclude_instance_id: int | None = None
) -> None:
    if task.schedule_type != "interval_days":
        return
    # Nur eine offene Fälligkeit pro Intervall-Aufgabe; die gerade erledigte
    # Instanz ist im Query noch nicht geflusht und wird daher ausgeschlossen.
    query = db.query(TaskInstance).filter(
        TaskInstance.task_id == task.id, TaskInstance.status == "open"
    )
    if exclude_instance_id is not None:
        query = query.filter(TaskInstance.id != exclude_instance_id)
    if query.first() is not None:
        return
    interval = max(int(task.interval_days or 1), 1)
    next_due = from_date + timedelta(days=interval)
    exists = (
        db.query(TaskInstance)
        .filter(TaskInstance.task_id == task.id, TaskInstance.due_date == next_due)
        .one_or_none()
    )
    if exists is None:
        db.add(TaskInstance(task_id=task.id, due_date=next_due, year=next_due.year))


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db)):
    return dashboard_buckets(db, date.today())


def _instance_active_in_month(task: Task, inst: TaskInstance, today: date) -> bool:
    """True, wenn die Fälligkeit in den laufenden Kalendermonat fällt."""
    if task.schedule_type == "annual_window":
        start, end = recurrence.window_bounds(task, inst.year)
        month_first = today.replace(day=1)
        month_last = date(today.year, today.month, _last_day_of_month(today.year, today.month))
        return start <= month_last and month_first <= end
    return inst.due_date.year == today.year and inst.due_date.month == today.month


def dashboard_sections(db: Session, today: date) -> dict:
    """Dashboard-Reihenfolge: dringend -> Monat im Fokus -> Rest."""
    rows = (
        db.query(TaskInstance)
        .join(Task)
        .filter(Task.active.is_(True), TaskInstance.status == "open")
        .all()
    )
    items = []
    for inst in rows:
        st = recurrence.status_for(inst.task, inst, today)
        if st in ("done", "skipped"):
            continue
        item = serialize_instance(inst, st)
        prio = item.get("priority") if item.get("priority") in ("high", "normal", "low") else "normal"
        item["priority"] = prio
        item["priority_rank"] = {"high": 0, "normal": 1, "low": 2}[prio]
        item["due_str"] = inst.due_date.strftime("%d.%m.")
        item["month_based"] = inst.task.schedule_type in ("annual_repeat", "annual_window")
        item["month"] = inst.due_date.month
        item["due_year"] = inst.due_date.year
        item["in_current_month"] = _instance_active_in_month(inst.task, inst, today)
        items.append(item)

    # Dringend: echter Rückstand (überfällig) und datumsgenaue Aufgaben, die
    # heute fällig sind. Monatsbasierte Aufgaben gehören in den Monats-Fokus.
    urgent = sorted(
        (
            i for i in items
            if i["status"] == "overdue"
            or (i["status"] == "due" and not i["month_based"])
        ),
        key=lambda i: (i["priority_rank"], i["due_date"]),
    )
    urgent_ids = {i["instance_id"] for i in urgent}

    in_month = [
        i
        for i in items
        if i["in_current_month"]
        and (
            i["status"] == "upcoming"
            or (i["status"] == "due" and i["month_based"])
        )
        and i["instance_id"] not in urgent_ids
    ]
    in_month.sort(key=lambda i: (i["priority_rank"], i["due_date"]))
    month_focus = [i for i in in_month if i["priority"] in ("high", "normal")]
    month_rest = [i for i in in_month if i["priority"] == "low"]

    month_ids = {i["instance_id"] for i in in_month}
    later = sorted(
        (
            i
            for i in items
            if i["status"] == "upcoming"
            and i["instance_id"] not in month_ids
            and i["instance_id"] not in urgent_ids
            and date.fromisoformat(i["due_date"]) <= today + timedelta(days=30)
        ),
        key=lambda i: (i["priority_rank"], i["due_date"]),
    )
    return {
        "urgent": urgent,
        "month_focus": month_focus,
        "month_rest": month_rest,
        "later": later,
        "overdue_total": sum(1 for i in items if i["status"] == "overdue"),
    }


@router.get("/sections")
def get_sections(db: Session = Depends(get_db)):
    return dashboard_sections(db, date.today())


@router.get("/instances")
def list_instances(
    from_date: date | None = None,
    to_date: date | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(TaskInstance).join(Task).filter(Task.active.is_(True))
    today = date.today()
    if from_date:
        query = query.filter(TaskInstance.due_date >= from_date)
    if to_date:
        query = query.filter(TaskInstance.due_date <= to_date)
    instances = query.order_by(TaskInstance.due_date).all()
    out = []
    for inst in instances:
        st = recurrence.status_for(inst.task, inst, today)
        if status and st != status and inst.status != status:
            continue
        out.append(serialize_instance(inst, st))
    return {"instances": out}


@router.post("/instances/{instance_id}/complete")
def complete_instance(instance_id: int, payload: CompletePayload | None = None, db: Session = Depends(get_db)):
    inst = _get_open_instance(db, instance_id)
    if inst.status == "done":
        raise HTTPException(status_code=409, detail="Aufgabe ist bereits erledigt.")
    inst.status = "done"
    db.add(
        TaskCompletion(
            task_id=inst.task_id,
            instance_id=inst.id,
            note=payload.note if payload else None,
            completed_by=payload.completed_by if payload else None,
        )
    )
    _schedule_next_interval(db, inst.task, date.today(), exclude_instance_id=inst.id)
    db.commit()
    return {"ok": True, "instance_id": inst.id, "status": "done"}


@router.post("/instances/{instance_id}/skip")
def skip_instance(instance_id: int, db: Session = Depends(get_db)):
    inst = _get_open_instance(db, instance_id)
    if inst.status == "done":
        raise HTTPException(status_code=409, detail="Aufgabe ist bereits erledigt.")
    inst.status = "skipped"
    _schedule_next_interval(db, inst.task, inst.due_date, exclude_instance_id=inst.id)
    db.commit()
    return {"ok": True, "instance_id": inst.id, "status": "skipped"}


def _last_day_of_month(year: int, month: int) -> int:
    import calendar

    return calendar.monthrange(year, month)[1]


def _to_local_iso(dt):
    """Naive UTC-Zeitstempel (Datenbank) in die konfigurierte Lokalzeit
    konvertieren und als ISO-String mit Offset zurückgeben."""
    if dt is None:
        return None
    try:
        from zoneinfo import ZoneInfo

        local = dt.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(config.TIMEZONE))
    except Exception:
        return dt.isoformat()
    return local.isoformat()


def _instances_in_month(db: Session, month: int, statuses: tuple[str, ...]) -> list[TaskInstance]:
    if not 1 <= month <= 12:
        raise HTTPException(status_code=422, detail="Monat muss zwischen 1 und 12 liegen.")
    year = date.today().year
    first = date(year, month, 1)
    last = date(year, month, _last_day_of_month(year, month))
    return (
        db.query(TaskInstance)
        .join(Task)
        .filter(
            Task.active.is_(True),
            TaskInstance.status.in_(statuses),
            TaskInstance.due_date >= first,
            TaskInstance.due_date <= last,
        )
        .all()
    )


def _window_start_for_month(task: Task, month: int, year: int) -> date | None:
    """Startdatum des Jahresfensters, das (year, month) abdeckt – auch bei
    Fenstern über den Jahreswechsel (z. B. November–Februar)."""
    target_first = date(year, month, 1)
    target_last = date(year, month, _last_day_of_month(year, month))
    for window_year in (year - 1, year):
        start, end = recurrence.window_bounds(task, window_year)
        if start <= target_last and target_first <= end:
            return start
    return None


def _month_due_for_task(task: Task, month: int, year: int) -> date | None:
    if task.schedule_type == "annual_repeat":
        if month not in recurrence.parse_repeat_months(task.repeat_months):
            return None
        day = min(max(int(task.repeat_day or 1), 1), _last_day_of_month(year, month))
        return date(year, month, day)
    if task.schedule_type == "annual_window":
        return _window_start_for_month(task, month, year)
    return None


def _get_or_create_instance(db: Session, task: Task, due: date) -> TaskInstance:
    inst = (
        db.query(TaskInstance)
        .filter(TaskInstance.task_id == task.id, TaskInstance.due_date == due)
        .one_or_none()
    )
    if inst is None:
        inst = TaskInstance(task_id=task.id, due_date=due, year=due.year)
        db.add(inst)
        db.flush()
    return inst


@router.post("/complete-month/{month}")
def complete_month(month: int, db: Session = Depends(get_db)):
    if not 1 <= month <= 12:
        raise HTTPException(status_code=422, detail="Monat muss zwischen 1 und 12 liegen.")
    year = date.today().year
    completed = 0
    tasks = db.query(Task).filter(Task.active.is_(True)).all()
    for task in tasks:
        due = _month_due_for_task(task, month, year)
        if due is None:
            continue
        inst = _get_or_create_instance(db, task, due)
        if inst.status == "done":
            continue
        inst.status = "done"
        db.add(TaskCompletion(task_id=task.id, instance_id=inst.id))
        completed += 1
    db.commit()
    return {"ok": True, "completed": completed}


@router.post("/reopen-month/{month}")
def reopen_month(month: int, db: Session = Depends(get_db)):
    if not 1 <= month <= 12:
        raise HTTPException(status_code=422, detail="Monat muss zwischen 1 und 12 liegen.")
    year = date.today().year
    instances = _instances_in_month(db, month, ("done", "skipped"))
    seen = {i.id for i in instances}
    # Fenster-Aufgaben, deren Fälligkeit (Fensterstart) in einem anderen Monat
    # liegt, aber in diesen Monat hineinreichen (z. B. Nov–Feb im Januar).
    for task in db.query(Task).filter(Task.active.is_(True)).all():
        due = _month_due_for_task(task, month, year)
        if due is None:
            continue
        inst = (
            db.query(TaskInstance)
            .filter(
                TaskInstance.task_id == task.id,
                TaskInstance.due_date == due,
                TaskInstance.status.in_(("done", "skipped")),
            )
            .one_or_none()
        )
        if inst is not None and inst.id not in seen:
            instances.append(inst)
            seen.add(inst.id)
    reopened = 0
    for inst in instances:
        inst.status = "open"
        db.query(TaskCompletion).filter(TaskCompletion.instance_id == inst.id).delete()
        reopened += 1
    if reopened:
        db.commit()
    return {"ok": True, "reopened": reopened}


@router.post("/skip-all-overdue")
def skip_all_overdue(db: Session = Depends(get_db)):
    """Rettungsanker nach Erstinstallation/Migration: alle überfälligen offenen
    Fälligkeiten als übersprungen markieren (ohne Verlaufseinträge)."""
    today = date.today()
    rows = (
        db.query(TaskInstance)
        .join(Task)
        .filter(Task.active.is_(True), TaskInstance.status == "open")
        .all()
    )
    skipped = 0
    for inst in rows:
        if recurrence.status_for(inst.task, inst, today) == "overdue":
            inst.status = "skipped"
            skipped += 1
    if skipped:
        db.commit()
    return {"ok": True, "skipped": skipped}


@router.get("/history")
def history(limit: int = 100, db: Session = Depends(get_db)):
    rows = (
        db.query(TaskCompletion)
        .order_by(TaskCompletion.completed_at.desc())
        .limit(min(max(limit, 1), 500))
        .all()
    )
    return {
        "completions": [
            {
                "id": c.id,
                "task_id": c.task_id,
                "task_title": c.task.title if c.task else None,
                "completed_at": _to_local_iso(c.completed_at),
                "completed_by": c.completed_by,
                "note": c.note,
            }
            for c in rows
        ]
    }


@router.post("/ensure-instances")
def ensure_instances(db: Session = Depends(get_db)):
    created = scheduler.ensure_all_instances(db)
    return {"ok": True, "instances_created": created}


MONTH_NAMES = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]
PRIORITY_FILTERS = ("all", "high", "normal", "low", "tip")


def jahresplan_payload(db: Session, view: str, month: int | None, priority: str, today: date | None = None) -> dict:
    """Jahresplan-Daten für die SPA: Aufgaben je Monat (monatsbasiert) plus
    laufende/einmalige Aufgaben, mit Status je Monat und Summen."""
    from ..services.recurrence import parse_repeat_months, window_bounds

    today = today or date.today()
    scheduler.ensure_all_instances(db)
    year = today.year
    view = "year" if view == "year" else "month"
    if month is None or not 1 <= month <= 12:
        month = today.month
    if priority not in PRIORITY_FILTERS:
        priority = "all"

    tasks = db.query(Task).filter(Task.active.is_(True)).all()
    instances = (
        db.query(TaskInstance)
        .join(Task)
        .filter(Task.active.is_(True))
        .all()
    )
    inst_by_due: dict[tuple[int, date], TaskInstance] = {
        (inst.task_id, inst.due_date): inst for inst in instances
    }
    overdue_by_task: dict[int, int] = {}
    for inst in instances:
        if inst.status == "open" and recurrence.status_for(inst.task, inst, today) == "overdue":
            overdue_by_task[inst.task_id] = overdue_by_task.get(inst.task_id, 0) + 1

    def matches_priority(task: Task) -> bool:
        prio = task.priority if task.priority in ("high", "normal", "low") else "normal"
        if priority == "tip":
            return task.source == "tip"
        if priority == "all":
            return True
        return prio == priority

    def serialize_item(task: Task, inst: TaskInstance | None, window_end: date | None = None) -> dict:
        if inst is None:
            status, open_id, done_cnt = "planned", None, 0
        elif inst.status == "done":
            status, open_id, done_cnt = "done", None, 1
        elif inst.status == "skipped":
            status, open_id, done_cnt = "skipped", None, 0
        else:
            status, open_id, done_cnt = "open", inst.id, 0
        prio = task.priority if task.priority in ("high", "normal", "low") else "normal"
        return {
            "task_id": task.id,
            "title": task.title,
            "description": task.description,
            "guide": task.guide,
            "area": task.area.slug if task.area else None,
            "area_name": task.area.name if task.area else None,
            "category_name": task.category.name if task.category else None,
            "priority": prio,
            "is_tip": task.source == "tip",
            "open_id": open_id,
            "done": done_cnt,
            "overdue": overdue_by_task.get(task.id, 0),
            "schedule_text": recurrence.human_schedule(task),
            "status": status,
            "estimated_minutes": task.estimated_minutes,
            "window_end": window_end.isoformat() if window_end else None,
        }

    def window_for_month(task: Task, m: int) -> tuple[date, date] | None:
        first = date(year, m, 1)
        last = date(year, m, _last_day_of_month(year, m))
        for window_year in (year - 1, year):
            start, end = window_bounds(task, window_year)
            if start <= last and first <= end:
                return start, end
        return None

    months_out: list[dict] = []
    month_range = range(1, 13) if view == "year" else [month]
    for m in month_range:
        items = []
        for task in tasks:
            if task.schedule_type == "annual_repeat":
                if m not in parse_repeat_months(task.repeat_months):
                    continue
                day = min(max(int(task.repeat_day or 1), 1), _last_day_of_month(year, m))
                due = date(year, m, day)
                inst = inst_by_due.get((task.id, due))
                window_end = None
            elif task.schedule_type == "annual_window":
                window = window_for_month(task, m)
                if window is None:
                    continue
                due, window_end = window
                inst = inst_by_due.get((task.id, due))
            elif task.schedule_type == "one_time" and task.due_date:
                if task.due_date.year != year or task.due_date.month != m:
                    continue
                inst = inst_by_due.get((task.id, task.due_date))
                window_end = None
            else:
                continue
            if not matches_priority(task):
                continue
            items.append(serialize_item(task, inst, window_end))
        items.sort(key=lambda i: ({"high": 0, "normal": 1, "low": 2}.get(i["priority"], 3), i["title"]))
        months_out.append({"month": m, "name": MONTH_NAMES[m - 1], "items": items})

    running = []
    for task in tasks:
        if not matches_priority(task):
            continue
        if task.schedule_type == "interval_days":
            task_insts = sorted(
                (i for i in instances if i.task_id == task.id),
                key=lambda i: (i.due_date, i.id),
            )
            open_insts = [i for i in task_insts if i.status == "open"]
            inst = min(open_insts, key=lambda i: i.due_date) if open_insts else (task_insts[-1] if task_insts else None)
            running.append(serialize_item(task, inst))
        elif task.schedule_type == "one_time" and task.due_date and task.due_date.year != year:
            inst = inst_by_due.get((task.id, task.due_date))
            running.append(serialize_item(task, inst))
    running.sort(key=lambda i: i["title"])

    all_items = [i for mrow in months_out for i in mrow["items"]] + running
    total = len(all_items)
    done_total = sum(1 for i in all_items if i["status"] == "done")
    return {
        "view": view,
        "month": month,
        "priority": priority,
        "year": year,
        "months": months_out,
        "running": running,
        "total": total,
        "done_total": done_total,
        "open_total": total - done_total,
        "today": today.isoformat(),
    }


@router.get("/jahresplan")
def get_jahresplan(
    view: str = "month",
    month: int | None = None,
    priority: str = "all",
    db: Session = Depends(get_db),
):
    return jahresplan_payload(db, view, month, priority)


def export_backup_zip() -> bytes:
    config.ensure_dirs()
    buf = io.BytesIO()
    tmp = config.DATA_DIR / f".export-{os.getpid()}.sqlite3"
    try:
        src = sqlite3.connect(str(config.DB_PATH))
        dst = sqlite3.connect(str(tmp))
        with dst:
            src.backup(dst)
        dst.close()
        src.close()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(tmp, "hausmeister.sqlite3")
            if config.TEMPLATES_DIR.exists():
                for f in sorted(config.TEMPLATES_DIR.iterdir()):
                    if f.is_file():
                        zf.write(f, f"templates/{f.name}")
            zf.writestr(
                "WIEDERHERSTELLUNG.txt",
                "Hausmeister-Backup\n\n"
                "Inhalt:\n"
                "  hausmeister.sqlite3  Datenbank\n"
                "  templates/           Aufgabenvorlagen (JSON/CSV)\n\n"
                "Wiederherstellen: Über die Web-UI (Einstellungen → Backup importieren)\n"
                "oder update.sh / Installer erneut ausführen und das Archiv einspielen.\n\n"
                "Hinweis: Der geheime Schlüssel (.secret_key) ist nicht im Backup enthalten.\n"
                "Ohne denselben Schlüssel muss das SMTP-Passwort nach dem Import neu\n"
                "eingetragen werden.\n",
            )
    finally:
        tmp.unlink(missing_ok=True)
    return buf.getvalue()


def import_backup_zip(data: bytes) -> dict:
    config.ensure_dirs()
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="Keine gültige ZIP-Datei.")
    names = zf.namelist()
    if "hausmeister.sqlite3" not in names:
        raise HTTPException(
            status_code=400,
            detail="ZIP enthält keine hausmeister.sqlite3 – Import abgebrochen.",
        )
    payload = zf.read("hausmeister.sqlite3")
    if not payload.startswith(b"SQLite format 3\x00"):
        raise HTTPException(status_code=400, detail="Datenbankdatei ist keine SQLite-Datei.")

    templates_restored = 0
    for name in names:
        if name.startswith("templates/") and not name.endswith("/"):
            target = config.TEMPLATES_DIR / os.path.basename(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(name))
            templates_restored += 1

    tmp_db = config.DB_PATH.with_suffix(".sqlite3.import")
    tmp_db.write_bytes(payload)
    from ..db import engine

    if engine is not None:
        engine.dispose()
    for suffix in ("-wal", "-shm"):
        config.DB_PATH.with_name(config.DB_PATH.name + suffix).unlink(missing_ok=True)
    os.replace(tmp_db, config.DB_PATH)
    reinitialize()
    # Backup kann aus einer älteren Version stammen: Schema aktualisieren
    # und Basisbereiche sicherstellen, bevor die App weiterarbeitet.
    try:
        from alembic import command
        from alembic.config import Config

        root = Path(__file__).resolve().parent.parent.parent
        cfg = Config(str(root / "alembic.ini"))
        cfg.set_main_option("script_location", str(root / "app" / "migrations"))
        command.upgrade(cfg, "head")
    except Exception as exc:  # pragma: no cover - nur bei defektem Alt-Backup
        raise HTTPException(
            status_code=500,
            detail=f"Backup importiert, aber Migration fehlgeschlagen: {exc}",
        )
    from ..db import SessionLocal, seed_base_data

    session = SessionLocal()
    try:
        seed_base_data(session)
    finally:
        session.close()
    return {
        "ok": True,
        "templates_restored": templates_restored,
        "hint": "Alle Dienste nutzen die Datenbank ab sofort unverändert weiter.",
    }


@router.get("/backup/export")
def backup_export():
    data = export_backup_zip()
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=hausmeister-backup.zip"},
    )


@router.post("/backup/import")
async def backup_import(file: UploadFile):
    data = await file.read()
    return import_backup_zip(data)
