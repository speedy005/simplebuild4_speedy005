"""Path management for s4 directories."""

import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Paths:
    """Central registry of all s4 directory paths."""

    root: Path          # project root (where s4.py lives)
    defaults_dir: Path  # shipped default configs
    targets_dir: Path   # saved target configs (yaml)
    repos_dir: Path     # checked out source repos
    repos_config: Path  # repos.yaml config file
    backup_dir: Path    # repo backups
    toolchains_dir: Path  # installed toolchains
    toolchains_defaults: Path  # shipped toolchain registry (defaults/toolchains.yaml)
    toolchains_local: Path     # user toolchain additions (data/toolchains.local.yaml)
    libraries_local: Path      # user library overrides (data/libraries.local.yaml)
    logs_dir: Path
    patches_dir: Path
    binaries_dir: Path
    downloads_dir: Path
    bin_dir: Path              # data/bin/ for custom tool symlinks (upx etc.)
    builders_dir: Path         # data/builders/ for toolchain builders (crosstool-ng etc.)
    templates_defaults: Path   # defaults/templates/ shipped toolchain templates
    templates_local: Path      # data/templates/ user-added templates
    translation_dir: Path
    translation_user_dir: Path     # data/translation/ user overlay (overrides bundled keys)
    yaml_backup_dir: Path          # data/backup/yaml/ for startup backups
    automation_yaml: Path          # data/automation.yaml
    automation_state_yaml: Path    # data/automation_state.yaml
    automation_logs_dir: Path      # data/logs/automation/

    @classmethod
    def detect(cls) -> "Paths":
        root = Path(__file__).resolve().parent.parent
        data = root / "data"
        return cls(
            root=root,
            defaults_dir=root / "defaults",
            targets_dir=data / "targets",
            repos_dir=data / "repos",
            repos_config=data / "repos.yaml",
            backup_dir=data / "backups",
            toolchains_dir=data / "toolchains",
            toolchains_defaults=root / "defaults" / "toolchains.yaml",
            toolchains_local=data / "toolchains.local.yaml",
            libraries_local=data / "libraries.local.yaml",
            logs_dir=data / "logs",
            patches_dir=data / "patches",
            binaries_dir=data / "binaries",
            downloads_dir=data / "downloads",
            bin_dir=data / "bin",
            builders_dir=data / "builders",
            templates_defaults=root / "defaults" / "templates",
            templates_local=data / "templates",
            translation_dir=root / "translation",
            translation_user_dir=data / "translation",
            yaml_backup_dir=data / "backups" / "yaml",
            automation_yaml=data / "automation.yaml",
            automation_state_yaml=data / "automation_state.yaml",
            automation_logs_dir=data / "logs" / "automation",
        )

    def ensure_dirs(self) -> None:
        """Create all data directories and seed defaults if needed."""
        for d in (
            self.targets_dir, self.repos_dir, self.backup_dir,
            self.toolchains_dir,
            self.logs_dir, self.patches_dir, self.binaries_dir, self.downloads_dir,
            self.bin_dir, self.builders_dir, self.templates_local,
            self.yaml_backup_dir,
            self.translation_user_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

        # Seed the user translation overlay README on first run so users
        # discover the override mechanism. The defaults/translation dir
        # ships only this README — actual default translations live in
        # the top-level translation/ package.
        readme_default = self.defaults_dir / "translation" / "README.yaml"
        readme_dest = self.translation_user_dir / "README.yaml"
        if readme_default.exists() and not readme_dest.exists():
            shutil.copy2(readme_default, readme_dest)

        # seed default targets on first run — the shipped defaults/
        # directory holds target samples alongside registry files
        # (toolchains.yaml, libraries.yaml, builders.yaml, patches.yaml).
        # Only the target samples should end up in data/targets/.
        _not_targets = {
            "toolchains.yaml",
            "libraries.yaml",
            "builders.yaml",
            "patches.yaml",
            "dependencies.yaml",
        }
        if self.defaults_dir.is_dir():
            for default in self.defaults_dir.glob("*.yaml"):
                # Top-level only — never pull files out of subdirs like
                # defaults/translation/README.yaml even if a future glob
                # change accidentally broadens the scan.
                if default.parent != self.defaults_dir:
                    continue
                if default.name in _not_targets:
                    continue
                dest = self.targets_dir / default.name
                if not dest.exists():
                    shutil.copy2(default, dest)

        # seed data/patches.yaml from defaults/patches.yaml on first
        # run so the Repository screen's Download button has a real
        # (commented-out) config to start from.
        #
        # On subsequent runs, if data/patches.yaml still has an empty
        # patches list (user never added anything), re-seed from
        # defaults/patches.yaml so updates to the shipped patch catalog
        # reach existing installs automatically. As soon as the user
        # has at least one entry, we never touch it again.
        patches_default = self.defaults_dir / "patches.yaml"
        patches_dest = self.repos_config.parent / "patches.yaml"
        if patches_default.exists():
            if not patches_dest.exists():
                shutil.copy2(patches_default, patches_dest)
            else:
                try:
                    import yaml as _yaml
                    _data = _yaml.safe_load(
                        patches_dest.read_text(encoding="utf-8")
                    ) or {}
                    _list = _data.get("patches") if isinstance(_data, dict) else None
                    if not _list:
                        # Empty ``patches:`` list = still vanilla → replace.
                        shutil.copy2(patches_default, patches_dest)
                except Exception:
                    pass

    def backup_data(self) -> tuple[Path, int]:
        """Create and verify a local ZIP of data (idea by delpiero)."""
        import os
        import stat
        import tempfile
        import zipfile
        from datetime import datetime

        data = self.root / "data"
        destination = data / "backups" / "s4"
        for directory in (data, destination.parent, destination):
            if directory.is_symlink():
                raise OSError(f"Symlink: {directory}")
            if directory != data:
                directory.mkdir(exist_ok=True, mode=0o700)

        def abort(error):
            raise error

        prefix = datetime.now().strftime("S4_%Y%m%d_%H%M%S_")
        with tempfile.NamedTemporaryFile(dir=destination, prefix=prefix,
                                         suffix=".part", delete=False) as tmp:
            partial = Path(tmp.name)
        try:
            count = 0
            with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as archive:
                for base, dirs, names in os.walk(data, onerror=abort):
                    folder = Path(base)
                    dirs[:] = [d for d in dirs if d not in {".git", "__pycache__", "toolchains"}
                               and folder / d != destination.parent
                               and not (folder / d).is_symlink()]
                    for name in names:
                        source = folder / name
                        before = source.lstat()
                        if not stat.S_ISREG(before.st_mode) or name == ".git":
                            continue
                        archive.write(source, source.relative_to(data).as_posix())
                        after = source.lstat()
                        if (before.st_ino, before.st_size, before.st_mtime_ns) != (
                                after.st_ino, after.st_size, after.st_mtime_ns):
                            raise OSError(f"File changed: {source}")
                        count += 1
            if not count:
                raise ValueError(f"No files: {data}")
            with zipfile.ZipFile(partial) as archive:
                bad = archive.testzip()
                if bad is not None or len(archive.infolist()) != count:
                    raise zipfile.BadZipFile(bad or "File count mismatch")
            final = partial.with_suffix(".zip")
            partial.rename(final)
            return final, count
        finally:
            partial.unlink(missing_ok=True)

    def backup_yaml(self) -> None:
        """Backup all user YAML config files to data/backup/yaml/.

        Overwrites previous backups. Only copies files that exist and
        can be parsed as valid YAML.
        """
        import yaml

        # Single files
        for src in (
            self.toolchains_local,
            self.libraries_local,
            self.repos_config,
            self.root / "data" / "settings.yaml",
        ):
            if src.exists():
                try:
                    yaml.safe_load(src.read_text(encoding="utf-8"))
                    shutil.copy2(src, self.yaml_backup_dir / src.name)
                except Exception:
                    pass  # skip broken files

        # Target files
        if self.targets_dir.is_dir():
            targets_backup = self.yaml_backup_dir / "targets"
            targets_backup.mkdir(parents=True, exist_ok=True)
            for f in self.targets_dir.glob("*.yaml"):
                try:
                    yaml.safe_load(f.read_text(encoding="utf-8"))
                    shutil.copy2(f, targets_backup / f.name)
                except Exception:
                    pass
