"""s4 automation — cron-based job automation via system crontab.

Jobs are defined in data/automation.yaml and executed via CLI:
  ./s4 run-job <name>

Crontab entries are managed per s4 installation using marker comments
so multiple s4 instances don't interfere with each other.
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

import yaml


# ---------------------------------------------------------------------------
# Human-readable cron description
# ---------------------------------------------------------------------------

_DOW_NAMES = {0: "Sunday", 1: "Monday", 2: "Tuesday", 3: "Wednesday",
              4: "Thursday", 5: "Friday", 6: "Saturday"}


def _parse_cron_field(expr: str, min_val: int, max_val: int) -> set[int]:
    """Parse a single cron field into a set of allowed values."""
    result: set[int] = set()
    for part in expr.split(","):
        part = part.strip()
        step = 1
        if "/" in part:
            base, step_s = part.split("/", 1)
            try:
                step = int(step_s)
            except ValueError:
                step = 1
            part = base
        if part == "*":
            lo, hi = min_val, max_val
        elif "-" in part:
            try:
                lo, hi = (int(x) for x in part.split("-", 1))
            except ValueError:
                continue
        else:
            try:
                lo = hi = int(part)
            except ValueError:
                continue
        for v in range(lo, hi + 1, step):
            if min_val <= v <= max_val:
                result.add(v)
    return result


def cron_next_run(expr: str, from_dt: "datetime | None" = None, max_years: int = 2) -> "datetime | None":
    """Compute the next matching datetime for a 5-field cron expression.

    Returns None if the expression is invalid or no match within max_years.
    """
    try:
        fields = expr.strip().split()
        if len(fields) != 5:
            return None
        mins = _parse_cron_field(fields[0], 0, 59)
        hours = _parse_cron_field(fields[1], 0, 23)
        doms = _parse_cron_field(fields[2], 1, 31)
        months = _parse_cron_field(fields[3], 1, 12)
        dows = _parse_cron_field(fields[4], 0, 6)  # 0=Sunday
        if not all([mins, hours, doms, months, dows]):
            return None
    except Exception:
        return None

    now = (from_dt or datetime.now()).replace(second=0, microsecond=0)
    # Start at next minute
    from datetime import timedelta
    candidate = now + timedelta(minutes=1)
    end = now.replace(year=now.year + max_years)
    while candidate <= end:
        if (candidate.month in months and
            candidate.day in doms and
            candidate.hour in hours and
            candidate.minute in mins and
            (candidate.isoweekday() % 7) in dows):
            return candidate
        candidate += timedelta(minutes=1)
        # Fast-forward optimisations
        if candidate.minute not in mins:
            # Jump to next allowed minute in same hour if possible
            future_mins = [m for m in mins if m > candidate.minute]
            if future_mins:
                candidate = candidate.replace(minute=min(future_mins))
            else:
                candidate = (candidate.replace(minute=0) + timedelta(hours=1))
    return None


def cron_to_human(expr: str) -> str:
    """Convert a 5-field cron expression to a human-readable description."""
    try:
        fields = expr.strip().split()
        if len(fields) != 5:
            return ""

        minute, hour, dom, month, dow = fields

        # Accept: *  */N  N  N-M  N-M/S  and comma-separated lists of these
        _cron_re = re.compile(
            r'^(\*(/\d+)?|\d+(-\d+)?(/\d+)?(,\d+(-\d+)?(/\d+)?)*)$'
        )
        for f in fields:
            if not _cron_re.match(f):
                return ""

        parts = []

        if minute.startswith("*/") and hour == "*":
            parts.append(f"Every {minute[2:]} minutes")
        elif minute == "*" and hour.startswith("*/"):
            parts.append(f"Every {hour[2:]} hours")
        elif minute == "*" and hour == "*":
            parts.append("Every minute")
        elif hour == "*":
            parts.append(f"Every hour at :{minute.zfill(2)}")
        elif minute.startswith("*/"):
            parts.append(f"Every {minute[2:]} minutes during hour {hour}")
        else:
            parts.append(f"At {hour.zfill(2)}:{minute.zfill(2)}")

        if dom != "*":
            if "," in dom:
                parts.append(f"on days {dom}")
            elif "-" in dom:
                parts.append(f"on days {dom}")
            elif dom.startswith("*/"):
                parts.append(f"every {dom[2:]} days")
            else:
                parts.append(f"on day {dom}")

        _month_names = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
                        7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"}
        if month != "*":
            if "," in month:
                names = [_month_names.get(int(m), m) for m in month.split(",")]
                parts.append(f"in {', '.join(names)}")
            elif "-" in month:
                lo, hi = month.split("-", 1)
                parts.append(f"from {_month_names.get(int(lo), lo)} to {_month_names.get(int(hi), hi)}")
            else:
                parts.append(f"in {_month_names.get(int(month), month)}")

        if dow != "*":
            if dow == "1-5":
                parts.append("on weekdays")
            elif dow == "0,6":
                parts.append("on weekends")
            elif "," in dow:
                names = [_DOW_NAMES.get(int(d), d) for d in dow.split(",")]
                parts.append(f"on {', '.join(names)}")
            elif "-" in dow:
                lo, hi = dow.split("-", 1)
                parts.append(f"from {_DOW_NAMES.get(int(lo), lo)} to {_DOW_NAMES.get(int(hi), hi)}")
            else:
                parts.append(f"on {_DOW_NAMES[int(dow)]}")

        return ", ".join(parts)
    except (ValueError, KeyError, IndexError):
        return ""


# ---------------------------------------------------------------------------
# Schedule config
# ---------------------------------------------------------------------------

@dataclass
class JobConfig:
    """A single automation job."""
    name: str = ""
    enabled: bool = True
    cron: str = ""           # 5-field cron expression
    actions: list[str] = field(default_factory=list)
    targets: list[str] = field(default_factory=list)
    repos: list[str] = field(default_factory=list)
    toolchains: list[str] = field(default_factory=list)
    templates: list[str] = field(default_factory=list)


_ACTION_MIGRATION = {
    "build": "build-targets-force",
    "poll_repos": "update-repositories",
    "poll_and_build": "update-repositories",
    "update_libs": "update-libraries",
}


def _migrate_actions(actions: list[str]) -> list[str]:
    return [_ACTION_MIGRATION.get(a, a) for a in actions]


def _resolve_installed_version(
    tc_dir: Path, sysroot: str, lib_name: str, native: bool, fallback: str
) -> str:
    """After a successful build_library, return the version pkg-config
    reports for the freshly installed lib. Falls back to the version that
    was passed to build_library when the rescan can't find it (which
    shouldn't happen if the build truly succeeded)."""
    try:
        from core.toolchain import scan_libraries
        for lib in scan_libraries(tc_dir, sysroot, native=native):
            if lib.name == lib_name and lib.found and lib.version:
                return lib.version
    except Exception:
        pass
    return fallback


