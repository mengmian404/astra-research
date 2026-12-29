"""Astra Research five-skill installer. All changes are per-user, with the skills published last."""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import urllib.error
import uuid
import zipfile
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
RES = HERE/'resources'
WIN = os.name == 'nt'
HOME = Path.home()
APP = Path(os.environ.get('CODEX_HOME') or HOME/'.codex').expanduser()
ROOT = (APP if WIN else HOME/'.agents')/'skills'
STORE = ROOT.parent/'astra-research-kit'
CACHE = STORE/'cache'
CORE, CNS, FIG = 'astra-research', 'cns-figure-skill', 'figgenie-paper-diagram'
NAMES = (CORE, 'good-question', 'good-story', CNS, FIG)


def log(*args):
    print(*args, flush=True)


def need(check, message):
    if not check:
        raise RuntimeError(message)


def link(p):
    return p.is_symlink() or getattr(p,'is_junction',lambda:False)()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name('.pending-'+uuid.uuid4().hex[:12])
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    os.replace(tmp,path)


def sha(path, algorithm='sha256'):
    h=hashlib.new(algorithm)
    with path.open('rb') as fp:
        for b in iter(lambda:fp.read(1024*1024),b''):
            h.update(b)
    return h.hexdigest()


def child(path,name):
    rel=PurePosixPath(name)
    need(not rel.is_absolute() and bool(rel.parts) and '..' not in rel.parts
         and ':' not in name and '\\' not in name and str(rel)==name,
         'Unsafe package member: '+str(name))
    return path.joinpath(*rel.parts)


def inventory(folder):
    need(folder.is_dir() and not link(folder),'Unexpected folder: '+str(folder))
    result={}
    for p in folder.rglob('*'):
        need(not link(p),'Unexpected link: '+str(p))
        if p.is_file() and p.name not in ('.DS_Store','desktop.ini','Thumbs.db') and '__pycache__' not in p.parts:
            result[p.relative_to(folder).as_posix()]=sha(p)
    return result


def execute(cmd,*,wd,seconds=180,env=None,stream=False):
    proc=subprocess.run([str(x) for x in cmd],cwd=wd,env=env,stdin=subprocess.DEVNULL,
                        stdout=None if stream else subprocess.PIPE,stderr=subprocess.STDOUT,
                        encoding='utf8',errors='replace',timeout=seconds,shell=False)
    need(proc.returncode==0, f'Command failed ({proc.returncode}): {Path(cmd[0]).name} '+str((proc.stdout or '')[-1500:]))
    return (proc.stdout or '').strip()


def prior_package(registry):
    # Match complete published builds, including a 3.0 core installed over a 2.1 runtime.
    for path in ('previous350.json','previous340.json','previous330.json','previous320.json','previous310.json','previous301.json','previous30.json','previous21.json'):
        source=read(RES/path)
        if registry.get('package')==source['package']:
            return source
    return None


def precheck():
    need(sys.version_info>=(3,10),'Use Python 3.10 or later.')
    need(APP.is_absolute() and all(not link(p) for p in (ROOT.parent,ROOT,STORE,CACHE)), 'Check user skill and runtime paths. No linked installation folders.')
    index=read(HERE/'checksums.json')
    need(set(index)=={'skills','resources','selftest.py'},'Incomplete package index.')
    for name in ('skills','resources'):
        need(inventory(HERE/name)==index[name],'The extracted files do not match checksums.json: '+name)
    need(sha(HERE/'selftest.py')==index['selftest.py'],'selftest.py has changed')
    previous=read(RES/'previous.json')
    skills=read(RES/'skills.json')
    need(set(skills)==set(NAMES) and all('SKILL.md' in v for v in skills.values()),'Invalid skill set.')
    files={n+'/'+p:v for n,tbl in skills.items() for p,v in tbl.items()}
    need(files==index['skills'],'Skill manifest mismatch.')
    active=STORE/'installed.json'
    registry=read(active) if active.is_file() else {}
    same=registry.get('package')==sha(HERE/'checksums.json')
    old=prior_package(registry)
    plan={}
    for name in NAMES:
        dirs=list(dict.fromkeys([ROOT/name,APP/'skills'/name,HOME/'.codex/skills'/name,HOME/'.agents/skills'/name]))
        existing=[x for x in dirs if x.exists() or link(x)]
        need(len(existing)<=1,'Conflicting copies of '+name+': '+str(existing))
        if not existing:
            plan[name]='install'
            continue
        loc=existing[0]
        need(loc==ROOT/name and not link(loc),'Existing installation in another location. Preserved: '+str(loc))
        actual=inventory(loc)
        if same and actual==registry.get('installed',{}).get(name):
            plan[name]='keep'
        elif old:
            expected=old['core'] if name==CORE else skills[name]
            need(actual==registry.get('installed',{}).get(name) and all(actual.get(k)==v for k,v in expected.items()),
                 'Locally modified legacy files preserved: '+str(loc))
            plan[name]='upgrade' if name==CORE else 'keep'
        elif name in previous and actual==previous[name]:
            plan[name]='keep' if name!=CORE else 'upgrade'
        else:
            raise RuntimeError('Existing custom or different skill preserved. Compare versions before installing: '+str(loc))
    if old:
        need(all(plan[n]=='keep' for n in NAMES if n!=CORE) and plan[CORE]=='upgrade','Incomplete installation. Restore the matching original package before upgrading.')
        verify_runtime(registry['settings'])
    elif registry and not same:
        raise RuntimeError('Existing runtime belongs to a different release. Preserved.')
    return plan,registry


