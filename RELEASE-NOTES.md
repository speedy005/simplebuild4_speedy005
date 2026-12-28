# 2026.12.2

## English

- Based on the supplied 158-file simplebuild4-master tree. Its files match the earlier upstream base. The Speedy005 changes and manual GitHub workflow are retained.
- The FULL updater now recognizes this tree without a GitHub workflow. Mixed or modified managed files stop the update.
- Use UPDATE only from 2026.12.1. Extract separately and run `./s4 update --package /path/to/update`. Use `./s4 update --rollback` to restore the previous installation.

## Deutsch

- Alle 158 Dateien aus simplebuild4-master stimmen mit der bisherigen Upstream-Basis überein. Die Speedy005-Anpassungen und der manuell gestartete GitHub-Workflow bleiben erhalten.
- Der FULL-Updater erkennt jetzt auch diesen Stand ohne GitHub-Workflow. Bei gemischten oder geänderten verwalteten Dateien stoppt die Aktualisierung.
- UPDATE nur für 2026.12.1 separat entpacken und mit `./s4 update --package /pfad/zum/update` einspielen. Zurück mit `./s4 update --rollback`.
