![SpeedyNitroS4 · OSCam Build Tool · speedy005](speedy_s4_banner.png)

<p align="center">
  <a href="https://github.com/speedy005/simplebuild4_speedy005"><img alt="GitHub repository" src="https://img.shields.io/badge/GitHub-speedy005-101e36?logo=github"></a>
  <a href="https://github.com/speedy005/simplebuild4_speedy005/tree/master"><img alt="Branch master" src="https://img.shields.io/badge/branch-master-1467c7?logo=git&logoColor=white"></a>
  <img alt="Version 2026.12.7" src="https://img.shields.io/badge/SpeedyNitroS4-2026.12.7-007ac2">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-20558e?logo=python&logoColor=white">
  <a href="COPYING"><img alt="GPL v3" src="https://img.shields.io/badge/license-GPLv3-125995"></a>
</p>

<!-- s4-release 2026.12.7 -->
# SpeedyNitroS4 · 2026.12.7

**[English](#english) · [Deutsch](#deutsch) · [Downloads](#downloads) · [Screenshots](#screenshots) · [Changelog](CHANGELOG.md) · [Credits](#credits)**

## Downloads

UPDATE requires the previous release. Use FULL for a new installation. Das UPDATE benötigt die direkte Vorversion. Für die Neuinstallation FULL verwenden.

| 2026.12.7 | English | Deutsch |
| --- | --- | --- |
| [FULL ZIP][full] | Complete installation for an empty directory | Vollständige Installation in einem leeren Ordner |
| [UPDATE ZIP][update] | Delta from the previous release only | Nur Änderungen gegenüber der Vorversion |
| [SHA-256][sums] | Checksums for both archives | Prüfsummen für beide Archive |

The links point to the [versioned GitHub release][release] and only work after publication. Before publication use the three local files in the release manager.

Die Links führen zum [GitHub-Release][release] und funktionieren erst nach Veröffentlichung. Vorher liegen alle drei Dateien im Release Manager unter `Releases/2026.12.7/`.

[full]: https://github.com/speedy005/simplebuild4_speedy005/releases/download/v2026.12.7/SpeedyNitroS4-2026.12.7-FULL.zip
[update]: https://github.com/speedy005/simplebuild4_speedy005/releases/download/v2026.12.7/SpeedyNitroS4-2026.12.7-UPDATE.zip
[sums]: https://github.com/speedy005/simplebuild4_speedy005/releases/download/v2026.12.7/SpeedyNitroS4-2026.12.7-SHA256SUMS.txt
[release]: https://github.com/speedy005/simplebuild4_speedy005/releases/tag/v2026.12.7

## Screenshots

**SIXEL · Startup and fixed left margin / Start und feste linke Leiste**

![SIXEL startup image](docs/startup.png) ![SIXEL menu image](docs/margin.png)

The original RGBA icon keeps its alpha channel. SIXEL leaves pixels outside the hexagon untouched. Both images were decoded from SpeedyNitroS4 terminal output in a WSL pseudo-terminal test. The Textual captures below show the ASCII fallback.

Das Original-PNG behält seinen Alphakanal. SIXEL lässt die Bildpunkte außerhalb des Sechsecks unberührt. Beide Bilder stammen aus der dekodierten Terminalausgabe im WSL-Pseudoterminal. Die folgenden Textual-Aufnahmen zeigen den ASCII-Ersatz.

**Native target · Natives Bauziel**  
![Blue SpeedyNitroS4 summary with the native target selected](docs/overview.png)

<details>
<summary><b>CLASSIC / COMPARE</b> · Git sources and commit selection / Quellen und Commit-Auswahl</summary>

![SpeedyNitroS4 patch author, GitHub project, branch and optional revision](docs/patches.png)
</details>

<details>
<summary><b>SPATCH</b> · Build labels and timing / Build-Texte und Zeitpunkt</summary>

![Metadaten für oscam.c und status.html mit Zeitsteuerung](docs/metadata.png)
</details>

Captured from the running Textual interface using an isolated example configuration. Die Aufnahmen zeigen die laufende Textual-Oberfläche mit einer getrennten Beispielkonfiguration.

## English

SpeedyNitroS4 brings the OSCam source, toolchain and build target together in one terminal. Select a target, inspect its options, build it and review the log without leaving SpeedyNitroS4.

| What's new | Where to find it |
| --- | --- |
| Blue theme, keyboard focus and compact function keys | **Ctrl+P** → theme → **s4-blue** |
| Summary, artifacts and output | **S**, **A**, **O** on the main screen |
| ZIP of local data via footer or command palette (delpiero) | **Ctrl+F8** |
| Optional purple theme | **Ctrl+P** → Theme → **s4-delpiero** |
| Two Git patch generators and an independent patch check | **F8** |
| Configurable C and WebIF build labels | **F8** → **SPATCH** |
| Version check, verified backup and rollback | Click the header version or use the commands below |

The SpeedyNitroS4 interface includes English, German and Italian. The patch panel offers ten languages. Select a language, save and reopen the panel.

### Install on Linux or Windows with WSL

Use a regular Linux account. You need Python 3.10 or later with venv, Git, unzip, SHA-256 tools and a compiler with Make. Additional build dependencies depend on the target. On Windows open an installed WSL distribution. Put the three files together and change to that directory. For a Windows download folder use `cd /mnt/c/Users/YOUR_NAME/Downloads`. Run the following in Linux or WSL.

```bash
sha256sum -c SpeedyNitroS4-2026.12.7-SHA256SUMS.txt &&
mkdir "$HOME/SpeedyNitroS4" &&
unzip -q SpeedyNitroS4-2026.12.7-FULL.zip -d "$HOME/SpeedyNitroS4" &&
cd "$HOME/SpeedyNitroS4" &&
python3 -m venv .venv &&
. .venv/bin/activate &&
python -m pip install 'textual>=5' 'PyYAML>=6' &&
chmod +x s4 &&
./s4 version &&
./s4
```

Check the checksum list against a trusted copy. The installer commands stop if the directory already exists. On later starts activate the environment again with `. .venv/bin/activate`. The launcher can install missing dependencies. Review it before use.

### Build prerequisites

SpeedyNitroS4 reuses its dependency checker for builds, library updates and F7 automation. An interactive run opens the existing installation dialog when tools are missing. Scheduled jobs stop and log missing tools. Review the proposed packages in the local terminal and confirm installation or cancel. SpeedyNitroS4 checks again before continuing. Web and unattended jobs cannot install packages. Cross toolchains and target libraries remain separate.

### Build a native target

1. Open **F3**. Configure the repository, select its branch and clone it. Keep a separate build checkout. Build options that clean or update a repository can remove local edits.
2. Open **F2** and configure the target with that source and the **native** toolchain. Review module choices, library dependencies, updates, patches and deployment options. Save the target.
3. Select it on the main screen. **F5** starts the build. Inspect **O** for diagnostics and **A** for artifacts. The standard output directory is `data/binaries/`.

For a saved target named `native`, the equivalent commands are:

```bash
./s4 targets
./s4 build native --make
```

### Local data backup

**Ctrl+F8** saves a verified ZIP under `data/backups/s4/`. It contains files relative to `data/`, excluding backups, toolchains, Git metadata, Python caches and links. Stop writing jobs first. Keep these unencrypted archives private. To restore, stop SpeedyNitroS4, extract to an empty folder and copy selected files back into `data/`.

### Create and verify a patch

Use [speedy005/oscam-git](https://github.com/speedy005/oscam-git) as the SpeedyNitroS4 source. Its configured URL and Git origin must agree. Use **F8** from the main menu or the repository screen. Choose **CLASSIC** or **COMPARE**, enter the author and select **Create patch**. Tab and Shift+Tab move between controls.

| Method | Base | Target |
| --- | --- | --- |
| **CLASSIC** | Local HEAD checked against the source repository | GitHub owner/project and branch. Use the latest commit or a full 40-digit hexadecimal commit reachable from that branch. |
| **COMPARE** | Local HEAD must equal the current source master | `speedy005/oscam-emu-new` on master. Top-level `.github`, `.gitlab` and `emu` are excluded. |

SpeedyNitroS4 reconstructs the target tree in a separate Git index, checks reverse applicability and tests the patch against the local checkout. A changed output has a hash-verified backup. No differences leave the old patch in place.

Review `data/patches/oscam-emu.patch` and select **Check patch**. Generated patches include the base and target commit, tree ID and SHA-256 checks. Creating a patch leaves the checkout unchanged. To apply it, return to **F3**, open **Patches**, select the intended file and press **F5**. Review the diff before building.

**Source selection.** If the current source is unrelated, F8 selects the sole configured speedy005/oscam-git checkout. Use F3 to clone it if missing. The existing Streamboard checkout and saved targets stay separate. To build the patched sources, select the same repository in the target. Git updates of SpeedyNitroS4 require the installed manifest in the history of the SpeedyNitroS4 master branch.

### SPATCH and build metadata

Choose **SPATCH** under **F8** or open **Shift+F8** directly. **Apply metadata** writes the displayed values now. **Save** stores the form for that repository in `data/oscam-<name>.speedy.json`. The default is manual. You can apply after checkout or after successful repository patching, or skip the next checkout once.

- `oscam.c` displays the CAM name, C build text and target information. Automatic builds with an active metadata block use the selected toolchain, compiler options and recorded library versions.
- `webif/status/status.html` shows the escaped blue build label immediately before **Commit**.
- Both files are backed up in `data/backups/spatch-…/`. Missing or ambiguous markers stop the edit. If a patch touches the same lines, start clean and choose the timing after patching.

### Updates and recovery

The SpeedyNitroS4 updater uses [speedy005/simplebuild4_speedy005](https://github.com/speedy005/simplebuild4_speedy005) on **master** independently of the OSCam source. Startup checks are enabled by default. **U** opens a reported update. Review the version, commit and file count. Cancel is selected initially.

```bash
./s4 update --check
./s4 update
```

Stop other instances and jobs first. Back up the entire installation including `data/`. Confirm the CLI prompt with `UPDATE` followed by a space and the offered version. Restart manually. SpeedyNitroS4 checks the project, branch, version, paths and SHA-256 manifest. Local edits to managed files, new path collisions and downgrades stop the update. Checksums check integrity. They do not authenticate the publisher.

**UPDATE** requires the immediately preceding release. Extract it outside the installation and run `./s4 update --package /path/to/extracted-update` from the installed directory. For an unmodified 158-file Streamboard checkout, the original 159-file tree or the supported legacy WSL installation, extract **FULL** separately and run the following from that directory. The updater verifies one complete baseline before writing.

```bash
python3 -IB s4_update.py --install-to /path/to/installed-s4 --check
python3 -IB s4_update.py --install-to /path/to/installed-s4
```

Keep `.s4-updates/`. Use `./s4 update --rollback` to undo the last completed update or `./s4 update --recover` after interruption. Confirm with `RESTORE`. If the launcher is unavailable, use the extracted updater with `--install-to` and `--recover`. Git metadata stays untouched. Avoid mixing this updater with manual pulls in the installation.

## Deutsch

SpeedyNitroS4 verbindet OSCam-Quelle, Toolchain und Bauziel im Terminal. Du kannst Einstellungen prüfen, einen Build starten und die Ergebnisse direkt in SpeedyNitroS4 ansehen.

| Neu in SpeedyNitroS4 | Bedienung |
| --- | --- |
| Blaues Farbschema, sichtbarer Fokus und kompakte Funktionstasten | **Strg+P** → Farbschema → **s4-blue** |
| Übersicht, Ergebnisse und Ausgabe | **S**, **A**, **O** im Hauptfenster |
| Daten-ZIP über Fußzeile oder Befehlspalette (delpiero) | **Strg+F8** |
| Optionales violettes Design | **Strg+P** → Theme → **s4-delpiero** |
| Zwei Git-Patchverfahren und separate Patchprüfung | **F8** |
| Konfigurierbare Build-Texte für C und WebIF | **F8** → **SPATCH** |
| Versionsprüfung, Sicherung und Rollback | Versionsnummer anklicken oder die Befehle unten verwenden |

Die SpeedyNitroS4-Oberfläche enthält Deutsch, Englisch und Italienisch. Im Patchfenster kannst du aus zehn Sprachen wählen. Speichere die Auswahl und öffne das Fenster erneut.

### Installation unter Linux und Windows mit WSL

Verwende ein normales Linux-Benutzerkonto. Benötigt werden Python ab 3.10 mit venv, Git, unzip, SHA-256-Werkzeuge, ein Compiler und Make. Weitere Abhängigkeiten richten sich nach dem Ziel. Unter Windows eine eingerichtete WSL-Distribution öffnen. Die drei Dateien im gleichen Ordner ablegen und dorthin wechseln, etwa mit `cd /mnt/c/Users/DEIN_NAME/Downloads`.

Vergleiche die Prüfsummenliste mit einer vertrauenswürdigen Kopie. Die folgende Befehlsfolge arbeitet in Linux oder WSL und stoppt, wenn der Zielordner bereits existiert.

```bash
sha256sum -c SpeedyNitroS4-2026.12.7-SHA256SUMS.txt &&
mkdir "$HOME/SpeedyNitroS4" &&
unzip -q SpeedyNitroS4-2026.12.7-FULL.zip -d "$HOME/SpeedyNitroS4" &&
cd "$HOME/SpeedyNitroS4" &&
python3 -m venv .venv &&
. .venv/bin/activate &&
python -m pip install 'textual>=5' 'PyYAML>=6' &&
chmod +x s4 &&
./s4 version &&
./s4
```

Bei späteren Starts im Programmordner die Umgebung mit `. .venv/bin/activate` aktivieren. Das Startskript kann fehlende Abhängigkeiten installieren. Vorher prüfen.

### Voraussetzungen für Builds

Builds, Bibliotheksupdates und F7 verwenden die vorhandene Abhängigkeitsprüfung. Bei fehlenden Werkzeugen öffnet sich beim manuellen Start der bestehende Installationsdialog. Geplante Aufträge stoppen mit einem Protokolleintrag. Im lokalen Terminal kannst du die vorgeschlagenen Pakete prüfen und die Installation bestätigen oder abbrechen. SpeedyNitroS4 prüft vor dem Fortsetzen erneut. Weboberfläche und unbeaufsichtigte Aufträge installieren keine Pakete. Cross-Toolchains und Zielbibliotheken bleiben separat.

### Natives Ziel bauen

1. Mit **F3** das Repository einrichten. Branch wählen und Quelle klonen. Verwende einen eigenen Build-Ordner. Bereinigung und Aktualisierung können lokale Änderungen verwerfen.
2. Mit **F2** das Bauziel öffnen und die Quelle sowie die Toolchain **native** wählen. Module, Bibliotheken, Updates, Patches und Übertragungseinstellungen prüfen. Ziel speichern.
3. Ziel im Hauptfenster auswählen und mit **F5** bauen. **O** zeigt das Protokoll, **A** die Ergebnisse. Das Standardverzeichnis ist `data/binaries/`.

Für das gespeicherte Ziel `native` funktioniert auch die Kommandozeile.

```bash
./s4 targets
./s4 build native --make
```

### Lokale Datensicherung

**Strg+F8** speichert eine geprüfte ZIP unter `data/backups/s4/`. Sie enthält Dateien relativ zu `data/` ohne Backups, Toolchains, Git-Metadaten, Python-Caches und Links. Schreibende Jobs vorher stoppen. Die unverschlüsselten Archive vertraulich behandeln. Zur Wiederherstellung SpeedyNitroS4 beenden, in einen leeren Ordner entpacken und ausgewählte Dateien nach `data/` zurückkopieren.

### Patch erstellen und prüfen

In SpeedyNitroS4 [speedy005/oscam-git](https://github.com/speedy005/oscam-git) als Quelle einrichten. SpeedyNitroS4 prüft die konfigurierte Adresse und das tatsächliche Git-Origin. Im Hauptmenü oder im Repository **F8** wählen. **CLASSIC** oder **COMPARE** anklicken, Autor eintragen und **Patch erstellen** wählen. Tab und Umschalt+Tab wechseln zwischen den Feldern.

| Verfahren | Basis | Ziel |
| --- | --- | --- |
| **CLASSIC** | Lokaler HEAD, gegen die Quelle geprüft | GitHub-Projekt und Branch frei wählen. Leeres Commit-Feld verwendet die Spitze des Branches. Eine vollständige Commit-ID mit 40 Hexadezimalzeichen muss zum Branch gehören. |
| **COMPARE** | Lokaler HEAD muss dem aktuellen master der Quelle entsprechen | `speedy005/oscam-emu-new` auf master. Die obersten Verzeichnisse `.github`, `.gitlab` und `emu` werden ausgelassen. |

SpeedyNitroS4 rekonstruiert den Zielbaum mit einem separaten Git-Index, prüft die Umkehrbarkeit und testet die Anwendbarkeit auf dem lokalen Checkout. Vor dem Austausch eines vorhandenen Patches prüft SpeedyNitroS4 die Sicherung per SHA-256. Bei leerem Vergleich bleibt der bisherige Patch erhalten.

Prüfe `data/patches/oscam-emu.patch` mit **Patch prüfen**. Der erzeugte Patch enthält beide Commit-IDs, die Baum-ID und SHA-256-Prüfsummen. Die Erstellung verändert den Checkout nicht. Erst zum Anwenden unter **F3 → Patches** die gewünschte Datei auswählen und **F5** drücken. Vor dem Build die Änderungen kontrollieren.

**Quellenauswahl.** Bei einer anderen aktiven Quelle wechselt F8 zum eindeutigen Eintrag für speedy005/oscam-git. Fehlt die Arbeitskopie, unter F3 klonen. Die bisherige Streamboard-Arbeitskopie und bestehende Build-Ziele bleiben getrennt. Zum Bauen der angepassten Quellen im Ziel dasselbe Repository wählen. Der Git-Updater setzt voraus, dass das installierte Manifest in der Historie von SpeedyNitroS4 auf master enthalten ist.

### SPATCH und Build-Informationen

Unter **F8** den Eintrag **SPATCH** auswählen oder mit **Umschalt+F8** direkt öffnen. **Metadaten anwenden** schreibt die angezeigten Werte sofort. **Speichern** hinterlegt die Einstellungen je Repository unter `data/oscam-<Name>.speedy.json`. Die Vorgabe ist manuell. Alternativ direkt nach Checkout oder nach erfolgreichem Repo-Patch anwenden. Der nächste Checkout kann einmalig ausgelassen werden.

- `oscam.c` zeigt Camname, C-Build-Text und Zielinformationen. Bei aktivem automatischem Metadatenblock ergänzt SpeedyNitroS4 Toolchain, Compileroptionen und erfasste Bibliotheksversionen.
- `webif/status/status.html` erhält den HTML-geschützten blauen Build-Text direkt vor **Commit**.
- Beide Dateien werden unter `data/backups/spatch-…/` gesichert. Bei fehlenden oder mehrdeutigen Markierungen bricht SpeedyNitroS4 ab. Ändert ein Patch dieselben Zeilen, mit sauberer Quelle beginnen und den Zeitpunkt nach dem Repo-Patch wählen.

### Aktualisierung und Wiederherstellung

Der SpeedyNitroS4-Updater verwendet fest [speedy005/simplebuild4_speedy005](https://github.com/speedy005/simplebuild4_speedy005) auf **master**. Die OSCam-Quelle ist davon unabhängig. Die Prüfung beim Start ist standardmäßig aktiv. Bei einer Meldung öffnet **U** die Details. Version, Commit und Dateianzahl prüfen. **Abbrechen** ist vorausgewählt.

```bash
./s4 update --check
./s4 update
```

Andere Instanzen und Aufgaben vorher beenden. Den gesamten Ordner einschließlich `data/` sichern. Auf der Kommandozeile mit `UPDATE`, einem Leerzeichen und der angebotenen Version bestätigen. Danach manuell neu starten. SpeedyNitroS4 prüft Projekt, Branch, Version, Pfade und SHA-256-Manifest. Änderungen an verwalteten Dateien, Namenskonflikte und ältere Versionen stoppen das Update. Prüfsummen belegen die Integrität. Die Quelle muss separat vertrauenswürdig sein.

**UPDATE** setzt die direkte Vorversion voraus. Separat entpacken und im installierten Verzeichnis `./s4 update --package /pfad/zum/entpackten-update` ausführen. Für den unveränderten Streamboard-Stand mit 158 Dateien, das Original mit 159 Dateien oder den unterstützten älteren WSL-Stand **FULL** separat entpacken und dort die folgenden Befehle ausführen. Der Updater prüft den gesamten Ausgangsstand vor dem Schreiben.

```bash
python3 -IB s4_update.py --install-to /pfad/zur/installation --check
python3 -IB s4_update.py --install-to /pfad/zur/installation
```

Den Ordner `.s4-updates/` aufbewahren. Mit `./s4 update --rollback` das letzte abgeschlossene Update rückgängig machen. Nach einer Unterbrechung `./s4 update --recover` verwenden. Mit `RESTORE` bestätigen. Falls der Starter fehlt, den entpackten Updater mit `--install-to` und `--recover` ausführen. Die Git-Metadaten bleiben erhalten. Im Installationsordner keine manuellen Git-Pulls mit dem Updater mischen.

## Credits

<img src="speedy_s4_icon.png" width="72" alt="SpeedyNitroS4">

**WXbet** · **mod by speedy005** · SimpleBuild4 and S3 patch workflow  
Backup and optional theme inspired by **delpiero** · Backup und optionales Design nach **delpiero**  
In memory of **gorgone** · In Erinnerung an **gorgone**

[Changelog](CHANGELOG.md) · [Release notes](RELEASE-NOTES.md) · [GNU GPL v3](COPYING) · [Upstream documentation / Originaldokumentation](UPSTREAM.md)

Use this page for the SpeedyNitroS4 update procedure. Für Updates dieser Ausgabe gilt die Anleitung auf dieser Seite.

### Terminal graphics · Terminalgrafik

**Windows and WSL.** The interactive launcher uses the original PNG in a transparent Windows Presentation Foundation window. The three-second timer begins after the first frame. If PowerShell or WPF is unavailable, the launcher uses the terminal. The fixed logo stays left of the scrollable area on the main screen, in dialogs, and alongside build output and logs.

**Windows und WSL.** Beim interaktiven Start zeigt ein transparentes WPF-Fenster das Original-PNG. Die drei Sekunden beginnen mit dem ersten sichtbaren Bild. Ohne PowerShell oder WPF verwendet SpeedyNitroS4 das Terminal. Das Logo bleibt links neben den scrollbaren Bereichen der Menüs, Dialoge und Protokolle stehen.

| Mode / Modus | English | Deutsch |
| --- | --- | --- |
| `bash ./s4` | Probe SIXEL and cell size before Textual. | SIXEL und Zellgröße vor Textual erkennen. |
| `S4_LOGO=sixel bash ./s4` | Force SIXEL on a compatible terminal. | SIXEL in einem kompatiblen Terminal erzwingen. |
| `S4_LOGO=ascii bash ./s4` | Text only, including startup. | Textlogo auch beim Start. |

The sidebar uses ImageMagick with SIXEL support or the Windows helper. Without a compatible graphics protocol, including in tmux and screen, SpeedyNitroS4 displays blue ASCII. A larger terminal gives the logo more physical pixels.

Für die Seitenleiste verwendet SpeedyNitroS4 ImageMagick mit SIXEL oder den Windows-Helfer. Ohne Grafikunterstützung sowie in tmux und screen erscheint das blaue ASCII-Logo. Ein größeres Fenster bietet dem Logo mehr Bildpunkte.
