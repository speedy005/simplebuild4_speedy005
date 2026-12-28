"""S4 Git backend adapted from S3 2026.12.7 for OSCam Patch Manager New 3.2.5 classic and scoped Git exports.

The comparison, independent validation and patch header follow git_patch.py,
workflow_comparison.py and patch_format.py. No PyQt or separate manager required.
"""
from contextlib import contextmanager
from datetime import datetime
import fcntl
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
from contextvars import ContextVar
import tempfile

def messages(language):
    rows = Path(__file__).with_suffix(".lang").read_text(encoding="utf-8").splitlines()
    languages = rows[0].split("|")
    column = languages.index(language) if language in languages[1:] else languages.index("en")
    return {row[0]: row[column] for row in (line.split("|") for line in rows[1:])}


class Labels:
    def __getitem__(self,key):
        return labels.get()[key]

labels = ContextVar("labels",default=messages("en"))
logger = ContextVar("logger",default=print)
T = Labels()

def emit(*values):
    logger.get()(" ".join(map(str,values)))


def describe(error):
    if isinstance(error, subprocess.TimeoutExpired):return T["timeout"]
    if isinstance(error, OSError) and error.errno is not None:
        return f"{T['io']} ({error.errno}) · {error.filename or ''}"
    if isinstance(error, UnicodeError):
        return T["format"]
    return str(error)


UPSTREAM = "https://github.com/speedy005/oscam-git"
TARGET = "https://github.com/speedy005/oscam-emu-new"
BRANCH = "master"
SCOPE = (".", ":!.github", ":!.gitlab", ":!emu")
_EXCLUDED = {b".github", b".gitlab", b"emu"}
_OID = re.compile(r"[0-9a-f]{40}")


def _environment():
    # Ignore ambient Git overrides, credentials and presentation settings.
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1",
               LC_ALL="C", LANG="C", LANGUAGE="C")
    return env


def _run(git, repo, *args, data=None, timeout=180, local_fetch=False):
    result = subprocess.run(
        [git, "-c", "credential.helper=", "-c", "core.hooksPath=" + os.devnull,
         "-c", "http.followRedirects=false", "-c", "fetch.fsckObjects=true", "-c", "protocol.ext.allow=never", "-c",
         "protocol.file.allow=" + ("always" if local_fetch else "never"),
         *args], cwd=repo, env=_environment(), input=data,
        stdin=subprocess.DEVNULL if data is None else None, capture_output=True,
        timeout=timeout, check=False,
    )
    if result.returncode:
        # Do not expose environment data or remote response contents.
        raise RuntimeError(f"{T['git']} · git {args[0]} ({result.returncode})")
    return result.stdout


def _oid(raw):
    value = raw.decode("ascii").strip()
    if not _OID.fullmatch(value):
        raise ValueError(T["oid"])
    return value


def _scope_tree(git, repo, ref, classic):
    raw = _run(git, repo, "ls-tree", "-r", "-z", ref)
    rows = {}
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        if classic or path.split(b"/", 1)[0] not in _EXCLUDED:
            rows[path] = meta
    return rows


