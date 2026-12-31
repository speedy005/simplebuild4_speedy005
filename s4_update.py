"""SpeedyNitroS4 update transactions. Linux / WSL, Python 3.10+, standard library."""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parent
PROJECT = 'speedy005/simplebuild4_speedy005'
BRANCH = 'master'
REMOTE = 'https://github.com/'+PROJECT+'.git'
INDEX = 'S4-MANIFEST.json'
BASE = 'S4-BASE.json'
ORIGINAL = '4dcba47ba66337d114e4ea9708781aab190ae1a3f84f81c37488715e2adbf6ef'
WSL_BASE = '059fc6be1042f7874fc2ad9c15573d5f3165403b6a13c12425e907b5e64938bc'
WSL_ROOT = Path('/mnt/c/Users/chris/Downloads/oscam_patch_manager/oscam_patch_manager_new/s4')
STATE = '.s4-updates'
LIMIT = 64 * 1024 * 1024


def require(test, text):
    if not test:
        raise ValueError(text)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def number(value):
    require(re.fullmatch(r'[0-9]{4}\.(?:0?[1-9]|1[0-2])\.[0-9]{1,6}', value), 'Invalid VERSION')
    return tuple(map(int, value.split('.')))


def safe(name):
    parts = name.split('/')
    require(len(name) <= 400 and all(re.fullmatch(r'[a-zA-Z0-9_.+@-]+', p)
            and p not in ('.','..') and not p.endswith('.') and p.lower() not in
            ('.git','.s4-updates','.venv','data','toolchains','profiles','configs','__pycache__','.env','.ssh','.aws','.codex','.agents')
            for p in parts), 'Unsafe path: '+name)
    return name


def path(root, name):
    p = root
    for part in safe(name).split('/'):
        p /= part
        require(not p.is_symlink(), 'Link refused: '+str(p))
    return p


def read(p):
    require(not p.is_symlink() and p.is_file() and p.stat().st_size <= LIMIT, 'Invalid file: '+str(p))
    return p.read_bytes()


def table(raw):
    obj = json.loads(raw)
    require(isinstance(obj,dict) and 1 <= len(obj) <= 4000, 'Invalid manifest')
    require(len({safe(n).lower() for n in obj}) == len(obj), 'Ambiguous paths')
    for h in obj.values():
        require(re.fullmatch('[a-f0-9]{64}',h), 'Invalid SHA-256')
    return obj


def release(raw):
    info = json.loads(raw)
    require(info['project']==PROJECT and info['branch']==BRANCH,'Wrong repository or branch')
    number(info['version'])
    files = table(json.dumps(info['files']))
    require(INDEX not in files and files.get(BASE)==ORIGINAL and files.get('S4-WSL.json')==WSL_BASE and
            {'s4','s4.py','s4_update.py','VERSION','core/builder.py'} <= files.keys(), 'Incomplete release')
    require(files['VERSION']==digest((info['version']+'\n').encode()),'Version mismatch')
    return info['version'], {**files, INDEX:digest(raw)}


def verify(root, expected):
    for n,h in expected.items():
        p=path(root,n)
        if h is None:
            require(not p.exists(), 'New file collision: '+n)
        else:
            require(digest(read(p))==h, 'Local change or checksum failure: '+n)


def local(root, original=None):
    if (root/INDEX).exists():
        version, files=release(read(path(root,INDEX)))
    else:
        require(original is not None and digest(original)==ORIGINAL, 'Missing trusted base')
        version, files='original',table(original)
    verify(root,files)
    return version,files


def git_snapshot(folder, current=None, installed=None):
    # Never use the working tree, its credentials, hooks, branch, remote or index.
    env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0')
    def git(*args):
        return subprocess.run(['git','-c','core.hooksPath=/dev/null','-c','http.followRedirects=false',
                               '-c','fetch.fsckObjects=true',*args],cwd=folder,env=env,check=True,
                              stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120).stdout
    git('init','--bare','--template=','-q')
    try:
        git('fetch','--no-tags','--no-recurse-submodules',REMOTE,'refs/heads/'+BRANCH)
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:
        raise ValueError(f"Git fetch failed: {PROJECT} / {BRANCH} (network or repository unavailable)") from exc
    tip=git('rev-parse','--verify','FETCH_HEAD^{commit}').decode().strip()
    git('fsck','--strict','--no-dangling',tip)
    require(git('rev-parse','--is-shallow-repository').strip()==b'false','Incomplete Git history')
    if current:
        require(re.fullmatch('[a-f0-9]{40,64}',current),'Invalid saved commit')
        git('merge-base','--is-ancestor',current,tip)
    entries={}
    total=0
    for line in git('ls-tree','-rlz',tip).split(b'\0'):
        if not line:
            continue
        meta,n=line.split(b'\t',1)
        mode,kind,oid,size=meta.split()
        require(kind==b'blob' and mode in (b'100644',b'100755'), 'Unsupported Git entry')
        total+=int(size)
        require(total<=LIMIT and len(entries)<4000,'Release too large')
        entries[safe(n.decode())]=oid.decode()
    require(INDEX in entries,'No SpeedyNitroS4 release manifest on master')
    files={n:git('cat-file','blob',oid) for n,oid in entries.items()}
    version,expected=release(files[INDEX])
    require({n:digest(b) for n,b in files.items()}==expected,'Git snapshot checksum failure')
    if installed:
        revisions=[current] if current else git('log','--format=%H',tip,'--',INDEX).decode().splitlines()
        require(any(git('ls-tree',rev,'--',INDEX) and digest(git('show',rev+':'+INDEX))==installed
                    for rev in revisions),'Installed SpeedyNitroS4 manifest is absent from verified master history. Check release publication and local source version.')
    return tip,files