def _recipe_pick_variant_for(recipes: list[dict], lib_name: str, recorded_version: str) -> str:
    """Pick the recipe variant to (re-)install a library with.

    ``recorded_version`` is the ``.pc``-file version as captured from
    a previous install (e.g. ``"1.1.0-32-uint32"`` for libdvbcsa). The
    same string is rarely a recipe variant verbatim — recipes use
    selectors like ``"1.1.0-32"`` or ``"auto"`` and the bitslice/CPU
    suffix is added by the install step. We map back via:

    1. Exact match — works for libs whose .pc version IS the variant
       (OpenSSL ``3.5.6`` → variant ``3.5.6``).
    2. Longest-prefix match — works for libs whose .pc version extends
       the variant (``1.1.0-32-uint32`` → variant ``1.1.0-32``).
    3. Fallback to the recommended variant (latest non-prerelease).
    """
    if not lib_name:
        return ""
    recommended = _recipe_recommended_version(recipes, lib_name, recorded_version)
    if not recorded_version:
        return recommended
    for r in recipes:
        if r.get("name") != lib_name:
            continue
        variants = r.get("variants", []) or []
        # 1) Exact match
        for v in variants:
            vv = v.get("version", "")
            if vv and vv == recorded_version:
                return vv
        # 2) Longest-prefix match (skip selector-only variants like
        #    "auto"/"master" which would prefix-match anything).
        candidates = [
            v.get("version", "") for v in variants
            if v.get("version") and v.get("version") not in ("auto", "master")
        ]
        candidates.sort(key=len, reverse=True)
        for vv in candidates:
            if recorded_version.startswith(vv + "-") or recorded_version == vv:
                return vv
        return recommended
    return recommended


def _recipe_recommended_version(recipes: list[dict], lib_name: str, hint_version: str = "") -> str:
    """Pick the recommended version for a library from libraries.yaml.

    Used when re-installing libs into a freshly rebuilt toolchain where
    the sysroot is empty (so scan_libraries has no base to work with).
    Prefers the latest non-prerelease variant; falls back to ``hint_version``
    if the recipe lists it, else returns the first variant."""
    _prerelease = ("alpha", "beta", "preview", "rc", "dev")
    for r in recipes:
        if r.get("name") != lib_name:
            continue
        variants = r.get("variants", []) or []
        stable = [
            v.get("version", "") for v in variants
            if v.get("version")
            and not any(tag in v.get("version", "").lower() for tag in _prerelease)
        ]
        if stable:
            return stable[0]
        if hint_version and any(v.get("version") == hint_version for v in variants):
            return hint_version
        if variants:
            return variants[0].get("version", "")
    return ""


def load_jobs(path: Path) -> list[JobConfig]:
    """Load jobs from YAML."""
    if not path.exists():
        return []
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        return []
    if not data or "jobs" not in data:
        return []
    jobs = []
    for entry in data["jobs"]:
        jobs.append(JobConfig(
            name=entry.get("name", ""),
            enabled=entry.get("enabled", True),
            cron=entry.get("cron", ""),
            actions=_migrate_actions(entry.get("actions", []) or ([entry["action"]] if entry.get("action") else [])),
            targets=entry.get("targets", []) or [],
            repos=entry.get("repos", []) or [],
            toolchains=entry.get("toolchains", []) or [],
            templates=entry.get("templates", []) or [],
        ))
    return jobs


def remove_from_jobs(path: Path, *, repo: str = "", target: str = "", toolchain: str = "") -> None:
    """Remove a named item from all job configs and re-save."""
    jobs = load_jobs(path)
    changed = False
    for job in jobs:
        if repo and repo in job.repos:
            job.repos = [r for r in job.repos if r != repo]
            changed = True
        if target and target in job.targets:
            job.targets = [t for t in job.targets if t != target]
            changed = True
        if toolchain and toolchain in job.toolchains:
            job.toolchains = [tc for tc in job.toolchains if tc != toolchain]
            changed = True
    if changed:
        save_jobs(jobs, path)