def compare(git, repo, base, target, scratch, classic=False):
    """Compare two already-inspected commits. No remote or working-tree writes."""
    if not all(_OID.fullmatch(x) for x in (base, target)):
        raise ValueError(T["oid"])
    if any(_oid(_run(git, repo, "rev-parse", "--verify", x+"^{commit}")) != x
           for x in (base, target)):
        raise ValueError(T["oid"])
    body = _run(git, repo, "diff", "--binary", "--full-index", "--no-color",
                "--no-ext-diff", "--no-textconv", "--no-renames" if classic else "--find-renames=50%",
                "--src-prefix=a/", "--dst-prefix=b/", "--unified=3",
                "--diff-algorithm=myers", "--submodule=short",
                "--ignore-submodules=none", base, target, "--", *(() if classic else SCOPE))
    expected = _scope_tree(git, repo, target, classic)
    if not body:
        if _scope_tree(git, repo, base, classic) != expected:
            raise RuntimeError(T["tree"])
        return None
    if len(body)>LIMIT:raise ValueError(T["size"])
    if not body.startswith(b"diff --git "):
        raise RuntimeError(T["format"])
    verify = scratch / "verify"
    verify.mkdir()
    _run(git, verify, "init", "--quiet", "--template=")
    _run(git, verify, "fetch", "--quiet", "--no-tags",
         "--no-recurse-submodules", "--depth=1", str(repo.resolve()), base, local_fetch=True)
    _run(git, verify, "read-tree", base)
    _run(git, verify, "apply", "--cached", "--check", "--binary",
         "--whitespace=nowarn", "-", data=body)
    _run(git, verify, "apply", "--cached", "--binary",
         "--whitespace=nowarn", "-", data=body)
    tree = _oid(_run(git, verify, "write-tree"))
    if _scope_tree(git, verify, tree, classic) != expected:
        raise RuntimeError(T["tree"])
    # Excluded entries must remain those of the source tree.
    def all_entries(where, ref):
        return {row.split(b"\t", 1)[1]: row.split(b"\t", 1)[0]
                for row in _run(git, where, "ls-tree", "-r", "-z", ref).split(b"\0")
                if row}
    base_excluded = {p: m for p,m in all_entries(repo,base).items()
                     if p.split(b"/",1)[0] in _EXCLUDED}
    actual_excluded = {p: m for p,m in all_entries(verify,tree).items()
                       if p.split(b"/",1)[0] in _EXCLUDED}
    if not classic and base_excluded != actual_excluded:
        raise RuntimeError(T["excluded"])
    _run(git, verify, "apply", "--cached", "--reverse", "--check", "--binary",
         "--whitespace=nowarn", "-", data=body)
    return body, tree


def application_header(git, repo, base, target, author, classic, *, now=None):
    """Use the existing wire-format serializer with exact, isolated Git reads."""
    if not all(_OID.fullmatch(x) for x in (base, target)):
        raise ValueError(T["oid"])
    if not author or not author.isprintable() or len(author) > 255:
        raise ValueError(T["name"])

    def definition(commit, filename, name, pattern):
        raw = _run(git, repo, "show", f"{commit}:{filename}")
        matches = re.findall(rb"(?m)^[ \t]*#[ \t]*define[ \t]+"+name+
                             rb"\b([^\r\n]*)", raw)
        if len(matches) != 1 or not re.fullmatch(pattern, matches[0].strip()):
            raise ValueError(T["metadata"] + " · " + str(name.decode("ascii")))
        return matches[0].strip().decode("ascii")

    version = definition(base, "globals.h", b"CS_VERSION",
                         rb'"[0-9]+\.[0-9]+\.[0-9]+-[0-9]+"')[1:-1]
    revision = "802" if classic else definition(target, "module-emulator-osemu.h", b"EMU_VERSION", rb"[0-9]+")
    commit_date = datetime.fromisoformat(
        _run(git, repo, "show", "-s", "--format=%cI", base).decode("ascii").strip())
    now = now or datetime.now()
    header = machine_header(f"{version}-{revision}", base[:8],
                       (now if classic else commit_date).strftime("%Y-%m-%d"), author, now.strftime("%d/%m/%Y"))
    return header + f"patch base commit: {base}\n"


