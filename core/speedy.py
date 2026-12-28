"""Speedy005 integration for S4. Source edits are opt-in per checkout."""
import html
import json
import os
import re
import stat
import tempfile
from pathlib import Path
from core import patch_export as git

LANGUAGES=("de","en","bg","es","fr","it","nl","pl","pt","tr")
DEFAULTS = dict(language="",author="speedy005", project="speedy005/oscam-emu-new", branch="master",
                commit="", camname="OSCam-Icam", c_build="by speedy005",
                html_build="- by speedy005", timing="manual", skip=False, skipped=False)
TIMINGS = ("manual", "checkout", "after_repo_patch")
FILES = ("oscam.c", "webif/status/status.html")
COMMIT = '<LI CLASS="configmenu"><A HREF="##SCM_URL##/commit/##CS_GIT_COMMIT##" TARGET="_blank">Commit</A></LI>'
START = "<!-- SPEEDY005_BUILD_START -->"
END = "<!-- SPEEDY005_BUILD_END -->"


def require(ok, key, detail=""):
    if not ok:
        raise ValueError(git.T[key] + (" · " + detail if detail else ""))


def eligible(manager):
    return manager.config.url.rstrip("/") in (git.UPSTREAM, git.UPSTREAM+".git")


def check_repo(manager, paths):
    repo = manager.repo_path
    require(eligible(manager) and repo.parent == paths.repos_dir == paths.root/"data/repos"
            and repo.name.startswith("oscam-") and repo.resolve() == repo and
            (repo/".git").is_dir() and not (repo/".git").is_symlink(), "folder")
    origin = git._run("git", repo, "config", "--get-all", "remote.origin.url").decode().strip()
    require(origin.rstrip("/") in (git.UPSTREAM,git.UPSTREAM+".git"), "origin")
    return repo


def config(manager):
    return manager.repo_path.parent.parent/(manager.repo_path.name+".speedy.json")


def validate(opts):
    require(set(opts)==set(DEFAULTS) and opts["timing"] in TIMINGS, "format")
    require(opts["language"] in ("",)+LANGUAGES,"format")
    for key,val in opts.items():
        if key in ("skip","skipped"):
            require(type(val) is bool,"format")
        else:
            require(isinstance(val,str) and val.isprintable() and len(val)<=255,"format",key)
    require(opts["author"].strip(),"name")
    require(not opts["commit"] or re.fullmatch("[a-fA-F0-9]{40}",opts["commit"]),"pin")
    require(re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*",opts["project"])
            and re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9._/-]*",opts["branch"]),"ref")
    for key in ("camname","c_build"):
        require(not any(x in opts[key] for x in ('"', '\\','??')), "format",key)
    require(opts["camname"].strip() and "##" not in opts["html_build"],"format")
    return opts


def load(manager):
    raw=git.read(config(manager))
    return validate({**DEFAULTS,**(json.loads(raw) if raw is not None else {})})


def write(path, data, old):
    with git.stage(path.parent,data) as tmp:
        require(git.read(path)==old,"changed",path.name)
        if old is not None:
            tmp.chmod(stat.S_IMODE(path.stat().st_mode)&0o777)
            os.replace(tmp,path)
        else:
            os.link(tmp,path)
    require(git.read(path)==data,"check",path.name)


def save(manager, opts):
    p=config(manager)
    require(p.parent.resolve()==p.parent and eligible(manager),"folder")
    validate(opts)
    git._run("git",p.parent,"check-ref-format","refs/heads/"+opts["branch"])
    write(p,json.dumps(opts,ensure_ascii=False,indent=2).encode(),git.read(p))


