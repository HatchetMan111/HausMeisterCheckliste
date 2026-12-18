"""Regressionstests für den 0.4.0-Durchgang (Anleitungen, Auto-Aufgaben, Bugfixes)."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path


def test_slugify_transliterates_umlauts():
    from app.api.tasks import slugify

    assert slugify("Ölwechsel und Batterie prüfen") == "oelwechsel-und-batterie-pruefen"
    assert slugify("Straße reinigen") == "strasse-reinigen"


def test_guide_roundtrip_in_api_and_dashboard(client):
    today = date.today().isoformat()
    guide = "1. Erster Schritt\n2. Zweiter Schritt"
    resp = client.post(
        "/api/tasks",
        json={
            "title": "Guide Roundtrip Test",
            "schedule_type": "one_time",
            "due_date": today,
            "guide": guide,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["guide"] == guide

    created = client.get(f"/api/tasks/{data['id']}").json()
    assert created["guide"] == guide

    dash = client.get("/api/maintenance/dashboard").json()
    item = next(i for i in dash["today"] if i["title"] == "Guide Roundtrip Test")
    assert item["guide"] == guide

    resp = client.put(
        f"/api/tasks/{data['id']}",
        json={
            "title": "Guide Roundtrip Test",
            "schedule_type": "one_time",
            "due_date": today,
            "guide": "1. Nur ein neuer Schritt",
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["guide"] == "1. Nur ein neuer Schritt"


def test_update_task_reconciles_stale_instances(client):
    today = date.today()
    old_month = today.month
    new_month = today.month % 12 + 1

    resp = client.post(
        "/api/tasks",
        json={
            "title": "Reconcile Test Aufgabe",
            "schedule_type": "annual_repeat",
            "repeat_months": [old_month],
        },
    )
    assert resp.status_code == 201, resp.text
    task_id = resp.json()["id"]

    instances = client.get("/api/maintenance/instances").json()["instances"]
    assert any(i["task_id"] == task_id and i["due_date"].startswith(f"{today.year}-{old_month:02d}") for i in instances)

    resp = client.put(
        f"/api/tasks/{task_id}",
        json={
            "title": "Reconcile Test Aufgabe",
            "schedule_type": "annual_repeat",
            "repeat_months": [new_month],
        },
    )
    assert resp.status_code == 200, resp.text

    instances = [i for i in client.get("/api/maintenance/instances").json()["instances"] if i["task_id"] == task_id]
    due_months = {i["due_date"][5:7] for i in instances}
    assert f"{old_month:02d}" not in due_months
    assert f"{new_month:02d}" in due_months


def test_interval_completion_schedules_next_from_today(client, db):
    from app.models import Task, TaskInstance

    today = date.today()
    resp = client.post(
        "/api/tasks",
        json={
            "title": "Interval Overdue Test",
            "schedule_type": "interval_days",
            "interval_days": 10,
            "start_date": today.isoformat(),
        },
    )
    assert resp.status_code == 201, resp.text
    task_id = resp.json()["id"]

    task = db.query(Task).filter(Task.id == task_id).one()
    inst = db.query(TaskInstance).filter(TaskInstance.task_id == task_id).one()
    inst.due_date = today - timedelta(days=5)
    db.commit()
    instance_id = inst.id

    resp = client.post(f"/api/maintenance/instances/{instance_id}/complete", json={})
    assert resp.status_code == 200, resp.text

    upcoming = [
        i
        for i in client.get("/api/maintenance/instances").json()["instances"]
        if i["task_id"] == task_id and i["status"] == "upcoming"
    ]
    assert len(upcoming) == 1
    assert upcoming[0]["due_date"] == (today + timedelta(days=10)).isoformat()


def test_notify_days_ahead_includes_upcoming(client, db):
    from app.services import notifications

    title = "Notify Ahead Test Aufgabe"
    due = date.today() + timedelta(days=5)
    resp = client.post(
        "/api/tasks",
        json={"title": title, "schedule_type": "one_time", "due_date": due.isoformat()},
    )
    assert resp.status_code == 201, resp.text

    client.put("/api/settings", json={"notify_days_ahead": 3})
    db.expire_all()
    items = notifications.due_summary_items(db, date.today())
    assert not any(i["title"] == title for i in items)

    client.put("/api/settings", json={"notify_days_ahead": 7})
    db.expire_all()
    items = notifications.due_summary_items(db, date.today())
    entry = next(i for i in items if i["title"] == title)
    assert entry["status"] == "upcoming"
    assert entry["days_until"] == 5

    client.put("/api/settings", json={"notify_days_ahead": 7})


def test_cross_year_window_visible_in_januar(client, db):
    from app.api import maintenance
    from app.models import Task, TaskInstance
    from app.services import scheduler

    task = Task(
        slug="fenster-winter-test-v040",
        title="Fenster Winter Test",
        schedule_type="annual_window",
        window_start_month=11,
        window_end_month=2,
        active=True,
    )
    db.add(task)
    db.commit()

    today = date(2027, 1, 15)
    scheduler.ensure_instances_for_task(db, task, today=today)
    inst = (
        db.query(TaskInstance)
        .filter(TaskInstance.task_id == task.id, TaskInstance.due_date == date(2026, 11, 1))
        .one()
    )

    payload = maintenance.jahresplan_payload(db, "month", 1, "all", today=today)
    item = next(i for i in payload["months"][0]["items"] if i["task_id"] == task.id)
    assert item["status"] == "open"
    assert item["open_id"] == inst.id
    assert item["window_end"] == "2027-02-28"

    sections = maintenance.dashboard_sections(db, today)
    assert any(i["task_id"] == task.id for i in sections["month_focus"])


def test_push_subscribe_enables_channel(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "PUSH_ENABLED", True)
    endpoint = "https://push.example.invalid/test-endpoint-v040"
    resp = client.post(
        "/api/settings/push/subscribe",
        json={"endpoint": endpoint, "keys": {"p256dh": "abc", "auth": "def"}},
    )
    assert resp.status_code == 200, resp.text
    assert client.get("/api/settings").json()["channels"]["push"] is True

    resp = client.post("/api/settings/push/unsubscribe", json={"endpoint": endpoint})
    assert resp.status_code == 200
    assert client.get("/api/settings").json()["channels"]["push"] is False


def test_import_malformed_entry_returns_422(client):
    payload = {"tasks": [{"slug": "", "title": ""}]}
    resp = client.post(
        "/api/settings/import-checklist",
        files={"file": ("bad.json", json.dumps(payload).encode("utf-8"), "application/json")},
    )
    assert resp.status_code == 422


def test_import_guide_and_reconcile(client, db, tmp_path):
    import sys

    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / "scripts"))
    from import_checklist import run_import

    path = tmp_path / "guide-import.json"
    payload = {
        "tasks": [
            {
                "slug": "import-guide-test-v040",
                "title": "Import Guide Test",
                "schedule_type": "annual_repeat",
                "repeat_months": [date.today().month],
                "guide": "1. Eins\n2. Zwei",
            }
        ]
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    result = run_import(path)
    assert result["created"] == 1

    from app.models import Task, TaskInstance

    db.expire_all()
    task = db.query(Task).filter(Task.slug == "import-guide-test-v040").one()
    assert task.guide == "1. Eins\n2. Zwei"
    old_due = date.today().replace(day=1)
    assert db.query(TaskInstance).filter(TaskInstance.task_id == task.id, TaskInstance.due_date == old_due).count() == 1

    payload["tasks"][0]["repeat_months"] = [date.today().month % 12 + 1]
    path.write_text(json.dumps(payload), encoding="utf-8")
    run_import(path)
    db.expire_all()
    insts = db.query(TaskInstance).filter(TaskInstance.task_id == task.id).all()
    dues = [i.due_date for i in insts]
    assert old_due not in dues
    new_month = date.today().month % 12 + 1
    assert dues and all(d.month == new_month for d in dues)


def test_import_checklist_via_api_creates_task_with_guide(client):
    payload = {
        "tasks": [
            {
                "slug": "api-import-test-v040",
                "title": "API Import Test",
                "guide": "1. Schritt eins\n2. Schritt zwei",
                "schedule_type": "annual_repeat",
                "repeat_months": [date.today().month],
            }
        ]
    }
    resp = client.post(
        "/api/settings/import-checklist",
        files={"file": ("list.json", json.dumps(payload).encode("utf-8"), "application/json")},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["created"] == 1

    tasks = client.get("/api/tasks", params={"q": "API Import Test"}).json()["tasks"]
    task = next(t for t in tasks if t["slug"] == "api-import-test-v040")
    assert task["guide"] == "1. Schritt eins\n2. Schritt zwei"


def test_meta_categories_include_area_slug(client):
    data = client.get("/api/meta").json()
    assert data["categories"], "Nach dem Import sollten Kategorien existieren"
    assert all("area" in c for c in data["categories"])
    assert any(c["slug"] == "kfz" and c["area"] == "auto" for c in data["categories"])
