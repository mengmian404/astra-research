"""Child only. Trace Python-visible files in reviewed local code. This is not an OS sandbox."""
from __future__ import annotations

import json
import os
from pathlib import Path
import runpy
import sys


def main():
    spec=Path(sys.argv[1]).resolve()
    report=spec.with_name('observed.json')
    settings=json.loads(spec.read_text(encoding='utf8'))
    root=Path.cwd().resolve()
    code=Path(sys.argv[2]).resolve()
    sys.argv=sys.argv[2:]
    sys.path.insert(0,str(code.parent))
    mode=settings['mode']
    allowed={os.path.normcase(str((root/k).resolve())) for k in settings['allowed']}
    folder=Path(os.environ['ASTRA_RUN_DIR']).resolve()
    python=tuple(Path(x).resolve() for x in {sys.base_prefix,sys.prefix})
    seen=set(); denials=[]; outside=set(); executed=set()
    busy=False

    def deny(reason):
        if len(denials)<10:denials.append(reason)
        raise PermissionError(reason)

    def audit(event,args):
        nonlocal busy
        if busy:return
        if mode=='package' and event in ('subprocess.Popen','os.system','socket.connect','socket.getaddrinfo',
                                        'os.exec','os.posix_spawn','os.startfile','os.spawn'):
            deny('unavailable in package check: '+event)
        if event=='exec':
            loc=getattr(args[0],'co_filename','')
            if loc and not loc.startswith('<'):
                busy=True
                try:
                    f=Path(loc).resolve()
                    if f.is_relative_to(root) and f.is_file():
                        executed.add(f.relative_to(root).as_posix())
                finally:busy=False
            return
        if event!='open' or isinstance(args[0],int):return
        busy=True
        try:
            filename=Path(os.fsdecode(args[0])).resolve()
            flags=args[2]
            writing=isinstance(flags,int) and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC)
            if filename==report or filename==spec:deny('protected trace record')
            if filename.is_relative_to(folder):return
            if filename.is_relative_to(root):
                rel=filename.relative_to(root).as_posix()
                if writing:
                    if mode=='confirm' or (mode=='package' and os.path.normcase(str(filename)) in allowed):
                        deny('input writes forbidden: '+rel)
                    return
                if not filename.is_file():return
                if mode=='confirm' and os.path.normcase(str(filename)) not in allowed:
                    deny('undeclared read: '+rel)
                if len(seen)>=10000 and rel not in seen:deny('too many inputs')
                seen.add(rel)
            elif any(filename.is_relative_to(prefix) for prefix in python) and not writing:
                return
            elif os.path.normcase(str(filename))==os.path.normcase(os.devnull):
                return
            elif mode=='package':
                deny('read or write outside extracted package')
            elif filename.is_file() and not writing:
                outside.add(str(filename))
        finally:busy=False

    sys.addaudithook(audit)
    try:
        runpy.run_path(str(code),run_name='__main__')
    finally:
        busy=True
        modules=[]
        for mod in list(sys.modules.values()):
            loc=getattr(mod,'__file__',None)
            if not isinstance(loc,str) or not loc:continue
            path=Path(loc).resolve()
            if path.is_relative_to(root) and path.is_file():
                rel=path.relative_to(root).as_posix()
                modules.append(rel)
                seen.add(rel)
        report.write_text(json.dumps(dict(reads=sorted(seen),local_modules=sorted(set(modules)),
                    executed=sorted(executed),denied=denials,outside_files=len(outside)),ensure_ascii=False),encoding='utf8')


if __name__=='__main__':
    main()
