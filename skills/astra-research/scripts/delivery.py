"""Rebuild the submitted tables from a reviewed, hash-pinned local archive.

No package is executed merely because it is attached or named inside a manuscript.
A sender-reviewed specification is passed explicitly at preflight. A refreshed
scan may reuse a matching receipt but cannot authorize a new executable.
"""
from __future__ import annotations

import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import assurance
import quality
import runtime_check
from extras import output
from journal import (add, changes, evidence, inside, limits, load, obj_hash,
                     require, sha, text, write_json)
from protocol import allowed_seconds


def extract(file,root):
    size=0
    seen=set()
    with zipfile.ZipFile(file) as archive:
        require(0<len(archive.infolist())<=10000,'空包或文件数量超限')
        for info in archive.infolist():
            name=info.filename
            parts=name.rstrip('/').split('/')
            mode=info.external_attr>>16
            require(not info.flag_bits&1 and stat.S_IFMT(mode) in (0,stat.S_IFREG,stat.S_IFDIR)
                    and not any(part in ('','.','..') or part.endswith((' ','.')) or
                    re.fullmatch(r'(aux|con|prn|nul|com[1-9]|lpt[1-9])(?:\..*)?',part,re.I)
                    for part in parts) and not re.search(r'[:\\\x00-\x1f]',name),
                    '压缩包路径、链接、加密或设备文件不适用')
            key=name.rstrip('/').casefold()
            require(key not in seen,'压缩包重名')
            seen.add(key)
            dest=inside(root,name,exists=False)
            size+=info.file_size
            require(size<=2*1024**3,'解压后超过 2 GiB，改用受控环境单独核查')
            if info.is_dir():
                dest.mkdir(parents=True,exist_ok=True)
                continue
            dest.parent.mkdir(parents=True,exist_ok=True)
            with archive.open(info) as src,dest.open('xb') as dst:
                shutil.copyfileobj(src,dst,1024**2)
    return {f.relative_to(root).as_posix():sha(f) for f in root.rglob('*') if f.is_file()}


def parse(p,file):
    spec=load(inside(p,file))
    require(isinstance(spec,dict) and set(spec)=={'archive','sha256','entry','level','timeout','steps'},
            '提供已审阅的 archive、sha256、entry、level、timeout 和 steps')
    require(spec['level'] in ('demo','recount','rebuild'),'复现层级选 demo、recount 或 rebuild')
    require(text(spec['entry'],'entry').endswith('.py') and text(spec['archive'],'archive').lower().endswith('.zip'),
            '复现入口应是最终 ZIP 中已审阅的 Python 文件')
    require(re.fullmatch('[0-9a-f]{64}',text(spec['sha256'],'sha256')),'须锁定已审阅的 ZIP 摘要')
    text(spec['steps'],'实际起点、必需步骤和训练范围')
    quality.finite(spec['timeout'],'复现上限秒数',positive=True)
    return spec


def targets(rows,info):
    tests=[]
    for focus in info['selected']:
        co=next((r for r in reversed(rows) if r['type']=='run' and r.get('focus_id')==focus
                and r['phase']=='confirm' and r['status']=='ok'),None)
        require(co,'当前分支缺少确认结果')
        plan=next(r for r in rows if r['type']=='freeze' and r['id']==co['plan'])
        require(plan.get('audit',{}).get('items'),'未登记逐例核查要求')
        tests.append((co,plan))
    require(tests,'没有可复现的主表')
    return tests


def verify(p,rows,tests,level,actual,used,trace):
    require(not trace['denied'],'复现进程尝试访问未授权路径或服务')
    if level=='demo':return []
    comparisons=[]
    for co,plan in tests:
        name=plan['id']
        require(isinstance(actual,dict) and name in actual,'复现结果应按冻结编号提供输出 · '+name)
        source=quality.run_data(p,rows,co)
        got=actual[name]
        hashes=set(used.values())
        raw_hash=co['outputs'][quality.raw_path(rows,co)]
        if level=='rebuild':
            missing=[k for k,v in plan['locked'].items() if v not in hashes]
            require(not missing,'没有从包内读取冻结输入、依赖或入口 · '+str(missing[:12]))
            executed={used.get(k) for k in trace['executed']}
            require(plan['locked'][plan['evaluator']] in executed,'只读了评价脚本，没有执行冻结入口')
            require(raw_hash not in hashes,'读取既有预测结果只能计为复算')
            runtime_check.check(dict(trace,digests=used),used,plan['audit']['runtime'],got)
        else:
            require(raw_hash in hashes,'未读到实际确认输出')
        detail=assurance.paired(p,plan,source,got)
        require(detail['status']=='match','逐例结果与确认不符 · '+str(detail))
        for metric in plan['audit']['metrics']:
            a=quality.field(source,metric['keys'])
            b=quality.field(got,metric['keys'])
            require(quality.close(a,b,metric),name+' 主表数值与确认不符 · '+str(metric['keys']))
            comparisons.append(dict(plan=name,confirm=co['id'],keys=metric['keys'],unit=metric['unit'],
                    expected=a,actual=b,delta=b-a,atol=metric.get('atol',0),rtol=metric.get('rtol',0),
                    items=detail['count']))
    return comparisons


