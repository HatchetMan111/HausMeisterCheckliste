import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "./api.js";
import { queueAdd, registerSync } from "./offline.js";
import { useToast } from "./toast.jsx";

// Zentrale Aktionen "Erledigt"/"Überspringen": online direkt per API, offline
// in der IndexedDB-Warteschlange gespeichert (Service Worker spielt später nach).
const CompleteContext = createContext({
  complete: async () => {},
  skip: async () => {},
  dataVersion: 0,
  bump: () => {},
});

function loadStoredName() {
  try {
    return window.localStorage.getItem("hausmeister:name") || "";
  } catch (err) {
    return "";
  }
}

function CompleteDialog({ title, onCancel, onConfirm }) {
  const [note, setNote] = useState("");
  const [completedBy, setCompletedBy] = useState(loadStoredName);

  useEffect(() => {
    function onKey(event) {
      if (event.key === "Escape") onCancel();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onCancel]);

  function submit(event) {
    event.preventDefault();
    const name = completedBy.trim();
    try {
      if (name) window.localStorage.setItem("hausmeister:name", name);
      else window.localStorage.removeItem("hausmeister:name");
    } catch (err) {
      // localStorage kann im privaten Modus gesperrt sein – nicht kritisch.
    }
    onConfirm({ note: note.trim() || null, completedBy: name || null });
  }

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-labelledby="complete-title">
      <form className="modal card" onSubmit={submit}>
        <h3 id="complete-title">✓ Als erledigt eintragen</h3>
        {title && <p className="modal-task">{title}</p>}
        <label>
          Wer hat es gemacht? (optional)
          <input
            type="text"
            maxLength={120}
            value={completedBy}
            onChange={(e) => setCompletedBy(e.target.value)}
            placeholder="z. B. Phil"
            autoFocus
          />
        </label>
        <label>
          Notiz (optional)
          <textarea
            rows={3}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="z. B. neue Dichtung eingesetzt"
          />
        </label>
        <div className="form-actions">
          <button type="submit" className="btn primary">✓ Erledigt speichern</button>
          <button type="button" className="btn" onClick={onCancel}>Abbrechen</button>
        </div>
      </form>
    </div>
  );
}

export function CompleteProvider({ children }) {
  const showToast = useToast();
  const [dataVersion, setDataVersion] = useState(0);
  const [pending, setPending] = useState(null);
  const bump = useCallback(() => setDataVersion((v) => v + 1), []);

  const runComplete = useCallback(
    async (instanceId, payload) => {
      try {
        await api.post(`/api/maintenance/instances/${instanceId}/complete`, payload);
        showToast("Erledigt ✓");
        bump();
      } catch (err) {
        // 4xx (z. B. 404/409) wird durch erneutes Senden nie erfolgreich –
        // solche Fehler direkt melden statt sie offline zu horten.
        if (err.status >= 400 && err.status < 500) {
          showToast(err.message, true);
          bump();
          return;
        }
        try {
          await queueAdd({
            url: `/api/maintenance/instances/${instanceId}/complete`,
            body: payload,
            ts: Date.now(),
          });
          registerSync();
          showToast("Offline gespeichert – wird automatisch synchronisiert.");
          bump();
        } catch (queueErr) {
          showToast("Speichern fehlgeschlagen: " + err.message, true);
        }
      }
    },
    [showToast, bump]
  );

  const complete = useCallback((instanceId, title = "") => {
    setPending({ instanceId, title });
  }, []);

  const confirmComplete = useCallback(
    async ({ note, completedBy }) => {
      if (!pending) return;
      const { instanceId } = pending;
      setPending(null);
      await runComplete(instanceId, { note, completed_by: completedBy });
    },
    [pending, runComplete]
  );

  const cancelComplete = useCallback(() => setPending(null), []);

  const skip = useCallback(
    async (instanceId) => {
      try {
        await api.post(`/api/maintenance/instances/${instanceId}/skip`);
        showToast("Übersprungen.");
        bump();
      } catch (err) {
        showToast("Überspringen fehlgeschlagen (offline?): " + err.message, true);
      }
    },
    [showToast, bump]
  );

  return (
    <CompleteContext.Provider value={{ complete, skip, dataVersion, bump }}>
      {children}
      {pending && (
        <CompleteDialog
          key={pending.instanceId}
          title={pending.title}
          onCancel={cancelComplete}
          onConfirm={confirmComplete}
        />
      )}
    </CompleteContext.Provider>
  );
}

export function useCompleteActions() {
  return useContext(CompleteContext);
}