def fetch(urls,target,cap,verify):
    """Only fetch the declared archives, never executable installers."""
    errors=[]
    for local in (HERE/'downloads'/target.name,target):
        if local.is_file() and not link(local):
            try:
                verify(local)
                log('  Local archive OK:',local.name)
                return local
            except Exception as e:
                errors.append(str(e)[:220])
    target.parent.mkdir(parents=True,exist_ok=True)
    for url in (urls+[urls[0]]):
        need(url.startswith(('https://codeload.github.com/','https://github.com/','https://media.icml.cc/','https://registry.npmjs.org/')), 'Unsupported source')
        temp=target.with_name('.part-'+uuid.uuid4().hex)
        try:
            request=urllib.request.Request(url,headers={'User-Agent':'Astra-Research-Setup/3.6.0'})
            total=0
            log('  Download',url)
            with urllib.request.urlopen(request,timeout=100) as response, temp.open('xb') as out:
                need(response.geturl().startswith('https://'),'HTTPS redirect required')
                while True:
                    data=response.read(1024*1024)
                    if not data:break
                    total+=len(data)
                    need(total<=cap,'Archive exceeds allowed size')
                    out.write(data)
                    if total%(32*1024*1024)==0:log(' ',total//(1024*1024),'MiB')
            verify(temp)
            os.replace(temp,target)
            return target
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,EOFError,urllib.error.URLError) as err:
            errors.append(str(err)[:200])
            log('  Download failed, will try again if possible:',str(err)[:180])
        finally:
            if temp.is_file():temp.unlink()
    raise RuntimeError(target.name+': '+str(errors[-3:])+' . Check network access. A verified upstream ZIP may also be placed in downloads/ beside install.py.')


def extract_data(item,stage):
    target=child(stage,item['dest'])
    expected=item['hashes']
    def inspect(path,verify_hashes=False):
        with zipfile.ZipFile(path) as z:
            if 'commit' in item:
                need(z.comment.decode('ascii','ignore')==item['commit'],'Unexpected upstream commit')
            mapping={}
            for f in z.infolist():
                if f.is_dir():continue
                name=f.filename
                if item['folder']:
                    name=name.partition('/')[2]
                    if not name.startswith(item['folder']):continue
                    name=name[len(item['folder']):]
                if name not in expected:continue
                need(name not in mapping and f.file_size<75_000_000,'Unexpected archive member')
                mapping[name]=f.filename
            need(len(mapping)==len(expected),'Incomplete archive for '+item['dest'])
            if verify_hashes:
                for name,entry in mapping.items():
                    need(hashlib.sha256(z.read(entry)).hexdigest()==expected[name],'Invalid upstream file: '+name)
            return mapping
    archive=fetch(item['urls'],CACHE/item['file'],int(item['compressed']*1.8)+1048576,lambda path:inspect(path,True))
    names=inspect(archive)
    with zipfile.ZipFile(archive) as z:
        for name,entry in names.items():
            h=expected[name]
            result=child(target,name)
            data=z.read(entry)
            need(hashlib.sha256(data).hexdigest()==h,'Upstream asset changed: '+name)
            result.parent.mkdir(parents=True,exist_ok=True)
            with result.open('xb') as f:f.write(data)
    log('  Verified',len(expected),'files for',item['dest'])