def save_jobs(jobs: list[JobConfig], path: Path) -> None:
    """Save jobs to YAML."""
    data = {
        "jobs": [
            {k: v for k, v in {
                "name": s.name,
                "enabled": s.enabled,
                "cron": s.cron,
                "actions": s.actions or None,
                "targets": s.targets or None,
                "repos": s.repos or None,
                "toolchains": s.toolchains or None,
                "templates": s.templates or None,
            }.items() if v is not None}
            for s in jobs
        ]
    }
    path.write_text(
        yaml.dump(data, default_flow_style=False, sort_keys=False),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Schedule state (last_run, last_result per job)
# ---------------------------------------------------------------------------

@dataclass
class JobState:
    """Runtime state for a single job."""
    last_run: str = ""
    last_result: str = ""    # "ok" | "fail" | ""
    running: bool = False    # True while a job instance is currently running
    pid: int = 0             # PID of the running process (0 if not running)
    started_at: str = ""     # ISO timestamp when the current run started
    duration_sec: int = 0    # Duration of the last completed run in seconds
    # Snapshot of each rebuilt toolchain's ``libraries`` dict BEFORE the
    # ``build-toolchains`` action replaced it with the post-rebuild scan
    # result. Consumed by the subsequent ``update-libraries`` action to
    # re-install the previously-present libraries into the fresh sysroot.
    # Cleared after ``update-libraries`` has completed successfully, or
    # overwritten by the next ``build-toolchains`` run.
    # Shape: {toolchain_name: {library_name: version}}
    pre_rebuild_libraries: dict = field(default_factory=dict)


def _pid_alive(pid: int) -> bool:
    """Check if a process with the given PID is still running."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)  # signal 0 = just check existence
        return True
    except (ProcessLookupError, PermissionError, OSError):
        return False


def load_state(path: Path) -> dict[str, JobState]:
    if not path.exists():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        return {}
    if not data:
        return {}
    states = {}
    for name, entry in data.items():
        raw_snap = entry.get("pre_rebuild_libraries") or {}
        # Coerce to {str: {str: str}} — YAML may hand us anything
        snap: dict[str, dict[str, str]] = {}
        if isinstance(raw_snap, dict):
            for tc_name, libs in raw_snap.items():
                if isinstance(libs, dict):
                    snap[str(tc_name)] = {
                        str(k): str(v or "") for k, v in libs.items()
                    }
        s = JobState(
            last_run=entry.get("last_run", ""),
            last_result=entry.get("last_result", ""),
            running=entry.get("running", False),
            pid=entry.get("pid", 0),
            started_at=entry.get("started_at", ""),
            duration_sec=int(entry.get("duration_sec", 0) or 0),
            pre_rebuild_libraries=snap,
        )
        # Crash recovery: if marked running but PID is dead, clear it
        if s.running and not _pid_alive(s.pid):
            s.running = False
            s.pid = 0
            s.started_at = ""
        states[name] = s
    return states


def _atomic_write(path: Path, content: str) -> None:
    """Write content atomically via temp file + rename."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def _state_to_yaml(states: dict[str, JobState]) -> dict:
    """Serialize ``states`` to a YAML-ready dict.

    Fields with default empty values are omitted to keep the YAML
    readable — especially ``pre_rebuild_libraries``, which is only
    present while a rebuild sequence is mid-flight.
    """
    out: dict[str, dict] = {}
    for name, s in states.items():
        entry: dict = {
            "last_run": s.last_run,
            "last_result": s.last_result,
            "running": s.running,
            "pid": s.pid,
            "started_at": s.started_at,
            "duration_sec": s.duration_sec,
        }
        if s.pre_rebuild_libraries:
            entry["pre_rebuild_libraries"] = dict(s.pre_rebuild_libraries)
        out[name] = entry
    return out


def save_state(states: dict[str, JobState], path: Path) -> None:
    """Save state atomically with file lock to prevent concurrent writes."""
    import fcntl
    content = yaml.dump(_state_to_yaml(states), default_flow_style=False, sort_keys=False)
    lock_path = path.with_suffix(path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "w") as lock_f:
        try:
            fcntl.flock(lock_f, fcntl.LOCK_EX)
        except Exception:
            pass  # flock may not be available on all filesystems
        _atomic_write(path, content)


def update_state(path: Path, job_name: str, **updates) -> JobState:
    """Read-modify-write a single job's state with file lock.

    Returns the updated JobState.
    """
    import fcntl
    lock_path = path.with_suffix(path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "w") as lock_f:
        try:
            fcntl.flock(lock_f, fcntl.LOCK_EX)
        except Exception:
            pass
        states = load_state(path)
        state = states.setdefault(job_name, JobState())
        for key, value in updates.items():
            setattr(state, key, value)
        # Write (reusing save_state would double-lock; do inline)
        _atomic_write(
            path,
            yaml.dump(_state_to_yaml(states), default_flow_style=False, sort_keys=False),
        )
        return state


def try_acquire_run(path: Path, job_name: str, pid: int, started_at: str) -> bool:
    """Atomically claim the 'running' slot for a job.

    Returns True if successful (job was not already running), False otherwise.
    Held under the state file lock to prevent concurrent claims.
    """
    import fcntl
    lock_path = path.with_suffix(path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "w") as lock_f:
        try:
            fcntl.flock(lock_f, fcntl.LOCK_EX)
        except Exception:
            pass
        states = load_state(path)  # load_state already clears dead PIDs
        state = states.setdefault(job_name, JobState())
        if state.running:
            return False  # another live instance holds the slot
        state.running = True
        state.pid = pid
        state.started_at = started_at
        data = {
            name: {
                "last_run": s.last_run,
                "last_result": s.last_result,
                "running": s.running,
                "pid": s.pid,
                "started_at": s.started_at,
                "duration_sec": s.duration_sec,
            }
            for name, s in states.items()
        }
        _atomic_write(path, yaml.dump(data, default_flow_style=False, sort_keys=False))
        return True


# ---------------------------------------------------------------------------
# Helper: find targets that use a given repo
# ---------------------------------------------------------------------------

def find_targets_for_repo(repo_name: str, targets_dir: Path) -> list[str]:
    from core.target import Target
    matches = []
    for name, path in Target.list_targets(targets_dir):
        try:
            t = Target.load(path)
            for src in t.sources:
                if src.name == repo_name:
                    matches.append(name)
                    break
        except Exception:
            continue
    return matches


# ---------------------------------------------------------------------------
# Crontab management
# ---------------------------------------------------------------------------

def _crontab_marker(root: Path) -> str:
    """Unique marker identifying this s4 installation in crontab."""
    return f"s4-auto[{root}]"


def install_crontab(jobs: list[JobConfig], root: Path, organize_logs: bool = False) -> str:
    """Install enabled jobs into user crontab.

    Only touches entries belonging to this s4 installation (identified by
    root path marker). Other entries and other s4 installations are preserved.

    Returns status message.
    """
    from core.log_cleanup import resolve_log_dir
    marker = _crontab_marker(root)
    s4_cmd = root / "s4"
    if not s4_cmd.exists():
        s4_cmd = root / "s4.py"
    logs_dir = resolve_log_dir(root / "data" / "logs", "automation", organize_logs)

    # Read existing crontab
    try:
        result = subprocess.run(
            ["crontab", "-l"],
            capture_output=True, text=True, timeout=10,
        )
        existing = result.stdout if result.returncode == 0 else ""
    except Exception:
        existing = ""

    # Remove our old entries (between markers)
    cleaned_lines = []
    skip = False
    for line in existing.splitlines():
        if line.strip().startswith(f"# {marker}"):
            skip = True
            continue
        if skip and line.strip() == "# s4-auto-end":
            skip = False
            continue
        if not skip:
            cleaned_lines.append(line)

    # Build new entries — let run_job handle the per-run logfile itself
    import shlex
    new_entries = []
    enabled_count = 0
    for sched in jobs:
        if not sched.enabled or not sched.cron or not sched.name:
            continue
        enabled_count += 1
        quoted_name = shlex.quote(sched.name)
        new_entries.append(f"# {marker} {sched.name}")
        new_entries.append(
            f"{sched.cron} cd {shlex.quote(str(root))} && ./s4 run-job {quoted_name}"
        )
        new_entries.append("# s4-auto-end")

    # Combine
    final_lines = cleaned_lines
    if new_entries:
        # Ensure blank line before our block
        if final_lines and final_lines[-1].strip():
            final_lines.append("")
        final_lines.extend(new_entries)

    # Remove trailing blank lines
    while final_lines and not final_lines[-1].strip():
        final_lines.pop()
    final_lines.append("")  # crontab needs trailing newline

    # Write crontab
    try:
        proc = subprocess.run(
            ["crontab", "-"],
            input="\n".join(final_lines),
            capture_output=True, text=True, timeout=10,
        )
        if proc.returncode != 0:
            return f"crontab install failed: {proc.stderr.strip()}"
    except Exception as e:
        return f"crontab install failed: {e}"

    return f"{enabled_count} job(s) installed in crontab"


def uninstall_crontab(root: Path) -> str:
    """Remove all crontab entries for this s4 installation."""
    marker = _crontab_marker(root)

    try:
        result = subprocess.run(
            ["crontab", "-l"],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode != 0:
            return "No crontab found"
        existing = result.stdout
    except Exception:
        return "No crontab found"

    cleaned_lines = []
    skip = False
    removed = 0
    for line in existing.splitlines():
        if line.strip().startswith(f"# {marker}"):
            skip = True
            removed += 1
            continue
        if skip and line.strip() == "# s4-auto-end":
            skip = False
            continue
        if not skip:
            cleaned_lines.append(line)

    while cleaned_lines and not cleaned_lines[-1].strip():
        cleaned_lines.pop()
    cleaned_lines.append("")

    try:
        subprocess.run(
            ["crontab", "-"],
            input="\n".join(cleaned_lines),
            capture_output=True, text=True, timeout=10,
        )
    except Exception as e:
        return f"crontab removal failed: {e}"

    return f"{removed} job(s) removed from crontab"


def is_crontab_installed(root: Path) -> bool:
    """Check if this s4 installation has entries in crontab."""
    marker = _crontab_marker(root)
    try:
        result = subprocess.run(
            ["crontab", "-l"],
            capture_output=True, text=True, timeout=10,
        )
        return marker in (result.stdout or "")
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Job execution (called from CLI: ./s4 run-job <name>)
# ---------------------------------------------------------------------------

_ACTION_ORDER = (
    "build-toolchains",
    "update-libraries",
    "update-repositories",
    "build-targets-conditional",
    "build-targets-force",
)


def job_tools(job, paths, settings):
    """Plan host dependencies before starting any automation action."""
    from core.dep_checker import build_tools, library_tools, toolchain_tools
    from core.target import Target
    actions = set(_ACTION_ORDER if job.actions == ["all"] else job.actions)
    tools = {"bash"}
    if "update-repositories" in actions:
        tools.add("git")
    names = set(job.toolchains)
    if actions & {"build-targets-force", "build-targets-conditional", "update-libraries"}:
        for name, file in Target.list_targets(paths.targets_dir):
            if name not in job.targets and "all" not in job.targets:
                continue
            target = Target.load(file)
            if "all" in job.targets and target.exclude_from_automation:
                continue
            if actions & {"build-targets-force", "build-targets-conditional"}:
                tools.update(build_tools(target, settings.default_build_system))
            if not job.toolchains:
                names.update(tc.name for tc in target.toolchains)
    if "build-toolchains" in actions:
        from core.template import load_templates
        for tpl in load_templates(paths.templates_defaults, paths.templates_local):
            if tpl.name in job.templates or ("all" in job.templates and not tpl.exclude_from_automation):
                tools.update(toolchain_tools(tpl.builder))
    if "update-libraries" in actions:
        from core.toolchain import ToolchainRegistry, load_library_recipes, scan_libraries, check_library_updates
        from core.lib_builder import _find_recipe
        registry = ToolchainRegistry(paths.toolchains_defaults, paths.toolchains_local, paths.toolchains_dir)
        registry.load()
        source = paths.defaults_dir / "libraries.yaml"
        recipes = load_library_recipes(source, paths.libraries_local)
        for tc in registry.installed_toolchains():
            if tc.name not in names and not ("all" in names and not tc.exclude_from_automation):
                continue
            scanned = scan_libraries(paths.toolchains_dir / tc.name, tc.sysroot, native=tc.native)
            check_library_updates(scanned, recipes, has_c11=True)
            found = {lib.name: lib for lib in scanned if lib.found}
            for name in set(tc.libraries) | found.keys():
                lib = found.get(name)
                if lib and lib.up_to_date and "build-toolchains" not in actions:
                    continue
                version = (lib and lib.update_version) or _recipe_pick_variant_for(
                    recipes, name, tc.libraries.get(name, ""))
                recipe = _find_recipe(name, version, source, paths.libraries_local)
                if recipe:
                    tools.update(library_tools(name, recipe, tc.native))
    return tools


def run_job(job_name: str, paths, settings, log: Optional[Callable[[str], None]] = None) -> bool:
    """Execute a single job by name. Called from CLI.

    Args:
        job_name: Name of the job in automation.yaml
        paths: core.paths.Paths instance
        settings: core.settings.Settings instance
        log: Optional log callback (prints to stdout if None)

    Returns:
        True if job succeeded, False otherwise.
    """
    jobs = load_jobs(paths.automation_yaml)
    sched = None
    for s in jobs:
        if s.name == job_name:
            sched = s
            break

    # Always open a per-run logfile; tee output to optional callback
    from core.log_cleanup import resolve_log_dir
    log_dir = resolve_log_dir(paths.logs_dir, "automation", settings.organize_logs)
    timestamp = datetime.now().strftime("%Y-%m-%d.%H-%M-%S")
    safe_name = re.sub(r'[^A-Za-z0-9_-]+', '_', job_name) if job_name else "unknown"
    log_path = log_dir / f"{timestamp}.{safe_name}.automation.log"
    log_file = open(log_path, "w", encoding="utf-8")

    user_log = log

    def log(msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        plain = re.sub(r'\[/?[a-z_ #0-9]+\]', '', msg)
        log_file.write(f"[{ts}] {plain}\n")
        log_file.flush()
        # Also prefix the UI message so the RichLog shows timestamps
        stamped = f"[dim]\\[{ts}][/dim] {msg}"
        if user_log is not None:
            user_log(stamped)
        else:
            print(f"[{ts}] {plain}")

    if not sched:
        log(f"Job not found: {job_name}")
        available = [s.name for s in jobs if s.name]
        if available:
            log(f"Available jobs: {', '.join(available)}")
        log_file.close()
        return False

    # Try to atomically acquire the running slot — prevents concurrent runs
    now_iso = datetime.now().isoformat(timespec="seconds")
    if not try_acquire_run(paths.automation_state_yaml, sched.name, os.getpid(), now_iso):
        # Another instance is already running — find out who
        other_states = load_state(paths.automation_state_yaml)
        other = other_states.get(sched.name)
        other_pid = other.pid if other else 0
        log(f"Job '{sched.name}' is already running (pid {other_pid}) — aborting")
        log_file.close()
        try:
            log_path.unlink()  # remove empty log file
        except Exception:
            pass
        return False

    actions_str = ", ".join(sched.actions) if sched.actions else "none"
    log(f"Starting job: {sched.name} (actions: {actions_str})")

    # Per-job flags
    repos_updated = False
    repos_checked = False

    # Action implementations
    build_lock = threading.Lock()

    def _action_build(s: JobConfig) -> bool:
        if not s.targets:
            log("No targets specified")
            return False
        from core.builder import BuildEngine
        from core.target import Target
        all_ok = True
        available = dict(Target.list_targets(paths.targets_dir))
        if "all" in s.targets:
            target_list = [n for n, p in available.items() if not Target.load(p).exclude_from_automation]
        else:
            target_list = s.targets
        for target_name in target_list:
            if target_name not in available:
                log(f"Target not found: {target_name}")
                all_ok = False
                continue
            target = Target.load(available[target_name])
            log(f"Building target: {target_name}")
            engine = BuildEngine(
                target=target,
                repos_dir=paths.repos_dir,
                backup_dir=paths.backup_dir,
                repos_config=paths.repos_config,
                patches_dir=paths.patches_dir,
                logs_dir=paths.logs_dir,
                binaries_dir=paths.binaries_dir,
                bin_dir=paths.bin_dir,
                toolchains_dir=paths.toolchains_dir,
                toolchains_local=paths.toolchains_local,
                toolchains_defaults=paths.toolchains_defaults,
                max_cpus=settings.max_cpus,
                compiler_opt=settings.compiler_opt,
                sign_cert=settings.sign_cert,
                sign_key=settings.sign_key,
                delete_debug=settings.delete_debug,
                save_smargo=settings.save_smargo,
                patch_webif=settings.patch_webif,
                qemu_test=settings.qemu_test,
                qemu_timeout=settings.qemu_timeout,
                qemu_expect=settings.qemu_expect,
                log_max_age_days=settings.log_max_age_days,
                log_max_count=settings.log_max_count,
                log_max_size_mb=settings.log_max_size_mb,
                organize_logs=settings.organize_logs,
                auto_fix_stale_host_keys=settings.auto_fix_stale_host_keys,
                default_confdir=settings.default_confdir,
                default_build_system=settings.default_build_system,
                log=log,
                # All sub-action output flows into the single job log;
                # no separate per-target build log file from automation.
                write_log_file=False,
            )
            if not engine.build():
                all_ok = False
        return all_ok

    def _action_update_repos(s: JobConfig) -> bool:
        nonlocal repos_updated, repos_checked
        from core.repo import RepoManager, RepoState
        from core.repos_config import load_repos
        from core.target import Target

        all_repos_config = load_repos(paths.repos_config)
        repo_names: set[str] = set()
        if s.repos:
            if "all" in s.repos:
                repo_names = {r.name for r in all_repos_config if not r.exclude_from_automation}
            else:
                repo_names = set(s.repos)
        elif s.targets:
            available = dict(Target.list_targets(paths.targets_dir))
            targets_to_check = s.targets
            if "all" in targets_to_check:
                targets_to_check = list(available.keys())
            for tn in targets_to_check:
                if tn in available:
                    t = Target.load(available[tn])
                    for src in t.sources:
                        repo_names.add(src.name)
        if not repo_names:
            log("No matching repositories")
            repos_checked = True
            repos_updated = False
            return False

        any_changes = False

        for repo_name in sorted(repo_names):
            log(f"Checking repo '{repo_name}'...")
            rc = next((r for r in all_repos_config if r.name == repo_name), None)
            if not rc:
                log(f"Repo config not found: {repo_name}")
                continue
            repo_dir = paths.repos_dir / f"oscam-{repo_name}"
            if not repo_dir.is_dir():
                repo_dir = paths.repos_dir / repo_name
            if not repo_dir.is_dir():
                log(f"Repo directory not found: {repo_name}")
                continue

            old_state = RepoState.detect(repo_dir)
            old_commit = old_state.commit or old_state.revision or ""

            if old_state.vcs == "git":
                changed = _git_has_new_commits(repo_dir, rc.branch)
            elif old_state.vcs == "svn":
                changed = _svn_has_new_commits(repo_dir)
            else:
                changed = True

            if not changed:
                log(f"No new commits for '{repo_name}'")
                continue

            mgr = RepoManager(rc, repo_dir, paths.backup_dir)
            mgr.update(log=log)
            new_state = RepoState.detect(repo_dir)
            new_commit = new_state.commit or new_state.revision or ""
            log(f"Updated '{repo_name}': {old_commit} → {new_commit}")
            any_changes = True

        repos_checked = True
        repos_updated = any_changes
        if not any_changes:
            log("No changes found in any repo")
        return True

    def _git_has_new_commits(repo_dir: Path, branch: str) -> bool:
        try:
            old_head = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repo_dir, text=True, timeout=10,
            ).strip()
            subprocess.run(
                ["git", "fetch", "origin"], cwd=repo_dir,
                capture_output=True, text=True, timeout=120,
            )
            remote_ref = f"origin/{branch}" if branch else "origin/HEAD"
            try:
                remote_head = subprocess.check_output(
                    ["git", "rev-parse", remote_ref], cwd=repo_dir, text=True, timeout=10,
                ).strip()
            except subprocess.CalledProcessError:
                remote_head = subprocess.check_output(
                    ["git", "rev-parse", "FETCH_HEAD"], cwd=repo_dir, text=True, timeout=10,
                ).strip()
            return old_head != remote_head
        except Exception:
            return False

    def _svn_has_new_commits(repo_dir: Path) -> bool:
        try:
            local_rev = subprocess.check_output(
                ["svn", "info", "--show-item", "revision"], cwd=repo_dir, text=True, timeout=10,
            ).strip()
            url = subprocess.check_output(
                ["svn", "info", "--show-item", "url"], cwd=repo_dir, text=True, timeout=10,
            ).strip()
            remote_rev = subprocess.check_output(
                ["svn", "info", "--show-item", "revision", url], text=True, timeout=30,
            ).strip()
            return local_rev != remote_rev
        except Exception:
            return False

    def _action_build_conditional(s: JobConfig) -> bool:
        if not repos_checked:
            log("Skipping build — needs update-repositories action before this action")
            return False
        if not repos_updated:
            log("Skipping build — no repo changes detected")
            return True
        return _action_build(s)

    def _refresh_libraries_yaml():
        import tempfile
        from s4_update import ROOT, locked, plan
        try:
            with locked(ROOT) as store:
                offer = plan(ROOT, store)
            if offer and "defaults/libraries.yaml" in offer["changes"]:
                cache = tempfile.TemporaryDirectory()
                recipe = Path(cache.name) / "libraries.yaml"
                recipe.write_bytes(offer["changes"]["defaults/libraries.yaml"])
                return cache, recipe
        except Exception as exc:
            log(f"Using local library definitions ({exc})")
        return None, paths.defaults_dir / "libraries.yaml"

    def _action_update_libs(s: JobConfig) -> bool:
        from core.toolchain import ToolchainRegistry, scan_libraries, check_library_updates
        from core.toolchain import load_library_recipes
        from core.lib_builder import build_library
        from core.target import Target

        log("Refreshing libraries.yaml from origin...")
        cache_handle, recipe_path = _refresh_libraries_yaml()

        registry = ToolchainRegistry(
            defaults_path=paths.toolchains_defaults,
            local_path=paths.toolchains_local,
            install_dir=paths.toolchains_dir,
        )
        registry.load()
        recipes = load_library_recipes(
            recipe_path,
            paths.libraries_local,
        )

        tc_names: set[str] = set()
        if s.toolchains:
            if "all" in s.toolchains:
                tc_names = {t.name for t in registry.installed_toolchains() if not t.exclude_from_automation}
            else:
                tc_names = set(s.toolchains)
        elif s.targets:
            available = dict(Target.list_targets(paths.targets_dir))
            targets_to_check = list(available.keys()) if "all" in s.targets else s.targets
            for tn in targets_to_check:
                if tn in available:
                    t = Target.load(available[tn])
                    for tcc in t.toolchains:
                        tc_names.add(tcc.name)
        if not tc_names:
            log("No toolchains or targets specified")
            return False

        # Pre-rebuild library snapshot saved by ``build-toolchains``. When
        # present it's the authoritative source of "what this toolchain
        # should have" — ``tc.libraries`` itself now reflects the
        # post-rebuild scan (often empty for crosstool-ng, populated for
        # OE-SDK with vendor libs). Without a snapshot (manual
        # update-libraries run), fall back to the current dict.
        prior_state = load_state(paths.automation_state_yaml).get(sched.name)
        pre_snapshot: dict[str, dict[str, str]] = (
            prior_state.pre_rebuild_libraries if prior_state else {}
        )

        all_ok = True
        installed_count = 0
        updated_count = 0

        for tc_name in sorted(tc_names):
            tc = next((t for t in registry.installed_toolchains() if t.name == tc_name), None)
            if not tc:
                log(f"Toolchain not installed: {tc_name}")
                continue
            tc_dir = paths.toolchains_dir / tc.name

            # Per-toolchain snapshot — what was in the sysroot before the
            # rebuild that just happened (or empty dict for a standalone
            # update-libraries run where nothing was rebuilt first).
            snapshot = pre_snapshot.get(tc.name, {})

            log(f"Scanning libraries for toolchain '{tc.name}'...")
            scanned = scan_libraries(tc_dir, tc.sysroot, native=tc.native)
            check_library_updates(scanned, recipes, has_c11=True)
            scanned_by_name = {lib.name: lib for lib in scanned}

            # Source of truth for the target list:
            #   * snapshot (from the just-completed build-toolchains) if
            #     available — restores the pre-rebuild lib set
            #   * otherwise current tc.libraries (scanned sysroot state)
            # plus anything the scan additionally turned up (belt &
            # braces in case of manual sysroot installs).
            want_libs = snapshot if snapshot else dict(tc.libraries)
            target_names: list[str] = list(want_libs.keys())
            for lib in scanned:
                if lib.found and lib.name not in target_names:
                    target_names.append(lib.name)

            if snapshot:
                log(
                    f"  Using pre-rebuild snapshot ({len(snapshot)} libs) "
                    f"as source of truth"
                )

            tc_updated = False
            for lib_name in target_names:
                scanned_lib = scanned_by_name.get(lib_name)
                # Prefer the snapshot's recorded version (user's explicit
                # choice before the rebuild); fall back to what's
                # currently in the sysroot dict.
                recorded_version = (
                    snapshot.get(lib_name) or tc.libraries.get(lib_name, "")
                )
                in_sysroot = bool(scanned_lib and scanned_lib.found)

                # Pick the recommended (same-branch-latest) version from
                # the recipe; fall back to the recorded version if the
                # recipe no longer knows about it.
                version_to_build = ""
                if in_sysroot and scanned_lib.up_to_date:
                    # Already at recommended version — nothing to do
                    continue
                if in_sysroot and scanned_lib.update_version:
                    version_to_build = scanned_lib.update_version
                    action = "update"
                else:
                    # Missing from sysroot (or scan has no upgrade info)
                    # → re-install. Map the recorded .pc version back to
                    # a recipe variant so a previous explicit choice
                    # (e.g. libdvbcsa "1.1.0-32") survives a rebuild.
                    version_to_build = _recipe_pick_variant_for(
                        recipes, lib_name, recorded_version,
                    )
                    action = "install"
                if not version_to_build:
                    log(f"  Skip {lib_name}: no version available")
                    continue

                if action == "update":
                    log(f"  Updating {lib_name}: {scanned_lib.version} → {version_to_build}")
                else:
                    log(f"  Installing {lib_name} {version_to_build} (missing from sysroot)")

                ok = build_library(
                    lib_name=lib_name,
                    version=version_to_build,
                    toolchain_dir=tc_dir,
                    toolchain_prefix=tc.prefix,
                    toolchain_sysroot=tc.sysroot,
                    toolchain_cflags=tc.cflags,
                    toolchain_ldflags=tc.ldflags,
                    libraries_yaml=recipe_path,
                    libraries_local=paths.libraries_local,
                    downloads_dir=paths.downloads_dir,
                    # logs_dir=None → no separate per-lib log file; the
                    # full output ends up only in the job log.
                    logs_dir=None,
                    max_cpus=settings.max_cpus,
                    native=tc.native,
                    log=log,
                    organize_logs=settings.organize_logs,
                )
                if ok:
                    # Re-scan the sysroot so we record the *actual*
                    # version reported by the .pc file. For bitslice
                    # families like libdvbcsa the installed variant
                    # "1.2.0" resolves to e.g. "1.2.0-128-neon" only
                    # after the build runs auto_bitslice.
                    actual_version = _resolve_installed_version(
                        tc_dir, tc.sysroot, lib_name, tc.native,
                        fallback=version_to_build,
                    )
                    registry.record_library(tc.name, lib_name, actual_version)
                    tc.libraries[lib_name] = actual_version
                    if action == "update":
                        updated_count += 1
                    else:
                        installed_count += 1
                    tc_updated = True
                else:
                    all_ok = False

            if tc_updated:
                from core.toolchain_backup import backup_toolchain
                log(f"Backing up '{tc.name}' after library updates...")
                # write_log_file=False → no separate backup.log; full
                # tar output ends up only in the job log.
                if not backup_toolchain(
                    tc, paths, registry, settings, log=log, write_log_file=False,
                ):
                    all_ok = False

        # Clear the snapshot once consumed — it's served its purpose as
        # the "restore what was there before the rebuild" record.
        # Preserved on failure so a subsequent retry can pick up where
        # we left off.
        if all_ok and pre_snapshot:
            update_state(
                paths.automation_state_yaml, sched.name,
                pre_rebuild_libraries={},
            )

        log(f"Library updates complete: {installed_count} installed, {updated_count} updated")
        return all_ok

    # Action dispatch
    def _action_build_toolchains(s: JobConfig) -> bool:
        from core.template import load_templates
        from core.toolchain_builder import build_toolchain
        from core.toolchain import ToolchainRegistry

        all_templates = load_templates(paths.templates_defaults, paths.templates_local)
        # Deduplicate: local overrides default
        tpl_by_name = {tpl.name: tpl for tpl in all_templates}

        tpl_names: list[str] = []
        if s.templates:
            if "all" in s.templates:
                tpl_names = [name for name, tpl in tpl_by_name.items() if not tpl.exclude_from_automation]
            else:
                tpl_names = s.templates
        if not tpl_names:
            log("No templates specified")
            return False

        # Snapshot each toolchain's ``libraries`` dict BEFORE the rebuild
        # destroys it. The subsequent ``update-libraries`` action consumes
        # the snapshot to restore the lib set into the fresh sysroot.
        # Persisted to automation.state.yaml so a crash between rebuild
        # and update-libraries is recoverable.
        snapshot_reg = ToolchainRegistry(
            paths.toolchains_defaults, paths.toolchains_local, paths.toolchains_dir,
        )
        snapshot_reg.load()
        tc_by_name = {tc.name: tc for tc in snapshot_reg.installed_toolchains()}
        pre_snapshot: dict[str, dict[str, str]] = {}
        for tpl_name in tpl_names:
            tc = tc_by_name.get(tpl_name)
            if tc and tc.libraries:
                pre_snapshot[tpl_name] = dict(tc.libraries)
        if pre_snapshot:
            log(
                f"Snapshot of pre-rebuild libraries: "
                + ", ".join(f"{k} ({len(v)} libs)" for k, v in pre_snapshot.items())
            )
            update_state(
                paths.automation_state_yaml, sched.name,
                pre_rebuild_libraries=pre_snapshot,
            )

        all_ok = True
        for tpl_name in tpl_names:
            tpl = tpl_by_name.get(tpl_name)
            if not tpl:
                log(f"Template not found: {tpl_name}")
                all_ok = False
                continue
            log(f"Building toolchain from template '{tpl_name}'...")
            ok = build_toolchain(tpl=tpl, paths=paths, settings=settings, log=log)
            if not ok:
                all_ok = False
        return all_ok

    _action_map = {
        "update-repositories": _action_update_repos,
        "update-libraries": _action_update_libs,
        "build-targets-conditional": _action_build_conditional,
        "build-targets-force": _action_build,
        "build-toolchains": _action_build_toolchains,
    }

    # Expand 'all' → every known action in their defined order. The
    # MultiSelect widget returns ["all"] when every item is selected
    # (that's how the UI collapses the full set into one token), so the
    # job dispatcher has to accept it too. Order matters: libs before
    # repos before conditional before force, to match the pipeline.
    actions_to_run = (
        list(_ACTION_ORDER) if sched.actions == ["all"] else list(sched.actions)
    )

    # Install a SIGTERM handler so an F9 Cancel (killpg with SIGTERM)
    # turns into a regular exception instead of Python's default abrupt
    # exit — we need the `finally` below to run so the state file gets
    # the proper 'canceled' result and running flag flipped off.
    import signal as _signal

    class _JobCanceled(BaseException):
        pass

    def _on_term(signum, frame):
        raise _JobCanceled()

    try:
        _signal.signal(_signal.SIGTERM, _on_term)
    except Exception:
        pass

    success = True
    canceled = False
    try:
        from core.dep_checker import ready
        if not ready(job_tools(sched, paths, settings), log):
            success = False
            actions_to_run = []
        for action in actions_to_run:
            handler = _action_map.get(action)
            if handler:
                log(f"── Action: {action} ──")
                if not handler(sched):
                    success = False
                    break
            else:
                log(f"Unknown action: {action}")
                success = False
                break
    except _JobCanceled:
        log("Job canceled by user (SIGTERM)")
        canceled = True
        success = False
    except KeyboardInterrupt:
        log("Job canceled by user (Ctrl-C)")
        canceled = True
        success = False
    except Exception as e:
        log(f"Job crashed: {e}")
        success = False
    finally:
        # Always clear running state, even on crash/cancel. Compute
        # duration from started_at so the UI can show "duration …"
        # next to last run.
        finish = datetime.now()
        duration_sec = 0
        try:
            start = datetime.fromisoformat(now_iso)
            duration_sec = max(0, int((finish - start).total_seconds()))
        except Exception:
            pass
        if canceled:
            result = "canceled"
        elif success:
            result = "ok"
        else:
            result = "fail"
        update_state(
            paths.automation_state_yaml, sched.name,
            last_run=finish.isoformat(timespec="seconds"),
            last_result=result,
            running=False, pid=0, started_at="",
            duration_sec=duration_sec,
        )

    result_str = "CANCELED" if canceled else ("OK" if success else "FAIL")
    log(f"Job {sched.name} finished: {result_str}")

    log_file.close()
    # Apply retention rules to automation logs
    try:
        from core.log_cleanup import cleanup_logs
        cleanup_logs(
            paths.logs_dir,
            max_age_days=settings.log_max_age_days,
            max_count=settings.log_max_count,
            max_size_mb=settings.log_max_size_mb,
        )
    except Exception:
        pass

    return success