def trial(p,rows,archive,spec,tests,out,until):
    with tempfile.TemporaryDirectory(prefix='astra-review-') as wd:
        base=Path(wd).resolve()
        root=base/'unpacked'
        root.mkdir()
        locked=extract(archive,root)
        require(sha(archive)==spec['sha256'],'解压时附件已变化')
        code=inside(root,spec['entry'])
        work=base/'output'
        work.mkdir()
        result=work/'result.json'
        # No project directory, inherited API keys, PATH search, inherited user site or pip installs.
        env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','LANG','LC_ALL')}
        env.update(ASTRA_RESULT=str(result),ASTRA_RUN_DIR=str(work),TEMP=str(work),TMP=str(work),
                   TMPDIR=str(work),USERPROFILE=str(work),HOME=str(work),PYTHONUTF8='1')
        cmd=runtime_check.command(work,'package',locked,code,[])
        timeout=until-time.monotonic()
        require(timeout>.05,'解压后已无复现时间')
        with (out/'stdout.txt').open('wb') as stdout,(out/'stderr.txt').open('wb') as stderr:
            step=subprocess.run(cmd,cwd=root,env=env,shell=False,stdin=subprocess.DEVNULL,
                       stdout=stdout,stderr=stderr,timeout=timeout,check=False)
        trace=runtime_check.collect(root,work)
        write_json(out/'reads.json',trace)
        require(step.returncode==0,'入口失败，检查本次 stderr.txt 和 reads.json')
        require(not changes(root,locked), '运行期间包内输入变化')
        used=trace['digests']
        require(used and all(locked.get(k)==v for k,v in used.items()),'使用了非包内原始材料')
        data=load(inside(work,'result.json'))
        require(data and isinstance(data,dict),'入口未生成 JSON 结果')
        return verify(p,rows,tests,spec['level'],data,used,trace)


def run(p,cfg,rows,info,file,execute):
    """Only preflight --reproduce explicitly selects the reviewed recipe. Reuse the exact same successful run."""
    spec=parse(p,file)
    archive=inside(p,spec['archive'])
    digest=sha(archive)
    require(digest==spec['sha256'] and info['draft'].get(spec['archive'])==digest,
            '附件与已审阅的摘要不符，修正后复核再用 preflight --reproduce')
    tests=targets(rows,info)
    key=obj_hash([spec,[co['digest'] for co,_ in tests],sys.version,sys.executable,platform.platform()])
    prior=next((r for r in reversed(rows) if r['type']=='package_end' and r.get('key')==key),None)
    if prior and prior['status']=='ok' and not changes(p,prior['files']):
        return dict(prior['receipt'],reused=True)
    require(execute,'请检查最终附件和入口后，执行 preflight --reproduce 并指定本地复现说明')
    budget=limits(cfg,rows)
    require(not budget['pending'] and budget['used']['runs']<budget['limit']['runs'],'无复跑额度或存在未结束的运行')
    timeout=min(spec['timeout'],allowed_seconds(cfg,rows,'check'),budget['limit']['seconds']-budget['used']['seconds'])
    require(timeout>.05,'复跑时间不足')
    out=output(p,'review/rebuild')
    rid='Z%03d'%(1+sum(r['type']=='package_start' for r in rows))
    receipt=dict(id=rid,archive=spec['archive'],sha256=digest,entry=spec['entry'],steps=spec['steps'],
                 level=spec['level'],reused=False,python=sys.version.split()[0],platform=platform.platform(),
                 folder=out.relative_to(p).as_posix(),scope='clean extraction, host interpreter, Python audit hook')
    add(p,cfg,rows,dict(type='package_start',id=rid,key=key,phase='package',timeout=timeout,text=spec['archive']))
    start=time.monotonic()
    try:
        receipt['comparisons']=trial(p,rows,archive,spec,tests,out,start+timeout)
        require(sha(archive)==digest and not changes(p,info['draft']),'复跑期间稿件或附件发生变化')
        require(time.monotonic()-start<=timeout,'复现时间耗尽')
        receipt['status']='ok'
    except (ValueError,TypeError,KeyError,OSError,RuntimeError,OverflowError,zipfile.BadZipFile,
            subprocess.TimeoutExpired,EOFError,KeyboardInterrupt) as exc:
        receipt.update(status='blocked',reason=(str(exc) or type(exc).__name__)[:500])
    elapsed=round(time.monotonic()-start,4)
    receipt['seconds']=elapsed
    write_json(out/'receipt.json',receipt)
    files=evidence(p,[f.relative_to(p).as_posix() for f in out.iterdir() if f.is_file() and f.stat().st_size])
    add(p,cfg,rows,dict(type='package_end',id=rid,key=key,status=receipt['status'],
                        seconds=elapsed,receipt=receipt,files=files,text=receipt['folder']))
    return receipt


