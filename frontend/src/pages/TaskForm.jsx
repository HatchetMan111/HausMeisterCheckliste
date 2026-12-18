import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, MONTH_SHORT } from "../api.js";
import { useToast } from "../toast.jsx";

const SCHEDULE_TYPES = [
  { value: "one_time", label: "Einmalig (festes Datum)" },
  { value: "interval_days", label: "Tages-Intervall" },
  { value: "annual_window", label: "Jährlich, Fenster" },
  { value: "annual_repeat", label: "Jährlich, feste Monate" },
];

const BLANK = {
  title: "",
  description: "",
  guide: "",
  area: "",
  category: "",
  priority: "normal",
  schedule_type: "one_time",
  interval_days: "",
  window_start_month: "",
  window_end_month: "",
  repeat_months: [],
  repeat_day: 1,
  due_date: "",
  start_date: "",
  estimated_minutes: "",
  active: true,
};

export default function TaskForm() {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const showToast = useToast();
  const [areas, setAreas] = useState([]);
  const [categories, setCategories] = useState([]);
  const [form, setForm] = useState(BLANK);
  const [loaded, setLoaded] = useState(!isEdit);
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.get("/api/meta").then((m) => {
      setAreas(m.areas);
      setCategories(m.categories);
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (!isEdit) return;
    api
      .get(`/api/tasks/${id}`)
      .then((t) => {
        setForm({
          title: t.title || "",
          description: t.description || "",
          guide: t.guide || "",
          area: t.area || "",
          category: t.category || "",
          priority: t.priority || "normal",
          schedule_type: t.schedule_type || "one_time",
          interval_days: t.interval_days || "",
          window_start_month: t.window_start_month || "",
          window_end_month: t.window_end_month || "",
          repeat_months: Array.isArray(t.repeat_months) ? t.repeat_months : [],
          repeat_day: t.repeat_day || 1,
          due_date: t.due_date || "",
          start_date: t.start_date || "",
          estimated_minutes: t.estimated_minutes || "",
          active: t.active !== false,
        });
        setLoaded(true);
      })
      .catch((err) => setError(err.message));
  }, [id, isEdit]);

  function set(key, value) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  function toggleMonth(m) {
    setForm((f) => {
      const has = f.repeat_months.includes(m);
      const next = has ? f.repeat_months.filter((x) => x !== m) : [...f.repeat_months, m].sort((a, b) => a - b);
      return { ...f, repeat_months: next };
    });
  }

  const categoryOptions = categories.filter((c) => {
    if (!form.area) return true;
    if (!c.area) return true; // ältere API-Antwort ohne Bereichszuordnung
    return c.area === form.area;
  });

  async function submit(event) {
    event.preventDefault();
    setError(null);

    if (form.schedule_type === "one_time" && !form.due_date) {
      setError("Bitte ein Fälligkeitsdatum angeben.");
      return;
    }
    if (form.schedule_type === "interval_days" && !(Number(form.interval_days) >= 1)) {
      setError("Bitte ein Intervall von mindestens 1 Tag angeben.");
      return;
    }
    if (form.schedule_type === "annual_window" && (!form.window_start_month || !form.window_end_month)) {
      setError("Bitte Fenster von und bis (Monat) auswählen.");
      return;
    }
    if (form.schedule_type === "annual_repeat" && form.repeat_months.length === 0) {
      setError("Bitte mindestens einen Monat auswählen.");
      return;
    }

    setSaving(true);
    const payload = {
      title: form.title,
      description: form.description || null,
      guide: form.guide || null,
      area: form.area || null,
      category: form.category || null,
      priority: form.priority,
      schedule_type: form.schedule_type,
      interval_days: null,
      window_start_month: null,
      window_end_month: null,
      repeat_months: null,
      repeat_day: 1,
      due_date: null,
      start_date: null,
      estimated_minutes: form.estimated_minutes !== "" ? Number(form.estimated_minutes) : null,
      active: form.active,
    };
    if (form.schedule_type === "one_time") {
      payload.due_date = form.due_date || null;
    } else if (form.schedule_type === "interval_days") {
      payload.interval_days = Number(form.interval_days);
      payload.start_date = form.start_date || null;
    } else if (form.schedule_type === "annual_window") {
      payload.window_start_month = Number(form.window_start_month);
      payload.window_end_month = Number(form.window_end_month);
    } else if (form.schedule_type === "annual_repeat") {
      payload.repeat_months = form.repeat_months;
      payload.repeat_day = form.repeat_day ? Number(form.repeat_day) : 1;
    }

    try {
      if (isEdit) {
        await api.put(`/api/tasks/${id}`, payload);
        showToast("Aufgabe gespeichert ✓");
      } else {
        await api.post("/api/tasks", payload);
        showToast("Aufgabe angelegt ✓");
      }
      navigate("/tasks");
    } catch (err) {
      setError(err.message);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } finally {
      setSaving(false);
    }
  }

  if (!loaded && !error) return <p className="empty">Lade Aufgabe …</p>;

  return (
    <>
      <h1>{isEdit ? "Aufgabe bearbeiten" : "Neue Aufgabe"}</h1>
      {error && <div className="card flash error">{error}</div>}

      <form className="card form" onSubmit={submit}>
        <label>
          Titel *
          <input
            type="text"
            required
            maxLength={300}
            value={form.title}
            onChange={(e) => set("title", e.target.value)}
          />
        </label>

        <label>
          Beschreibung (kurz)
          <textarea
            rows={3}
            value={form.description}
            onChange={(e) => set("description", e.target.value)}
            placeholder="Worum geht es? Ein Satz reicht – Details gehören in die Anleitung."
          />
        </label>

        <label>
          Anleitung – So geht's (optional)
          <textarea
            rows={6}
            value={form.guide}
            onChange={(e) => set("guide", e.target.value)}
            placeholder={"1. Ersten Schritt beschreiben\n2. Zweiten Schritt beschreiben\n3. Abschluss prüfen"}
          />
          <span className="hint">
            Jede Zeile wird als eigener Schritt nummeriert und in der Aufgabe aufklappbar unter
            „📖 So geht's“ angezeigt.
          </span>
        </label>

        <div className="grid2">
          <label>
            Bereich
            <select value={form.area} onChange={(e) => set("area", e.target.value)}>
              <option value="">—</option>
              {areas.map((a) => (
                <option key={a.slug} value={a.slug}>{a.name}</option>
              ))}
            </select>
          </label>
          <label>
            Kategorie
            <input
              type="text"
              list="category-list"
              placeholder="z. B. heizung"
              value={form.category}
              onChange={(e) => set("category", e.target.value)}
            />
            <datalist id="category-list">
              {categoryOptions.map((c) => (
                <option key={c.slug} value={c.slug}>{c.name}</option>
              ))}
            </datalist>
            <span className="hint">
              Auswahl aus dem gewählten Bereich oder eigener Slug (wird automatisch angelegt).
            </span>
          </label>
        </div>

        <div className="grid2">
          <label>
            Priorität
            <select value={form.priority} onChange={(e) => set("priority", e.target.value)}>
              <option value="high">Hoch</option>
              <option value="normal">Normal</option>
              <option value="low">Niedrig</option>
            </select>
          </label>
          <label>
            Geschätzte Dauer (Minuten)
            <input
              type="number"
              min={0}
              value={form.estimated_minutes}
              onChange={(e) => set("estimated_minutes", e.target.value)}
            />
          </label>
        </div>

        <label>
          Zeitplan-Typ
          <select value={form.schedule_type} onChange={(e) => set("schedule_type", e.target.value)}>
            {SCHEDULE_TYPES.map((t) => (
              <option key={t.value} value={t.value}>{t.label}</option>
            ))}
          </select>
        </label>

        {form.schedule_type === "one_time" && (
          <label>
            Fälligkeitsdatum *
            <input
              type="date"
              required
              value={form.due_date}
              onChange={(e) => set("due_date", e.target.value)}
            />
          </label>
        )}

        {form.schedule_type === "interval_days" && (
          <div className="grid2">
            <label>
              Intervall (Tage) *
              <input
                type="number"
                min={1}
                required
                value={form.interval_days}
                onChange={(e) => set("interval_days", e.target.value)}
              />
            </label>
            <label>
              Erste Fälligkeit / Anker
              <input
                type="date"
                value={form.start_date}
                onChange={(e) => set("start_date", e.target.value)}
              />
              <span className="hint">Leer = nächste Fälligkeit ab heute.</span>
            </label>
          </div>
        )}

        {form.schedule_type === "annual_window" && (
          <div className="grid2">
            <label>
              Fenster von *
              <select required value={form.window_start_month} onChange={(e) => set("window_start_month", e.target.value)}>
                <option value="">—</option>
                {MONTH_SHORT.map((m, i) => (
                  <option key={m} value={i + 1}>{m}</option>
                ))}
              </select>
            </label>
            <label>
              Fenster bis *
              <select required value={form.window_end_month} onChange={(e) => set("window_end_month", e.target.value)}>
                <option value="">—</option>
                {MONTH_SHORT.map((m, i) => (
                  <option key={m} value={i + 1}>{m}</option>
                ))}
              </select>
              <span className="hint">Startmonat nach Endmonat = Fenster über den Jahreswechsel.</span>
            </label>
          </div>
        )}

        {form.schedule_type === "annual_repeat" && (
          <>
            <span className="field-label">Monate *</span>
            <div className="month-picker">
              {MONTH_SHORT.map((m, i) => (
                <button
                  key={m}
                  type="button"
                  className={"btn small month-pick" + (form.repeat_months.includes(i + 1) ? " active" : "")}
                  aria-pressed={form.repeat_months.includes(i + 1)}
                  onClick={() => toggleMonth(i + 1)}
                >
                  {m}
                </button>
              ))}
            </div>
            {form.repeat_months.length === 0 && (
              <p className="hint">Bitte mindestens einen Monat auswählen.</p>
            )}
            <label>
              Tag im Monat
              <input
                type="number"
                min={1}
                max={31}
                value={form.repeat_day}
                onChange={(e) => set("repeat_day", e.target.value)}
              />
              <span className="hint">Bei kürzeren Monaten automatisch der letzte Tag des Monats.</span>
            </label>
          </>
        )}

        <label className="check">
          <input
            type="checkbox"
            checked={form.active}
            onChange={(e) => set("active", e.target.checked)}
          />
          Aufgabe aktiv (Fälligkeiten im Dashboard anzeigen)
        </label>

        <div className="form-actions">
          <button className="btn primary" type="submit" disabled={saving}>
            {saving ? "Speichern …" : "Speichern"}
          </button>
          <button className="btn" type="button" onClick={() => navigate("/tasks")}>
            Abbrechen
          </button>
        </div>
      </form>
    </>
  );
}
