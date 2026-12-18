# Changelog

Alle nennenswerten Änderungen dieses Projekts werden hier dokumentiert.
Format orientiert an [Keep a Changelog](https://keepachangelog.com/), Versionierung
nach [SemVer](https://semver.org/).

## [0.4.0] - 2026-12-18

### Neu

- **Kurzanleitung („So geht's“) für jede Aufgabe:** neues `guide`-Feld mit
  Alembic-Migration, API-Feld, Import-Unterstützung (JSON/CSV) und aufklappbarer
  Anzeige in Übersicht, Jahresplan und Aufgabenliste; editierbar im
  Aufgabenformular. Alle 158 Aufgaben der Jahresbibliothek (sowie die 34
  Beispielaufgaben) haben eine kurze Schritt-für-Schritt-Anleitung
- **Auto-Bereich 🚗:** neue Aufgaben „Motoröl und Ölfilter wechseln“ und
  „Batterie im Winter mit Multimeter testen“ (Ruhespannung messen, bei Bedarf
  laden und nachmessen) – inklusive Anleitung und neuem Bereich/Kategorie
  `kfz`
- **Wasserfilterwechsel:** Aufgabe zu „Wasserfilter wechseln (Hausanlage)“
  ausgebaut (alle 6 Monate, Priorität normal, ausführliche Anleitung)
- **Erledigt-Dialog:** beim Abhaken können optional Name und Notiz erfasst
  werden (Name wird im Browser gemerkt); Offline-Warteschlange überträgt beides
- **Web Push:** Aktivieren auf einem Gerät schaltet den Push-Kanal automatisch
  ein; Abmelden-Button; Test-Push meldet „kein Gerät abonniert“; Push-TTL 24 h
- **Einstellungen:** SMTP-Passwort lässt sich jetzt auch löschen

### Behoben

- **Checklisten-Import über die Web-UI war komplett defekt:** der Pfad zum
  Import-Skript zeigte auf `app/scripts/` statt `scripts/` (HTTP 500 „Import-
  Skript nicht gefunden“); kaputte Importdateien geben jetzt sauber 422 statt
  500, Dateien sind auf 10 MB begrenzt
- **Backup-Import über die Web-UI stürzte ab:** das Datei-Eingabefeld hatte
  kein `name="file"`; alte Backups werden nach dem Import automatisch migriert
  und Basisbereiche ergänzt
- **„Inaktive anzeigen“ war invertiert:** zeigte nur inaktive Aufgaben statt
  aller; Standard ist jetzt „nur aktive“, mit Häkchen alle
- **Jahresplan bei Fenstern über den Jahreswechsel (z. B. Nov–Feb):** Aufgabe
  fehlte im Januar/Februar und ließ sich nicht abhaken; Instanzen aus dem
  Vorjahr werden geladen, der Monats-Fokus erkennt die Fensterabdeckung und
  „Alle abhaken“/„Zurücksetzen“ berücksichtigen den Monat
- **Einmalige Aufgaben im Jahresplan:** erschienen fälschlich in jedem Jahr mit
  gleichem Monat und doppelt (Monat + „Laufende“); jetzt nur im richtigen Jahr
  und ohne Doppel-Anzeige
- **Überfällig-Zähler:** nutzt jetzt die echte Statusberechnung (Monatsaufgaben
  sind erst ab Folgemonat überfällig); `overdue_total` zählte vorher auch heute
  fällige Aufgaben
- **Zeitplan-Änderung räumte nicht auf:** beim Bearbeiten oder Importieren
  blieben alte offene Fälligkeiten stehen; jetzt werden nicht mehr passende
  offene Instanzen entfernt (Verlauf bleibt erhalten)
- **Intervall-Aufgaben:** nächste Fälligkeit wird nach dem Erledigen ab dem
  Erledigungsdatum berechnet und erzeugt keine doppelte offene Instanz mehr
- **`Tage im Voraus` (`notify_days_ahead`) hatte keine Wirkung:** E-Mail und
  Push enthalten jetzt auch demnächst fällige Aufgaben im konfigurierten
  Zeitfenster; Hinweis in der Einstellung ergänzt
- **Slugs mit Umlauten:** „Ölwechsel“ ergab `lwechsel` – jetzt Umschrift
  (`oelwechsel`, `strasse`, …)
- **Validierung:** leere Titel beim Bearbeiten, negative Dauer und leere Slugs
  werden abgelehnt; Monatslisten im Import tolerieren ungültige Werte
- **`update.sh`:** liest `.env` (Backup-Pfad, Domain), sichert als
  App-Benutzer, nutzt die konfigurierte Domain für den Health-Check und
  aktualisiert die Jahresbibliothek automatisch; Installer: `HAUSMEISTER_TZ`
  landet in `.env`, `--auto` fragt nicht mehr nach der Repo-URL, `read -e`
  entfernt

### Geändert

- **UI/Design:** Anleitungen als `<details>`-Aufklapper, dunkler Modus mit
  besseren Kontrasten, mobile Topbar mit horizontaler Navigation, größere
  Touch-Ziele, Fokus-Ringe, „übersprungen“-Badge im Jahresplan, Monat
  zurücksetzen fragt nach, Toasts statt `alert`/`confirm`-Altreste
- **Tests:** 68 Tests (u. a. für Anleitung, Auto-Aufgaben, Fenster über
  Jahreswechsel, Reconciliation, Intervall-Fix, `notify_days_ahead`,
  Push-Kanal, UI-Import-Pfad); instabiler Zeitzonentest isoliert
- README: Aufgabenanzahl/Neuheiten korrigiert (158 inkl. Auto & Anleitungen)

## [0.3.1] - 2026-11-12

### Behoben

- **Monats-Fokus ohne Jahresgrenze:** der Dashboard-Abschnitt „Monat im Fokus“
  prüfte nur den Monat, nicht das Jahr – Fälligkeiten desselben Monats im
  Folgejahr (der 400-Tage-Horizont legt sie früh an) erschienen fälschlich im
  aktuellen Monat. Jetzt wird `due_year` geprüft (Regressions-Test ergänzt)

## [0.3.0] - 2026-11-12

### Neu – UI komplett in React + Vite

- Das Frontend ist jetzt eine **React-18-SPA** (Vite, React Router) unter
  `frontend/` – ersetzt die server-seitigen Jinja2-Templates. Das gebaute
  `frontend/dist` wird mitcommitted, Uvicorn liefert es direkt aus
  (SPA-Fallback); im Container bleibt **kein Node.js nötig**
- Modernisiertes Design: Sticky-Topbar mit Blur, Karten/Chips/Badges-System,
  automatischer **Dark-Mode** (`prefers-color-scheme`), responsives Layout,
  animierte Toasts statt Flash-Redirects
- Live-Updates ohne Seiten-Reload: Erledigt/Überspringen aktualisiert die
  Ansicht sofort, Suchfilter mit Debouncing, Offline-Warteschlange (IndexedDB +
  Service Worker) unverändert erhalten
- Neue API-Endpunkte für die SPA: `GET /api/meta`, `GET
  /api/maintenance/sections`, `GET /api/maintenance/jahresplan`

### Behoben

- **Path-Traversal im Checklisten-Import:** der Dateiname eines Uploads wurde
  ohne Bereinigung in den Pfad übernommen (`upload-<filename>`) – jetzt wird
  nur der Basisname verwendet und die Endung geprüft
- **`notify_days_ahead` nie sichtbar:** das Feld wurde gespeichert, aber im
  Einstellungsformular hart auf 7 gesetzt und von der API nicht geliefert –
  jetzt Roundtrip in API und UI
- **Web-Push-Abos bei transienten Fehlern gelöscht:** jedes Versandproblem
  entfernte das Abo dauerhaft – jetzt werden Abos nur noch bei HTTP 404/410
  (ungültig/expired) gelöscht
- **Verlauf zeigte UTC statt Lokalzeit** (1–2 h Versatz) – Erledigungs-
  Zeitstempel werden jetzt nach `HAUSMEISTER_TZ` (Standard Europe/Berlin)
  konvertiert und mit Offset ausgeliefert
- **Suche mit `%`/`_` wirkte als Wildcards** statt Literalsuche
- Doppelte `_flash`-Definition in `app/main.py` entfernt, Jinja2-Abhängigkeit
  aus `requirements.txt` gestrichen

### Geändert

- Tests auf SPA umgestellt (Shell-Routen + JSON-API-Assertions) und um
  Regressionsfälle für alle Fixes erweitert (57 Tests); CI um Frontend-Build-Job
  ergänzt, der bei veraltetem committetem `dist` warnt

## [0.2.3] - 2026-09-01

### Behoben

- **HTTPS-first-Falle bei IP-Aufruf:** moderne Browser probieren bei Eingabe
  einer nackten IP zuerst HTTPS – auf Port 443 brach der TLS-Handshake ab, weil
  Caddy ohne SNI kein Zertifikat ausliefern konnte; die UI schien „über die IP
  nicht mehr erreichbar". Caddy bekommt jetzt `default_sni` auf den
  mDNS-Namen: `https://<IP>` liefert das hausmeister.local-Zertifikat (mit
  einmalig zu bestätigendem Hinweis), `http://<IP>` bleibt unverändert direkt
  nutzbar
- **Aufwärmschutz feinjustiert:** selbst angelegte Einzelaufgaben
  (`one_time`) erhalten ihre Fälligkeit auch bei bewusst gesetztem Datum in der
  Vergangenheit (Nutzereingabe schlägt den Rückstands-Schutz, der nur die
  Jahresbibliothek betrifft)

## [0.2.2] - 2026-08-31

### Geändert

- **Kein Überrollen bei Erstinstallation:** Fälligkeiten werden neu nur ab dem
  aktuellen Monat erzeugt – der Jahres-Rückstand vergangener Monate erscheint
  nicht als rote Wand. Retro-Abhaken bleibt möglich: „✓ Alle abhaken“ im
  Jahresplan erzeugt fehlende Monats-Instanzen on-demand und erledigt sie
- **Monats-Semantik:** monatsbasierte Aufgaben (feste Monate, Jahresfenster)
  sind den ganzen Monat „fällig“ und erst ab dem Folgemonat „überfällig“ –
  „Rauchmelder im August“ ist nicht schon am 2. August rot
- **Dashboard-Priorisierung geschärft:** „🔥 Jetzt dringend“ = echter Rückstand
  plus datumsgenaue Aufgaben von heute; monatsbasierte Fälligkeiten stehen im
  „📅 Monat im Fokus“
- **Rückstand-Rettungsanker:** ab 10 überfälligen Aufgaben erscheint auf dem
  Dashboard ein Aufhol-Panel („Von einer Erstinstallation oder Migration?“) mit
  Link zum Jahresplan und Button „Alle überfälligen überspringen“
  (`POST /api/maintenance/skip-all-overdue`)
- **Duplikate vermieden:** Jahresbibliothek dedupliziert (Solarmodule = eine
  Aufgabe im April+August, Rasenwässern = eine Aufgabe im Juni+Juli, jetzt 156
  Aufgaben); Import-Option `--deactivate-missing` deaktiviert veraltete
  Bibliotheks-Aufgaben, **Nutzer-eigene Aufgaben (`source: user`) bleiben
  immer aktiv**

### Empfohlener Deployschritt für Bestandsinstallationen

```bash
/opt/hausmeister/venv/bin/python /opt/hausmeister/scripts/import_checklist.py \
  /opt/hausmeister/data/templates/jahresplan.json --deactivate-missing
systemctl restart hausmeister
```

Damit werden die alten Platzhalter-Aufgaben deaktiviert und Doppelungen
eliminiert; eigene Aufgaben bleiben unberührt. Restliche Alt-Fälligkeiten auf
dem Dashboard über „Alle überfälligen überspringen“ aufräumen.

## [0.2.1] - 2026-08-31

### Geändert

- Dashboard-Redesign mit klaren Prioritäten in dieser Reihenfolge:
  **🔥 Jetzt dringend** (überfällig + heute, sortiert nach Priorität) →
  **📅 aktueller Monat – im Fokus** (wichtige/empfohlene Aufgaben des Monats) →
  **📌 Monat – optional** → **🗓️ Später** (nächste 30 Tage); leere Sektionen
  zeigen freundliche Leerzustände, die Monats-Sektion bleibt stets sichtbar
- Optik: Bereichs-Icons (🏠 🧰 ⚙️ 🌿 🛡️), Status-Markierungen (🔴 überfällig /
  🟠 heute), Prioritäts-Chips, farbige Sektions-Ränder, Datumszeile
  („Montag, 31. August 2026“), Kompakt-Statistikleiste, ✓-Buttons und
  geschätzte Zeitangabe je Aufgabe
- Neue Funktion `dashboard_sections` in der API-Bibliothek; der bestehende
  `/api/maintenance/dashboard`-Endpunkt (Buckets) bleibt unverändert

## [0.2.0] - 2026-08-31

### Hinzugefügt

- **Jahres-Checkliste** (Seite „Jahresplan“) mit zwei Ansichten:
  📅 Monatsansicht (je Monat, umschaltbar) und 📋 Jahresübersicht (alle Monate
  auf einen Blick); Zähler für Aufgaben/erledigt/offen; Filter ⚡ Wichtig,
  ⏱ Empfohlen, 📌 Optional und 💡 Smart-Tipps; je Monat „✓ Alle abhaken“ und
  „↺ Zurücksetzen“ (Rückgängig inkl. Verlaufsbereinigung des Monats)
- Neue REST-Endpunkte: `POST /api/maintenance/complete-month/{monat}` und
  `POST /api/maintenance/reopen-month/{monat}` (mit Validierung 1–12)
- Fertige Jahresbibliothek `data/templates/jahresplan.json`: **158 Aufgaben**,
  monatsgenau über das Jahr (Heizung & Energie, PV, Dach/Fassade/Keller,
  Sicherheit inkl. 30 neutral formulierter Smart-Home-/Sensorik-Tipps,
  Wasser & Pool, Garten mit Schnittregel-Hinweisen, Fenster & Türen);
  170 Fälligkeiten pro Jahr
- Installer lädt bei leerer Datenbank jetzt die Jahresplan-Bibliothek;
  `checklist.json` bleibt als Formatbeispiel für eigene Importe

### Geändert

- README: neue Kapitel „Jahres-Checkliste nutzen“ und überarbeitete
  Funktionsliste; Nutzungshinweise auf die Jahresbibliothek angepasst

## [0.1.12] - 2026-08-31

### Geändert

- Dashboard ist jetzt **auch über HTTP** erreichbar – ohne jeden
  Zertifikatsaufwand: `http://hausmeister.local` und `http://<Container-IP>`
  (Port 80) sofort nutzbar. HTTPS bleibt parallel aktiv und ist nur noch für
  die PWA-Extras nötig (App-Installation, Offline-„Erledigt“-Klicks, Web Push),
  da Browser dafür einen „secure context“ verlangen
- Installer-Verifikation: HTTP-Health-Check ist maßgeblich; HTTPS-Fehler
  führen nur noch zu einem Hinweis statt eines Abbruchs
- Abschluss-Zusammenfassung zeigt beide Wege (HTTP sofort / HTTPS für PWA)
- README: „Erste Schritte“ und Zertifikats-Abschnitt entsprechend angepasst

## [0.1.11] - 2026-08-31

### Behoben

- Caddy startete mit der frisch geschriebenen Konfiguration nicht: In
  Bash-Heredocs bleibt `\t` ein literales Backslash-t, die generierte
  Caddyfile enthielt damit ungültige Direktiven (`\tadmin off` …) – der Fehler
  war bisher nie aufgefallen, weil die Datei durch den Paket-Default nie
  tatsächlich geschrieben wurde. Jetzt: saubere Einrückung per Leerzeichen,
  Caddyfile wird vor dem Start per `caddy validate` (als Caddy-Benutzer,
  damit der Storage korrekt gehört wird) geprüft, Storage-Besitzrechte
  abgesichert

## [0.1.10] - 2026-08-31

### Behoben

- Kernursache der fehlgeschlagenen Health-Checks: Das Debian-Caddy-Paket legt
  eine eigene Standard-Caddyfile an (Demo-Site `localhost`). Der Installer
  schrieb seine Konfiguration nur, wenn die Datei noch nicht existierte – Caddy
  lief dadurch mit der Demo-Konfiguration: aktiv, aber ohne
  `hausmeister.local`-Site, ohne interne CA und ohne Port 443. Jetzt wird die
  Hausmeister-Caddyfile immer gesetzt (vorhandene Fremd-Konfiguration wird
  gesichert, marker-basiert), Caddy zur Übernahme neu gestartet
- Eigene `caddy.service` wird nur noch installiert, wenn das Paket keine
  mitbringt; die mitgelieferte Unit enthält jetzt
  `AmbientCapabilities=CAP_NET_BIND_SERVICE`

## [0.1.9] - 2026-08-31

### Behoben

- Health-Check der Container-Installation schlug fehl, obwohl App und Caddy
  liefen: (1) `libnss-mdns` fehlte, damit ließ sich `hausmeister.local` im
  Container nicht per mDNS auflösen; (2) die Root-CA wurde nie erzeugt, weil
  der Auslöse-Handshake SNI `127.0.0.1` statt `hausmeister.local` sendete
  (Caddy stellt keine Zertifikate für unbekannte SNI aus). Jetzt: `libnss-mdns`
  wird installiert, Zertifikats-Ausstellung wird mit korrektem SNI angestoßen,
  Root-CA wird exportiert und container-intern vertraut; Health-Check prüft
  mDNS zuerst, danach lokale Auflösung, bei Fehlern mit Diagnose-Hinweis

## [0.1.8] - 2026-08-31

### Behoben

- Container-Installer brach mit „sudo: command not found“ ab: Debian-LXCs
  bringen kein `sudo` mit. Die Befehle als Anwendungsbenutzer (Alembic,
  Aufgaben-Import) nutzen jetzt `runuser` aus util-linux (immer vorhanden);
  `update.sh` analog korrigiert
- Locale-Warnungen („perl: warning: Falling back …“) im Container-Installer
  durch gesetztes `LC_ALL=C.UTF-8` beseitigt

## [0.1.7] - 2026-08-31

### Behoben

- Vorlagen-Download und Root-Disk nutzten denselben Storage: Auf Standard-Proxmox
  kann das LVM-thin-Storage (`local-lvm`) keine Container-Vorlagen speichern
  („storage 'local-lvm' does not support templates“). Der Vorlagen-Storage wird
  jetzt separat und automatisch ermittelt (erster Storage mit Content
  `vztmpl`), ist per `HAUSMEISTER_TEMPLATE_STORAGE` überschreibbar, und der
  Prompt für die Root-Disk ist klar als „Container-Festplatte“ beschriftet

## [0.1.6] - 2026-08-31

### Behoben

- Container-Erstellung schlug mit „VM … already exists“ fehl, wenn die
  vorgeschlagene ID durch eine bestehende VM belegt war (`pct list` sieht nur
  Container, VMIDs sind aber clusterweit für VMs und CTs gemeinsam vergeben).
  Die freie ID wird jetzt per `pvesh get /cluster/nextid` ermittelt
  (wie bei den Community-Skripten üblich); Fallback prüft `pct list` **und**
  `qm list`

## [0.1.5] - 2026-08-31

### Behoben

- Installation hing reproduzierbar an der ersten Eingabe in ein Readline-Prompt
  (`read -e -i`): in PVE-Web-Konsole (noVNC) und einzelnen SSH-Clients kollidiert
  der readline-Raw-Modus mit eingefügtem Text, sodass `read` endlos wartete.
  Alle Prompts nutzen jetzt schlichtes `read -r` (Vorgabe weiterhin in Klammern,
  Enter = übernehmen) – robust in jedem Terminal, ohne Funktionsverlust

## [0.1.4] - 2026-08-31

### Behoben

- Vorlagen-Erkennung brach unter `pipefail` ab, sobald `pveam` keine
  Debian-13-Vorlage lieferte (z. B. ältere Proxmox-Versionen): der Skript-Abbruch
  geschah direkt nach „Vorlage herunterladen“, der Debian-12-Fallback war nie
  erreichbar. Jetzt: `grep` nicht-abortierend, Fallback auf Debian-12 mit
  Hinweis, klare Fehlermeldung mit Prüfhinweis (`pveam available`), falls gar
  keine Standardvorlage existiert, und explizite Fehlermeldung bei
  fehlgeschlagenem Vorlagen-Download
- Container-IP-Ermittlung am Ende ist fehlertolerant (kein Abbruch mehr nach
  erfolgreicher Installation, falls `hostname -I` im Container scheitert)

## [0.1.3] - 2026-08-31

### Behoben

- Host-Skript brach unter `set -u` mit „HAUSMEISTER_NET_MODE: unbound variable“
  ab, wenn die Umgebungsvariable nicht gesetzt war (reguläre interaktive
  Installation im Einzeiler betroffen)

## [0.1.2] - 2026-08-31

### Hinzugefügt

- Einzeiler-Installation im Stil der Proxmox-Community-Skripte:
  `bash -c "$(curl -fsSL https://raw.githubusercontent.com/HatchetMan111/HausMeisterCheckliste/main/hausmeister.sh)"`
  – lädt das Repository, erstellt den Container, installiert die Anwendung und
  gibt am Ende die Dashboard-Adressen aus (hausmeister.local und Container-IP)
- Auto-Modus für das Host-Skript (`ct/hausmeister.sh --auto` bzw.
  `HAUSMEISTER_AUTO=1`) mit Standardeinstellungen (DHCP, automatisch ermittelter
  Storage); Netzwerk optionally per `HAUSMEISTER_NET_MODE`/`HAUSMEISTER_CT_IP`/
  `HAUSMEISTER_CT_GW` vorgeben
- Abschluss-Zusammenfassung zeigt nun ausdrücklich beide Dashboard-Adressen
  (mDNS-Name bevorzugt, IP als Alternative mit Zertifikatshinweis)

## [0.1.1] - 2026-08-31

### Geändert

- Installer (`ct/hausmeister.sh`, `install/hausmeister-install.sh`) nutzen jetzt
  standardmäßig `https://github.com/HatchetMan111/HausMeisterCheckliste.git` –
  `bash install/hausmeister-install.sh` funktioniert damit ohne Umgebungsvariable;
  im Host-Skript ist die URL als Vorgabe vorbelegt (Enter = übernehmen)
- README erweitert: Einführung „Was ist das – und wofür?“, Alltagsnutzung,
  konkrete Installationsbefehle mit echter Repository-URL, Tabelle der
  Installer-Umgebungsvariablen und Checkliste „Erste Schritte nach der
  Installation“

## [0.1.0] - 2026-08-31

### Hinzugefügt

- Kalenderbasierte Wartungsplanung mit vier eindeutigen Zeitplan-Typen:
  `one_time`, `interval_days`, `annual_window` (Jahresfenster) und
  `annual_repeat` (eigene Fälligkeit je Monat)
- Aufgabenbibliothek mit Bereichen (Haus, Hof, Technik, Garten, Sicherheit),
  Kategorien, Prioritäten; Aufgaben anlegen/bearbeiten/deaktivieren/löschen
- Dashboard mit Überfällig / Heute / Diese Woche / Demnächst, Verlauf aller
  Erledigungen (inkl. Notiz und Person)
- PWA: Service-Worker-Cache für die UI-Shell, IndexedDB-Schreib-Queue mit
  Background Sync für Offline-„Erledigt“-Klicks, Web-App-Manifest und Icons
- REST-API: Aufgaben, Wartungs-Fälligkeiten, Verlauf, Einstellungen, Backup,
  Push-Abonnements; Mängel-Endpunkte als vorbereitete 501-Stubs (V2)
- SQLite mit versionierten Alembic-Migrationen; Schema enthält vorbereitete,
  im MVP inaktive Tabellen: `defects`, `attachments`, `users`, `sessions`
  (Passwort-Hash, Rollen), `push_subscriptions`, `notification_settings`,
  `properties` (im MVP genau ein Datensatz)
- TLS via Caddy mit `tls internal` auf dem mDNS-Namen `hausmeister.local`
  (Avahi) – Zertifikat hängt am Namen, nicht an der DHCP-IP; Root-CA wird
  unter `/certs/root-ca.crt` bereitgestellt und container-intern vertraut
- Web Push als Feature-Flag (`HAUSMEISTER_PUSH_ENABLED`) inkl. automatischer
  VAPID-Schlüsselerzeugung
- E-Mail-/SMTP-Zusammenfassung als primärer Benachrichtigungsweg; Zugangsdaten
  werden in der Web-UI hinterlegt und verschlüsselt gespeichert (Fernet,
  Schlüssel in `data/.secret_key`)
- Backup: ZIP-Export über die Web-UI, tägliche DB-Sicherung per systemd-Timer,
  konfigurierbares `HAUSMEISTER_BACKUP_DIR` (u. a. für NFS/CIFS-Mounts),
  Backup-Import über die Web-UI
- Systemd-Setup: `hausmeister.service`, `hausmeister-daily.timer` +
  `hausmeister-daily.service` (ruft `python -m app.services.scheduler --run-daily`
  auf – bewusst kein In-Process-Scheduler), `caddy.service`
- Installer zweistufig: `ct/hausmeister.sh` (Host: interaktive Netzwerk-/Storage-
  Abfrage, unprivilegierter Debian-13-LXC mit `onboot=1`) +
  `install/hausmeister-install.sh` (Container: idempotent, vollständige
  Fehlerdiagnostik, Verifikation aller Dienste inkl. Timer und Health-Check)
- `update.sh`: tag-basiertes Update mit Vorab-Backup, Migrationen und Verifikation
- Platzhalter-Aufgabenbibliothek (`data/templates/checklist.json`,
  `source: placeholder`) mit 34 Aufgaben über alle Bereiche
- `scripts/import_checklist.py`: JSON-/CSV-Import mit Upsert über den stabilen
  `slug` – Reimporte ändern keine bestehenden `task_instances`/`task_completions`
- Tests (Rekurrenzlogik, Aufgaben-API inkl. Import, REST-Flows inkl.
  Backup-Import, Einstellungen mit verschlüsseltem Passwort) und CI-Workflow
  (pytest, Alembic up/down/up, `bash -n`, ShellCheck)
- Anleitung „Zertifikat auf deinem Gerät bestätigen“ (README + in der App unter
  /help/certificate) für Android, iOS, Windows und Linux

### Bekannte Einschränkungen

- Die mitgelieferte Aufgabenbibliothek ist ein ausdrücklich gekennzeichneter
  Platzhalter und vor dem ersten produktiven Einsatz durch echte Checklisten-
  Inhalte zu ersetzen (Import-Tool, Matching über `slug`)
- Kein Login im MVP (Schema vorbereitet); Zugriff für LAN/VPN vorgesehen
- Web Push ohne bestätigtes Geräte-Zertifikat nicht nutzbar (dokumentiert)
- Kein sensordatenbasiertes/prädiktives Modell in dieser Version