def format_export(header, base, target, tree, body, project, branch, classic):
    """Preserve the application's real header, and add verified metadata only."""
    if not all(_OID.fullmatch(x) for x in (base,target,tree)):
        raise ValueError(T["oid"])
    if not isinstance(header, str) or "\0" in header or "\r" in header:
        raise ValueError(T["format"])
    lines = header.strip().splitlines()
    if (len(lines) != 4 or
        not re.fullmatch(r"patch version: \d+\.\d+\.\d+-\d+-\d+ \("+base[:8]+r"\)", lines[0]) or
        not re.fullmatch(r"patch date: \d{4}-\d{2}-\d{2}", lines[1]) or
        not re.fullmatch(r"patch modified by .+ \(\d{2}/\d{2}/\d{4}\)", lines[2]) or
        lines[3] != "patch base commit: " + base):
        raise ValueError(T["format"])
    lines.extend((f"patch target commit: {target}",
                  f"patch streamboard url: {UPSTREAM}",
                  f"patch emu repository url: {project}",
                  f"patch emu branch: {branch}"))
    lines.extend((f"patch validated tree: {tree}",f"patch payload sha256: {digest(body)}"))
    signed_part=("\n".join(lines)+"\n").encode()
    return signed_part+b"patch checksum: "+digest(signed_part+body).encode()+b"\n\n"+body


def machine_header(version, commit, date, modifier, modified):
    """The first line is a protocol field used by both upload validators."""
    if any(c in str(field) for field in (version, commit, date, modifier, modified)
           for c in "\n\r\0"):
        raise ValueError(T["format"])
    return (f"patch version: {version} ({commit})\n"
            f"patch date: {date}\n"
            f"patch modified by {modifier} ({modified})\n")


LIMIT = 64 * 1024 * 1024
AUTO = re.compile(r"oscam-emu\.patch\.auto\.([0-9a-f]{64})\.bak")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unchanged(path, info):
    current = path.lstat()
    return (os.path.samestat(current, info) and current.st_nlink == 1
            and current.st_size == info.st_size and current.st_mtime_ns == info.st_mtime_ns
            and current.st_ctime_ns == info.st_ctime_ns)


def read(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT
            or info.st_uid != os.getuid()):
        raise OSError(T["unsafe"] + " · " + str(path))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        if not os.path.samestat(info, os.fstat(f.fileno())):
            raise OSError(T["changed"] + " · " + str(path))
        data = f.read(LIMIT + 1)
    if len(data) != info.st_size or not unchanged(path, info):
        raise OSError(T["changed"] + " · " + str(path))
    return data