def atomic(p, data, mode=0o644, create=False):
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(data)
        f.flush()
        os.fchmod(f.fileno(),mode)
        os.fsync(f.fileno())
    try:
        if create:
            os.link(tmp,p)
        else:
            os.replace(tmp,p)
    finally:
        tmp.unlink(missing_ok=True)


def save(store,state):
    atomic(store/'state.json',json.dumps(state,sort_keys=True).encode(),0o600)


def state_at(store):
    f=path(store,'state.json')
    return json.loads(read(f)) if f.exists() else {}


def restore(root,store,state):
    ticket=state['pending']
    require(re.fullmatch('[a-f0-9]{32}',ticket),'Invalid backup reference')
    backup=path(store,ticket)
    meta=read(path(backup,'record.json'))
    require(digest(meta)==state['hash'],'Backup manifest mismatch')
    record=json.loads(meta)
    before,after=record['before'],record['after']
    for n,h in before.items():
        p=path(root,n)
        value=digest(read(p)) if p.exists() else None
        require(value in (h,after[n]),'File changed during recovery: '+n)
        if h:
            require(digest(read(path(backup,'files/'+n)))==h,'Invalid backup: '+n)
    for n,h in before.items():
        p=path(root,n)
        if h is None:
            if p.exists():
                require(digest(read(p))==after[n],'New file modified: '+n)
                p.unlink()
        else:
            atomic(p,read(path(backup,'files/'+n)),record['modes'][n])
    verify(root,before)
    save(store,record['previous'])


def commit(root,store,old,new,changes,tip,previous):
    before={n:old.get(n) for n in changes}
    after={n:new[n] for n in changes}
    verify(root,{**old,**before})
    ticket=uuid.uuid4().hex
    backup=store/ticket
    backup.mkdir(mode=0o700)
    modes={}
    for n,h in before.items():
        if h:
            p=path(root,n)
            modes[n]=stat.S_IMODE(p.stat().st_mode)&0o777
            data=read(p)
            require(digest(data)==h,'Backup race: '+n)
            atomic(backup/'files'/n,data,0o600)
            require(digest(read(backup/'files'/n))==h,'Backup failure: '+n)
    meta=json.dumps(dict(before=before,after=after,modes=modes,previous=previous),sort_keys=True).encode()
    atomic(backup/'record.json',meta,0o600)
    pending={'pending':ticket,'hash':digest(meta)}
    save(store,pending)
    try:
        for n in sorted(changes,key=lambda n:(n==INDEX,n=='VERSION',n)):
            verify(root,{n:before[n]})
            atomic(path(root,n),changes[n],0o755 if n=='s4' else modes.get(n,0o644),before[n] is None)
        verify(root,new)
        save(store,{'last':ticket,'hash':digest(meta),'commit':tip,'manifest':new[INDEX]})
    except BaseException:
        restore(root,store,pending)
        raise
    return ticket