def integrate(p,cfg,rows,info,execute):
    if not cfg.get('checks_version') or info['options']['kind']!='empirical':return
    file=info['options'].get('reproduce')
    info['experimental']=[]
    for co in info['runs'].values():
        if co['phase']!='confirm' or co['status']!='ok':continue
        plan=next(r for r in rows if r['type']=='freeze' and r['id']==co['plan'])
        rule=plan['audit']
        info['experimental'].append(dict(plan=plan['id'],question=rule['direction']['original'],
            remaining=rule['direction']['remaining'],probe=rule['direction']['probe'],scope=rule['scope'],
            trials=rule['search_trials'],unknown=rule['effort']['unknown'],runtime=co['trace']['resolved'],
            visibility=co['trace']['visibility'],content=plan['split']['coverage'],near=plan['split']['near']['count']))
    if not file:
        info['blockers'].append('缺少最终匿名包复现，核实脚本后用 preflight --reproduce，不能仅凭书面意见通过')
        return
    if info['blockers']:
        info['blockers'].append('先修复现有证据或稿件缺口，暂不消耗复跑额度')
        return
    try:
        receipt=run(p,cfg,rows,info,file,execute)
        info['package_test']=receipt
        if receipt['status']!='ok':
            info['blockers'].append('附件复现失败 · '+receipt['reason']+' · '+receipt['folder'])
        elif receipt['level']!='rebuild':
            info['blockers'].append('目前只完成'+('入口检查' if receipt['level']=='demo' else '随包预测复算')+'，还缺主表重跑')
    except (ValueError,OSError,KeyError,TypeError) as exc:
        info['blockers'].append('附件复现未核实 · '+str(exc)[:350])


def report(info,clean):
    lines=[]
    if info.get('experimental'):
        lines+=['','## 本版实验依据','']
        for x in info['experimental']:
            lines+=['- '+clean(f"{x['plan']} · {x['question']} → {x['remaining']}"),
                    '  - '+clean('最小反证　'+str(x['probe'])),
                    '  - '+clean(f"基线与方法搜索次数 {x['trials']} · {x['scope']} · 未核实 {x['unknown']}"),
                    '  - '+clean(f"生效配置 {x['runtime']} · {x['visibility']} · 内容覆盖 {x['content']} · 近重复候选 {x['near']}")]
    receipt=info.get('package_test')
    if receipt:
        level={'demo':'入口示例','recount':'随包预测复算','rebuild':'从包内材料重跑主表'}[receipt['level']]
        lines+=['','## 匿名附件复现','',clean(receipt['archive']+' · '+receipt['sha256']),
                '',level+' · '+('已执行' if receipt['status']=='ok' else '未通过'),
                '',clean(receipt['level']+' · '+receipt['status']+' · '+receipt['steps']),
                '',clean('复用同包记录' if receipt['reused'] else '本次解压运行')+' · '+clean(receipt['folder']),
                '','使用本机解释器，在新目录检查 Python 可见读取。原生库、外部训练过程与论文解释另据日志核实。']
        for item in receipt.get('comparisons',[]):
            lines+=['- '+clean(f"{item['plan']} · {item['keys']} · 确认 {item['expected']} · 重跑 {item['actual']} · 差 {item['delta']} · 逐例 {item['items']} 项")]
    return lines