def transform(c,h,opts,details=()):
    validate(opts)
    def literal(value):
        return value.replace("%","%%")
    # Keep upstream date types, feature guards and signature reporting intact.
    start="/* SPEEDY005_INFO_START */"
    end="/* SPEEDY005_INFO_END */"
    require(c.count("Unix Starttime:")==1 and len(re.findall(r"if\s*\(osi\.system_ca_file\)",c))==1,
            "markers","oscam.c")
    date=re.compile(r'(?m)^([ \t]*)fprintf\(fp,\s*"Build Date:[^\n]+\);[ \t]*$')
    require(len(date.findall(c))==1,"markers","Build Date")
    indent=date.findall(c)[0]
    if start in c or end in c:
        require(c.count(start)==c.count(end)==1,"markers","oscam.c")
        pattern=re.compile(r'(?ms)^[ \t]*'+re.escape(start)+'.*?'+re.escape(end))
    else:
        pattern=re.compile(r'(?m)^[ \t]*fprintf\(fp,\s*"Version:\s+%s(?:@%s)?\\n",\s*CS_VERSION(?:,\s*CS_GIT_COMMIT)?\);')
    require(len(pattern.findall(c))==1,"markers","Version")
    lines=[start,
        'fprintf(fp, "Version:              '+literal(opts["camname"])+r' %s\n", CS_VERSION);',
        'fprintf(fp, "Build:                '+literal(opts["c_build"])+r'\n");',
        r'fprintf(fp, "Toolchain S4:         %s\n", CS_TARGET);',
        '#ifdef __OPTIMIZE__',r'fprintf(fp, "Optimization:         enabled\n");','#endif',
        '#if defined(__ARM_NEON) || defined(__ARM_NEON__)',r'fprintf(fp, "Neon:                 yes / 128\n");','#endif',
        '#ifndef USE_COMPRESS',r'fprintf(fp, "Compression:          no\n");','#endif']
    for label,value in details:
        safe=json.dumps(str(value),ensure_ascii=False)[1:-1].replace("?","\\?")
        lines.append('fprintf(fp, "'+label+': '+literal(safe)+r'\n");')
    lines.append(end)
    c=pattern.sub(lambda m:"\n".join(indent+line for line in lines),c)
    require(h.count(START)==h.count(END) and h.count(START)<=1 and h.count(COMMIT)==1,
            "markers","status.html")
    if START in h:
        require(h.index(START)<h.index(END),"markers","status.html")
        h=re.sub(r'(?ms)^[ \t]*'+re.escape(START)+'.*?'+re.escape(END)+r'[ \t]*\n?', '', h)
        require(START not in h and h.count(COMMIT)==1,"markers","status.html")
    block=(START+'\n<LI CLASS="configmenu"><B>- <font style="color:#0048ff;">build</font> '
           +'<font style="color:#0048ff;">'+html.escape(opts["html_build"])+'</font></B></LI>\n'+END)
    pos=h.index(COMMIT)
    pad=h[h.rfind("\n",0,pos)+1:pos]
    require(not pad.strip(),"markers","Commit")
    return c,h.replace(COMMIT,block+"\n"+pad+COMMIT)


def apply_metadata(manager,paths,opts,log,details=()):
    repo=check_repo(manager,paths)
    before={}
    for n in FILES:
        f=repo/n
        require(f.resolve()==f and f.is_file(),"unsafe",n)
        before[f]=git.read(f)
    text=[b.decode("utf8").replace("\r\n","\n") for b in before.values()]
    output=transform(*text,opts,details)
    after={f:s.replace("\n","\r\n" if b"\r\n" in before[f] else "\n").encode()
           for f,s in zip(before,output)}
    changed=[f for f in before if before[f]!=after[f]]
    if not changed:
        log(git.T["passed"])
        return
    require(paths.backup_dir.resolve()==paths.backup_dir,"unsafe")
    folder=Path(tempfile.mkdtemp(prefix="spatch-",dir=paths.backup_dir))
    for f,b in before.items():
        write(folder/f.name,b,None)
    log(git.T["backup"]+" · "+str(folder))
    try:
        for f in changed:
            require(f.resolve()==f,"unsafe")
            write(f,after[f],before[f])
        require(all(git.read(f)==after[f] for f in before),"check")
    except BaseException:
        for f in reversed(changed):
            if f.resolve()==f and git.read(f)==after[f]:
                write(f,before[f],after[f])
        raise
    log(git.T["saved"]+" · "+" / ".join(f.name for f in changed))


def hook(manager, event, log=None, details=()):
    if not manager or not eligible(manager) or not config(manager).exists():
        return True
    from core.paths import Paths
    from translation import _current_lang
    token=git.labels.set(git.messages(_current_lang))
    log=log or print
    try:
        paths=Paths.detect()
        check_repo(manager,paths)
        opts=load(manager)
        if opts["language"]:git.labels.set(git.messages(opts["language"]))
        if event=="checkout":
            opts["skipped"],opts["skip"]=opts["skip"],False
            save(manager,opts)
        if opts["skipped"]:
            log(git.T["skip"])
        elif event=="build" and opts["timing"]!="manual":
            src=manager.repo_path/"oscam.c"
            require(src.resolve()==src,"unsafe")
            if b"/* SPEEDY005_INFO_START */" in (git.read(src) or b""):
                apply_metadata(manager,paths,opts,log,details)
        elif opts["timing"]==event:
            apply_metadata(manager,paths,opts,log,details)
        return True
    except Exception as exc:
        log(git.T["error"]+" · "+git.describe(exc))
        return False
    finally:
        git.labels.reset(token)