def mathjax(folder):
    """Extract only SHA-512-verified regular files. Never run npm lifecycle scripts."""
    lock=read(RES/'mathjax-lock.json')['packages']
    for key,meta in lock.items():
        if not key:continue
        need(key.startswith('node_modules/') and meta['integrity'].startswith('sha512-'),'Bad dependency record')
        target=child(folder,key)
        digest=base64.b64decode(meta['integrity'][7:],validate=True).hex()
        def verified(blob):
            need(sha(blob,'sha512')==digest,'Incorrect npm archive hash for '+key)
        tar=fetch([meta['resolved']],CACHE/('npm-'+digest[:16]+'.tgz'),48*1024*1024,verified)
        total=0
        with tarfile.open(tar,'r:gz') as t:
            for m in t:
                if m.isdir():continue
                total+=m.size
                need(m.isfile() and m.name.startswith('package/') and total<180*1024*1024,'Unsupported npm archive entry')
                f=child(target,m.name[len('package/'):])
                f.parent.mkdir(parents=True,exist_ok=True)
                with t.extractfile(m) as inp,f.open('xb') as out:shutil.copyfileobj(inp,out)
    log('  Verified',len(lock)-1,'MathJax modules.')



def configure_python(runtime):
    isolated=runtime/'env'
    exe=isolated/('Scripts/python.exe' if WIN else 'bin/python')
    if not exe.is_file():
        log('  Creating a private environment from',sys.executable)
        execute([sys.executable,'-X','utf8','-I','-B','-m','venv',isolated],wd=runtime,seconds=360)
    winlock=WIN and sys.version_info[:2]==(3,12) and platform.machine().lower() in ('amd64','x86_64') and sys.maxsize>2**32
    req=RES/('requirements-win312.txt' if winlock else 'requirements-other.txt')
    pip=[exe,'-X','utf8','-I','-B','-m','pip','--isolated','--disable-pip-version-check']
    wh=HERE/'downloads'/'wheels'
    target=['--no-index','--find-links',wh] if wh.is_dir() else ['--index-url','https://pypi.org/simple']
    command=pip+['install','--only-binary=:all:','--no-input','--retries','3','--timeout','80','--progress-bar','off']
    if winlock:command.append('--require-hashes')
    # Repeat only after a failed install. Never mutate the user's system interpreter.
    if not (runtime/'dependencies.json').is_file():
        execute(command+target+['-r',req],wd=runtime,seconds=2400,stream=True)
    execute(pip+['check'],wd=runtime)
    info=execute([exe,'-X','utf8','-I','-B','-c',"""import json,sys,os,playwright
from pathlib import Path
from importlib.metadata import version
from playwright.sync_api import sync_playwright
import matplotlib, numpy, PIL, pptx, fontTools, lxml.etree, pymupdf, jsonschema, yaml
node=Path(playwright.__file__).resolve().parent/'driver'/('node.exe' if os.name=='nt' else 'node')
data={n:version(n) for n in ['matplotlib','numpy','pillow','fonttools','pymupdf','python-pptx','lxml','playwright','jsonschema','PyYAML']}
print(json.dumps({'node':str(node),'versions':data,'python':sys.executable}))
"""],wd=runtime,seconds=180)
    settings=json.loads(info.splitlines()[-1])
    node=Path(settings['node'])
    need(node.is_file(),'Playwright Node runtime missing')
    settings['node_version']=execute([node,'--version'],wd=runtime)
    need(int(settings['node_version'].lstrip('v').split('.')[0])>=18,'Node 18+ required')
    settings['locked_windows_312']=winlock
    save(runtime/'dependencies.json',settings)
    return settings