@contextmanager
def stage(folder, data):
    with tempfile.NamedTemporaryFile(dir=folder, prefix=".s4-", delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            check = read(tmp)
            if check != data or digest(check) != digest(data):
                raise OSError(T["check"] + " · " + str(tmp))
            yield tmp
        finally:
            if tmp.exists():
                tmp.unlink()


def publish(target, payload, expected):
    folder = target.parent
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not os.path.samestat(os.fstat(fd), folder.lstat()) or read(target) != expected:
            raise OSError(T["changed"] + " · " + str(target))
        if expected == payload:
            emit("100 %", T["same"])
            return
        if not payload or len(payload) > LIMIT:
            raise ValueError(T["size"])
        with stage(folder, payload) as candidate:
            if expected:
                checksum = digest(expected)
                backup = folder / f"{target.name}.auto.{checksum}.bak"
                emit("85 %", T["backup"], backup)
                if read(backup) is None:
                    with stage(folder, expected) as saved:
                        os.link(saved, backup)
                saved = read(backup)
                if saved != expected or digest(saved) != checksum:
                    raise OSError(T["check"] + " · " + str(backup) + " · SHA-256")
                emit("90 %", T["verified"], "· SHA-256", checksum)
            if read(target) != expected or read(candidate) != payload:
                raise OSError(T["changed"] + " · " + str(target))
            if expected is None:
                os.link(candidate, target)
            else:
                os.replace(candidate, target)
        if read(target) != payload:
            raise OSError(T["check"] + " · " + str(target))
        emit("95 %", T["saved"], target, "· SHA-256", digest(payload))
        if expected:
            for old in folder.iterdir():
                match = AUTO.fullmatch(old.name)
                if not match or old == backup:
                    continue
                try:
                    info = old.lstat()
                    data = read(old)
                    if not data or digest(data) != match[1]:
                        emit(T["kept"], old)
                        continue
                    if read(backup) != expected or read(target) != payload:
                        raise RuntimeError(T["cleanup"])
                    if not unchanged(old, info):
                        raise OSError(T["changed"])
                    old.unlink()
                    emit(T["removed"], old)
                except OSError as exc:
                    emit(T["kept"], old, describe(exc))
        emit("100 %", T["done"])
    finally:
        os.close(fd)


def generate(paths, manager, mode, options, lang="en", log=print):
    from core.speedy import check_repo
    lang_token = labels.set(messages(lang))
    log_token = logger.set(log)
    try:
        local = check_repo(manager,paths)
        folder = paths.patches_dir
        if folder != paths.root/"data"/"patches" or folder.resolve()!=folder or not folder.is_dir():
            raise ValueError(T["folder"])
        return export(mode,local,folder,options["author"],options["project"],options["branch"],options["commit"])
    finally:
        logger.reset(log_token)
        labels.reset(lang_token)


def export(mode,local,folder,author,source,branch,pin):
    if mode not in ("CLASSIC","COMPARE"):
        raise ValueError(T["format"])
    classic = mode == "CLASSIC"
    author = author.strip()
    if not author or not author.isprintable() or len(author) > 255:
        raise ValueError(T["name"])
    if not classic:
        source, branch, pin = "speedy005/oscam-emu-new", BRANCH, ""
    pin = pin.strip().lower()
    if pin and not _OID.fullmatch(pin):
        raise ValueError(T["pin"])
    if (not re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", source)
            or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9._/-]*", branch)):
        raise ValueError(T["ref"])
    project = "https://github.com/" + source if classic else TARGET
    target = folder / "oscam-emu.patch"
    git = "git"
    head = _oid(_run(git, local, "rev-parse", "--verify", "HEAD^{commit}"))
    emit("5 %", T["source"], local, head)
    emit(T["dest"], target)
    emit(T["author"], author)
    origin = _run(git, local, "config", "--get", "remote.origin.url").decode().strip()
    if origin.rstrip("/") not in (UPSTREAM, UPSTREAM + ".git"):
        raise ValueError(T["origin"])
    old = read(target)
    if old is not None:
        if not old:
            raise ValueError(T["badold"])
        try:
            _run(git, local, "apply", "--stat", "--binary", "-", data=old)
        except RuntimeError as exc:
            raise ValueError(T["badold"]) from exc
    with tempfile.TemporaryDirectory(prefix="s4-patch-") as tmp:
        scratch = Path(tmp)
        repo = scratch / "comparison"
        repo.mkdir()
        _run(git, repo, "init", "--quiet", "--template=")
        _run(git, repo, "check-ref-format", "refs/heads/" + branch)

        def fetch(url, ref):
            _run(git, repo, "fetch", "--quiet", "--no-tags", "--no-recurse-submodules",
                 "--depth=1", url, ref)
            return _oid(_run(git, repo, "rev-parse", "FETCH_HEAD^{commit}"))

        emit("15 %", T["base"], UPSTREAM, head if classic else "master")
        base = fetch(UPSTREAM, head if classic else "refs/heads/master")
        if base != head:
            raise ValueError(T["stale"])
        emit("35 %  EMU", project, branch, pin)
        if pin:
            _run(git, repo, "fetch", "--no-tags", "--no-recurse-submodules",
                 project, "refs/heads/" + branch)
            tip = _oid(_run(git, repo, "rev-parse", "FETCH_HEAD^{commit}"))
        else:
            tip = fetch(project, "refs/heads/" + branch)
        end = tip
        if pin and pin != tip:
            emit(T["ancestry"])
            try:
                _run(git, repo, "merge-base", "--is-ancestor", pin, tip)
            except RuntimeError as exc:
                raise ValueError(T["notfound"]) from exc
            end = _oid(_run(git, repo, "rev-parse", pin + "^{commit}"))
        if pin and end != pin:
            raise ValueError(T["oid"])
        emit("45 %", T["selected" if pin else "latest"], end)
        emit("55 %", T["verify"], base, end)
        result = compare(git, repo, base, end, scratch, classic)
        if not result:
            emit("100 %", T["empty"])
            return
        body, tree = result
        header = application_header(git, repo, base, end, author, classic)
        data = format_export(header, base, end, tree, body, project, branch, classic)
        path = scratch / target.name
        path.write_bytes(data)
        emit("75 %", T["patch"], path)
        if read(path) != data:
            raise OSError(T["changed"] + " · " + str(path))
        try:
            _run(git, local, "apply", "--check", "-p1", "--binary", "--whitespace=nowarn", "-", data=data)
        except RuntimeError as exc:
            raise ValueError(T["conflict"]) from exc

        for url, ref, oid in [(project, branch, tip)] + ([] if classic else [(UPSTREAM, BRANCH, base)]):
            remote = _run(git, repo, "ls-remote", "--refs", "--exit-code", url, "refs/heads/" + ref)
            if remote.decode().split() != [oid, "refs/heads/" + ref]:
                raise ValueError(T["retry"])
        if _oid(_run(git, local, "rev-parse", "HEAD")) != head:
            raise ValueError(T["retry"])
        _run(git, local, "apply", "--check", "-p1", "--binary", "--whitespace=nowarn", "-", data=data)
        publish(target, data, old)
        return digest(data)



def validate_file(repo,file,log=print,*,optional=False):
    """Check the exact bytes that will be consumed by Git. Never change the index."""
    if optional and file.name!="oscam-emu.patch":
        return None
    data=read(file)
    if not data:
        raise ValueError(T["badold"])
    header,sep,body=data.partition(b"\n\n")
    if optional and not header.startswith(b"patch version:"):
        return None
    def field(name,pattern):
        values=re.findall(rb"(?m)^patch "+name+rb": ([^\n]+)$",header)
        if len(values)!=1 or not re.fullmatch(pattern,values[0]):
            raise ValueError(T["format"])
        return values[0].decode("ascii")
    base=field(b"base commit",rb"[a-f0-9]{40}")
    target=field(b"target commit",rb"[a-f0-9]{40}")
    if not sep or not body.startswith(b"diff --git ") or not body.strip():
        raise ValueError(T["format"])
    if _oid(_run("git",repo,"rev-parse","HEAD"))!=base:
        raise ValueError(T["stale"])
    if b"patch payload sha256:" in header or b"patch checksum:" in header:
        checksum=field(b"checksum",rb"[a-f0-9]{64}")
        prefix,_,last=header.rpartition(b"patch checksum: ")
        if last!=checksum.encode() or digest(prefix+body)!=checksum:
            raise ValueError(T["check"])
        origin=_run("git",repo,"config","--get-all","remote.origin.url").decode().strip()
        if origin.rstrip("/") not in (UPSTREAM,UPSTREAM+".git"):
            raise ValueError(T["origin"])
        if digest(body)!=field(b"payload sha256",rb"[a-f0-9]{64}"):
            raise ValueError(T["check"])
    if b"patch validated tree:" in header:
        wanted=field(b"validated tree",rb"[a-f0-9]{40}")
        with tempfile.TemporaryDirectory(prefix="s4-verify-") as tmp:
            tmp=Path(tmp)
            _run("git",tmp,"init","--quiet","--template=")
            _run("git",tmp,"fetch","--quiet","--no-tags","--no-recurse-submodules",
                 "--depth=1",str(repo),base,local_fetch=True)
            _run("git",tmp,"read-tree",base)
            _run("git",tmp,"apply","--cached","--binary","--whitespace=nowarn","-",data=body)
            if _oid(_run("git",tmp,"write-tree"))!=wanted:
                raise ValueError(T["tree"])
    _run("git",repo,"apply","--binary","--check","-p1","--whitespace=nowarn","-",data=data)
    log(f"{T['passed']} · {base} → {target} · SHA-256 {digest(data)}")
    return data