@contextlib.contextmanager
def locked(root):
    store=root/STATE
    require(not store.is_symlink(),'Unsafe update directory')
    store.mkdir(mode=0o700,exist_ok=True)
    require(store.is_dir() and store.stat().st_uid==os.geteuid(),'Unexpected update directory owner')
    with path(store,'lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield store


def plan(root,store,offline=None):
    state=state_at(store)
    require(not state.get('pending'),'Interrupted transaction: run recovery first')
    original=read(path(offline,BASE)) if offline and not (root/INDEX).exists() else None
    if offline and not (root/INDEX).exists() and not (root/'.github/workflows/sync-s4_streamboard.yml').exists():
        legacy=read(path(offline,'S4-WSL.json'))
        require(digest(legacy)==WSL_BASE,'Unknown WSL base')
        # Match one complete trusted source tree. Never mix individual hashes.
        require(digest(original)==ORIGINAL,'Unknown original base')
        upstream=table(original)
        del upstream['.github/workflows/sync-s4_streamboard.yml']
        old_version,old='original',upstream
        try:
            verify(root,old)
        except (ValueError,FileNotFoundError):
            old=table(legacy)
            verify(root,old)
    else:
        old_version,old=local(root,original)
    if offline:
        raw=read(path(offline,INDEX))
        target,new=release(raw)
        tip=None
        files={n:read(path(offline,n)) for n,h in new.items() if h!=old.get(n)}
    else:
        with tempfile.TemporaryDirectory() as td:
            tip,files=git_snapshot(Path(td),state.get('commit'),old[INDEX])
        raw=files[INDEX]
        target,new=release(raw)
    require(old.keys()<=new.keys(),'Removing managed files is not supported')
    if old_version!='original':
        if old_version==target:
            require(old==new,'Same version with different content')
            return None
        require(number(target)>number(old_version),'Downgrade refused')
    changes={n:files[n] for n,h in new.items() if old.get(n)!=h}
    verify(root,{n:None for n in new.keys()-old.keys()})
    for n,data in changes.items():
        require(digest(data)==new[n],'Package checksum failure: '+n)
        if n.endswith('.py'):
            compile(data,n,'exec')
        elif n=='s4' or n.endswith('.sh'):
            subprocess.run(['bash','--noprofile','--norc','-n'],input=data,check=True,
                           env={'PATH':os.defpath},stderr=subprocess.PIPE,timeout=10)
    return dict(old=old,new=new,changes=changes,version=target,previous=state,
                source=old_version,tip=tip,token=tip or digest(raw))


def windows_backup(root):
    if root.resolve() != WSL_ROOT:
        return
    drive=Path('/mnt/d')
    require(drive.is_mount(),'D: not mounted')
    folder=drive/'18147/Projektzentralen-Sicherungen/Simplebuild4-WSL'/uuid.uuid4().hex
    folder.mkdir(mode=0o700,parents=True)
    target=folder/'s4.tar'
    for mode in ('-cf','-df'):
        subprocess.run(['tar',mode,str(target),'-C',str(root),'.'],check=True,
                       env={k:v for k,v in os.environ.items() if k!='TAR_OPTIONS'})
    with target.open('rb') as f:
        h=hashlib.sha256()
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    atomic(folder/'SHA256SUMS.txt',(h.hexdigest()+'  s4.tar\n').encode())
    return target


def perform(root,store,offer):
    require(state_at(store)==offer['previous'],'Update state changed')
    windows_backup(root)
    return commit(root,store,offer['old'],offer['new'],offer['changes'],offer['tip'],offer['previous'])


def rollback(root,store,recover=False):
    state=state_at(store)
    require(('pending' if recover else 'last') in state,'No matching restore point')
    windows_backup(root)
    if not recover:
        require('last' in state and 'pending' not in state,'No completed update to undo')
        current=local(root)[1]
        require(current[INDEX]==state['manifest'],'Release changed since update')
        state={'pending':state['last'],'hash':state['hash']}
        save(store,state)
    require('pending' in state,'No interrupted transaction')
    restore(root,store,state)


def main():
    parser=argparse.ArgumentParser(description='SpeedyNitroS4 • verified master / offline update')
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--check',action='store_true')
    group.add_argument('--rollback',action='store_true')
    group.add_argument('--recover',action='store_true')
    sources=parser.add_mutually_exclusive_group()
    sources.add_argument('--package',type=Path,help='Read an extracted update package')
    sources.add_argument('--install-to',type=Path,help='Use this extracted update on an existing installation')
    args=parser.parse_args()
    root=args.install_to.resolve(strict=True) if args.install_to else ROOT
    if args.install_to:
        require(root!=ROOT and root not in ROOT.parents and ROOT not in root.parents,'Choose a separate target')
    package=args.package.resolve(strict=True) if args.package else None
    if package:
        require(package.is_dir() and package!=root and root not in package.parents and package not in root.parents,'Extract separately')
    with locked(root) as store:
        if args.recover or args.rollback:
            if input('Type RESTORE to confirm: ').strip()!='RESTORE':
                return 2
            rollback(root,store,args.recover)
            print('Restored. Restart SpeedyNitroS4.')
            return 0
        offer=plan(root,store,ROOT if args.install_to else package)
        if not offer:
            print('Already current.')
            return 0
        print(offer['source'],'→',offer['version'],len(offer['changes']),'files',offer['token'])
        if args.check:
            return 0
        phrase='UPDATE '+offer['version']
        if input('Type '+phrase+' to confirm: ').strip()!=phrase:
            return 2
        print('Backup:',store/perform(root,store,offer))
        print('Verified. Restart SpeedyNitroS4.')
    return 0


if __name__=='__main__':
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as e:
        sys.exit(str(e.cmd[0])+' failed ('+str(e.returncode)+'): '+(e.stderr or b'').decode(errors='replace')[:400])
    except Exception as e:
        sys.exit('Update stopped: '+str(e))
