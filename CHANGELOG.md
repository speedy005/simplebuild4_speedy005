# 2026.12.6

## English

- Builds, library updates and F7 use the existing dependency checker. Local users can confirm missing system packages. Scheduled jobs stop when tools are missing.
- GNU linker diagnostics now include incompatible objects and missing libraries. The corrected Gigablue profile omits the incompatible SuperH STAPI archive. A user-confirmed F7 build on S4 2026.12.5 completed in 115 seconds with no warnings or errors. Existing profiles are preserved.

## Deutsch

- Builds, Bibliotheksupdates und F7 verwenden die vorhandene Abhängigkeitsprüfung. Fehlende Systempakete können lokal bestätigt werden. Geplante Aufträge stoppen bei fehlenden Werkzeugen.
- Das Protokoll zeigt inkompatible Objektdateien und fehlende Bibliotheken des GNU-Linkers. Das korrigierte Gigablue-Profil verzichtet auf das inkompatible SuperH-STAPI-Archiv. Der bestätigte F7-Build unter S4 2026.12.5 lief in 115 Sekunden ohne Warnungen oder Fehler durch. Bestehende Profile bleiben erhalten.

# 2026.12.5

## English

- Check host tools before builds and library updates. Local installation requires confirmation and a successful recheck.
- Protect the fixed logo during partial Textual updates in F4, including progress and log output.

## Deutsch

- S4 prüft vor Builds und Bibliotheksupdates die benötigten Werkzeuge. Die lokale Installation erfordert eine Bestätigung und eine erfolgreiche Nachprüfung.
- Teilaktualisierungen in F4 schützen den festen Logobereich auch bei Fortschrittsanzeigen und laufenden Logs.

# 2026.12.4

## English

- Keep the left logo in place during menu changes, scrolling and log output. Text updates skip cells occupied by the SIXEL graphic.
- Reuse the image at the same size. The original transparent PNG, sharpening, startup screen and ASCII fallback are unchanged.
- The header, web interface and README now credit WXbet · mod by speedy005.
- The UPDATE archive applies to 2026.12.3.

## Deutsch

- Das Logo bleibt bei Menüwechseln, beim Scrollen und bei Logausgaben links stehen. Textaktualisierungen sparen die belegte Bildfläche aus.
- Bei gleicher Größe wird die Grafik wiederverwendet. Das transparente Original-PNG, die Schärfung, das Startbild und die ASCII-Darstellung bleiben unverändert.
- Kopfzeile, Weboberfläche und README nennen WXbet · mod by speedy005.
- Das UPDATE-Archiv setzt 2026.12.3 voraus.

# 2026.12.3

## English

- Test update from 2026.12.2 to verify version detection, installation and rollback. No changes to program code or settings.

## Deutsch

- Testupdate von 2026.12.2 zur Prüfung von Versionserkennung, Installation und Rollback. Programmcode und Einstellungen bleiben unverändert.

# 2026.12.2

## English

- Based on the supplied 158-file simplebuild4-master tree. Its files match the earlier upstream base. The Speedy005 changes and manual GitHub workflow are retained.
- The FULL updater now recognizes this tree without a GitHub workflow. Mixed or modified managed files stop the update.
- Use UPDATE only from 2026.12.1. Extract separately and run `./s4 update --package /path/to/update`. Use `./s4 update --rollback` to restore the previous installation.

## Deutsch

- Alle 158 Dateien aus simplebuild4-master stimmen mit der bisherigen Upstream-Basis überein. Die Speedy005-Anpassungen und der manuell gestartete GitHub-Workflow bleiben erhalten.
- Der FULL-Updater erkennt jetzt auch diesen Stand ohne GitHub-Workflow. Bei gemischten oder geänderten verwalteten Dateien stoppt die Aktualisierung.
- UPDATE nur für 2026.12.1 separat entpacken und mit `./s4 update --package /pfad/zum/update` einspielen. Zurück mit `./s4 update --rollback`.

# 2026.12.1

- Blue keyboard navigation and localized tabs / Blaue Tastaturnavigation und übersetzte Reiter
- Checked Git updates with recovery / Geprüfte Git-Updates mit Wiederherstellung
- Manual upstream comparison / Manueller Vergleich mit Streamboard
- FULL and UPDATE archives / FULL- und UPDATE-Archive
- CLASSIC and COMPARE with commit, patch and tree checks / Commit-, Patch- und Baumprüfung
- SPATCH with repository-specific settings and ten languages / Metadaten je Repository in zehn Sprachen
- Blue banner, live UI screenshots and versioned downloads / Blaues Banner, Bildschirmaufnahmen und versionierte Downloads

- Three-second S4 hexagon and fixed left rail / S4-Sechseck für drei Sekunden und feste linke Logoleiste
- F8 selects the unique verified OSCam source / F8 wählt die eindeutige geprüfte OSCam-Quelle
- Independent Git update checks for S4 on master / Separate Git-Prüfung für S4 auf master

- Native WPF startup and SIXEL sidebar / Nativer WPF-Start und feste SIXEL-Seitenleiste
- Higher contrast for text, field borders, selection and caret / Stärkere Kontraste für Text, Rahmen, Auswahl und Eingabemarke