def browser_for(runtime,exe):
    directory=runtime/'browser'
    env={**os.environ,'PLAYWRIGHT_BROWSERS_PATH':str(directory)}
    paths=[]
    if WIN:
        for envkey,default in [('ProgramFiles',r'C:\Program Files'),('ProgramFiles(x86)',r'C:\Program Files (x86)'),('LOCALAPPDATA','')]:
            root=Path(os.environ.get(envkey) or default)
            if root.is_absolute():
                paths.extend(root/item for item in ['Microsoft/Edge/Application/msedge.exe','Google/Chrome/Application/chrome.exe'])
    elif sys.platform=='darwin':
        paths+=[Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'),Path('/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge')]
    for app in ('google-chrome','chromium','chromium-browser','msedge'):
        path=shutil.which(app)
        if path:paths.append(Path(path))
    code="""import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    exe=sys.argv[1] if len(sys.argv)>1 else p.chromium.executable_path
    b=p.chromium.launch(headless=True,executable_path=exe)
    try:
        page=b.new_page()
        page.set_content('<svg width="80" height="50"><circle cx="20" cy="20" r="10"/></svg>')
        assert page.locator("circle").count()==1 and len(page.pdf())>300
    finally:b.close()
    print(exe)
"""
    for path in dict.fromkeys(paths):
        if not path.is_file():continue
        try:
            execute([exe,'-X','utf8','-I','-B','-c',code,path],wd=runtime,env=env,seconds=55)
            return str(path)
        except (OSError,RuntimeError,subprocess.TimeoutExpired):
            log('  Browser unavailable:',path.name)
    log('  No usable local Chromium browser found. Installing Chromium for this runtime.')
    execute([exe,'-X','utf8','-I','-B','-m','playwright','install','--no-shell','chromium'],wd=runtime,env=env,seconds=1200,stream=True)
    return execute([exe,'-X','utf8','-I','-B','-c',code],wd=runtime,env=env,seconds=60).splitlines()[-1]


def test_install(folder,settings):
    exe=Path(settings['python'])
    need(exe.is_file(),'Runtime missing: '+str(exe))
    with tempfile.TemporaryDirectory(prefix='af-') as td:
        result=execute([exe,'-X','utf8','-I','-B',HERE/'selftest.py',folder,td],wd=td,seconds=420)
        record=read(Path(td)/'verified.json')
    log('  Self-test OK:',', '.join(record['passed']))
    return record


def verify_runtime(settings):
    base=Path(settings['toolkit']).parent
    need(base.parent==STORE and base.is_dir() and not link(base),'Unrecognized private runtime location')
    for label in ('python','node','toolkit'):
        f=Path(settings[label])
        need(f.is_absolute() and f.is_relative_to(base) and f.exists(),'Missing installed resource: '+label)
    need(Path(settings['browser']).is_file(),'Browser is missing. Repair the existing runtime before upgrading.')
    need(all(read(ROOT/name/'runtime.json')==settings for name in (CORE,CNS,FIG)),
         'Runtime paths are inconsistent. Preserved existing skills.')


def replace_core_only(plan,registry):
    # An existing compatible runtime is immutable. Only swap the core and retest from the final paths.
    log('[2/6] Found a compatible installation. Keeping the gallery and drawing environment offline.')
    settings=registry['settings']
    verify_runtime(settings)
    with tempfile.TemporaryDirectory(prefix='core-',dir=STORE) as tmp:
        stage=Path(tmp)
        shutil.copytree(HERE/'skills'/CORE,stage/CORE,ignore=shutil.ignore_patterns('__pycache__','*.pyc','.DS_Store','desktop.ini','Thumbs.db'))
        shutil.copyfile(ROOT/CORE/'runtime.json',stage/CORE/'runtime.json')
        log('[3/6] Keeping Good Question, Good Story, CNS and FigGenie')
        log('[4/6] Checking version before backup')
        publish(stage,plan,settings,None,cached=registry)


def publish(staged,plan,settings,proof,cached=None):
    ROOT.mkdir(parents=True,exist_ok=True)
    backups=STORE/'backups'/(dt.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
    prior=cached['installed'] if cached else read(RES/'previous.json')
    updated=[]
    moved=[]
    log('  Recording hashes for the installed files. The gallery contains over 12,000 files.')
    installed={n:(prior[n] if cached and plan[n]=='keep' else inventory(staged/n)) for n in NAMES}
    try:
        for name in NAMES:
            path=ROOT/name
            if plan[name]=='keep':
                if not cached:need(installed[name]==inventory(path),'A pre-existing skill changed during setup: '+name)
                continue
            if plan[name]=='upgrade':
                need(inventory(path)==prior[name],'Skill changed while installing: '+name)
                backups.mkdir(exist_ok=True,parents=True)
                if cached:shutil.copyfile(STORE/'installed.json',backups/'installed.json')
                path.rename(backups/name)
                moved.append(name)
            need(not path.exists() and not link(path),'New conflict: '+str(path))
            (staged/name).rename(path)
            updated.append(name)
        log('  Rechecking installed files and skill routing')
        for name in NAMES:
            need(inventory(ROOT/name)==installed[name],'Installation verification failed: '+name)
        for name in (CORE,CNS,FIG):
            need(read(ROOT/name/'runtime.json')==settings,'Runtime paths are not synchronized')
        if cached:
            log('[5/6] Verifying discovery, post-draft review, the gallery and figures')
            proof=test_install(ROOT,settings)
            log('[6/6] Confirming upgrade')
        info=json.loads(execute([settings['python'],'-X','utf8','-B',ROOT/CORE/'scripts/research.py','doctor'],wd=STORE))
        need(info['version']=='3.6.0' and info['gallery_index'] and info['icml_2027_local'] and Path(info['figure_python'])==Path(settings['python']),'Installed component check failed')
        need(all(Path(info['optional_skills'][n]).resolve()==(ROOT/n/'SKILL.md').resolve() for n in NAMES if n!=CORE),'Tool routing mismatch')
        save(STORE/'installed.json',dict(release='3.6.0',package=sha(HERE/'checksums.json'),installed=installed,
                         settings=settings,proof=proof,backup=str(backups) if moved else None))
    except BaseException:
        for n in reversed(updated):
            if (ROOT/n).exists():(ROOT/n).rename(staged/n)
        for n in reversed(moved):
            if (backups/n).exists() and not (ROOT/n).exists():(backups/n).rename(ROOT/n)
        raise
    if moved:log('  Upgrade backup:',backups)


def install_new(plan):
    STORE.mkdir(parents=True,exist_ok=True)
    need(shutil.disk_usage(STORE).free>2_500_000_000,'Allow at least 2.5 GB free for dependencies and temporary files.')
    package=sha(HERE/'checksums.json')
    token=package[:12]+'-'+str(sys.version_info.major)+str(sys.version_info.minor)
    runtime=STORE/('r-'+token)
    need(not link(runtime),'Unexpected runtime link')
    runtime.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='s-',dir=STORE) as tmp:
        stage=Path(tmp)
        for source,where in ((HERE/'skills',stage/'skills'),(RES/'toolkit',stage/'toolkit')):
            shutil.copytree(source,where,ignore=shutil.ignore_patterns('__pycache__','*.pyc','.DS_Store','desktop.ini','Thumbs.db'))
        log('[2/6] Checking original fonts, paper gallery and the ICML styles')
        for item in read(RES/'sources.json').values():extract_data(item,stage)
        log('[3/6] Installing pinned equation tools')
        mathjax(stage/'skills'/FIG/'scripts/mathjax')
        log('[4/6] Checking Python, Node and the headless browser')
        settings=configure_python(runtime)
        settings['browser']=browser_for(runtime,settings['python'])
        kit=runtime/'toolkit'
        if kit.exists():
            need(inventory(kit)==inventory(stage/'toolkit'),'Different toolkit in the new runtime. Files have been preserved.')
        else:(stage/'toolkit').rename(kit)
        settings.update(toolkit=str(kit),version='3.6.0')
        for n in (CORE,CNS,FIG):save(stage/'skills'/n/'runtime.json',settings)
        log('[5/6] Producing trial figures and checking gallery, equations, PDF, PPTX and manuscript checks')
        proof=test_install(stage/'skills',settings)
        log('[6/6] Installing the validated skills')
        publish(stage/'skills',plan,settings,proof)


def main():
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(errors='replace')
    flags=argparse.ArgumentParser(description=__doc__)
    g=flags.add_mutually_exclusive_group()
    g.add_argument('--check',action='store_true',help='Inspect the package and conflicts without changes')
    g.add_argument('--verify',action='store_true',help='Run the installed workflow self-test offline')
    args=flags.parse_args()
    log('[1/6] Checking package and existing skill versions')
    plan,registry=precheck()
    log('  Destination:',ROOT)
    for name,action in plan.items():log(' ',action,name)
    if args.check:
        log('Check OK. No files installed.')
        return
    if all(op=='keep' for op in plan.values()):
        log('Already installed. Rechecking figures and references.')
        test_install(ROOT,registry['settings'])
    else:
        need(not args.verify,'Not all five skills have been installed.')
        lock=STORE/'.setup-lock'
        STORE.mkdir(exist_ok=True,parents=True)
        with lock.open('a+b') as fp:
            if not lock.stat().st_size:fp.write(b'0');fp.flush()
            fp.seek(0)
            if WIN:
                import msvcrt
                msvcrt.locking(fp.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(fp,fcntl.LOCK_EX|fcntl.LOCK_NB)
            if prior_package(registry):
                replace_core_only(plan,registry)
            else:install_new(plan)
    log('READY. Astra Research 3.6.0. Open a new Codex chat, choose Persistent and type $astra-research plus your topic.')


if __name__=='__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt) as failure:
        print('\nSETUP NOT COMPLETED:',str(failure)[:1800],file=sys.stderr)
        print('Check the message above and README.md. Keep this folder and retry.',file=sys.stderr)
        sys.exit(2)
