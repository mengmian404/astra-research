"""Manuscript-only edits proposed by the research session and reviewed on the next scan."""
from __future__ import annotations

from difflib import unified_diff
from pathlib import Path

import extras
from journal import (add, changes, evidence, inside, load, put, require, sha, text, write_json)


def sources(p,draft):
    return {f:inside(p,f).read_bytes().decode('utf8',errors='replace') for f in draft if f.lower().endswith('.tex')}


def needs_build(p,prev,opts,draft):
    """Reusing a known old PDF after a change to typeset material requires a rebuild."""
    if not prev or not opts['pdf'] or not prev['options']['pdf']:
        return False
    pdf=opts['pdf']
    before=prev['draft']
    if draft[pdf]!=before[prev['options']['pdf']]:
        return False
    watched=('.tex','.bib','.bbl','.cls','.sty','.bst','.eps','.svg','.png','.jpg','.jpeg','.pdf')
    delta=[f for f in set(before)|set(draft) if f not in (pdf,prev['options']['pdf'])
           and f.lower().endswith(watched) and before.get(f)!=draft.get(f)]
    if not delta:
        return False
    stamp=inside(p,pdf).stat().st_mtime_ns
    return (stamp<=prev.get('pdf_stamp',0) or
            any(stamp<inside(p,f).stat().st_mtime_ns for f in delta if f in draft))


def track(p,rows,prev,out,info):
    current=sources(p,info['draft'])
    write_json(out/'source.json',current)
    if not prev:
        return {}
    recent=[r for r in rows if r['seq']>prev['seq']]
    review=next((r for r in recent if r['type']=='draft_review'),None)
    history={}
    if not review and prev.get('format') and not changes(p,prev['files']):
        older=load(inside(p,prev['inventory']))
        history.update(older.get('recheck',{}))
        info['draft_changed']=older.get('draft_changed',False)
        if older.get('diff'):
            info['diff']=older['diff']
    before=prev['draft']
    delta=sorted(f for f in set(before)|set(info['draft']) if before.get(f)!=info['draft'].get(f))
    info['draft_changed']=bool(delta) or info.get('draft_changed',False)
    src=Path(prev['inventory']).with_name('source.json').as_posix()
    old={}
    if src in prev['files'] and not changes(p,{src:prev['files'][src]}):
        old=load(inside(p,src))
    diff=[]
    notes={}
    applied={}
    for event in recent:
        if event['type']=='draft_edit':
            applied.update(event['after'])
            for edit in event['edits']:
                notes.setdefault(edit['point'],[]).append(edit['file']+' · '+edit['reason'])
    for key,items in notes.items():
        history[prev['id']+' / '+key]=' · '.join(dict.fromkeys(items))
    if review:
        for i,b in enumerate(dict.fromkeys(review['blockers']),1):
            if not any(' · '+key+' · ' in b for key in notes):
                history[prev['id']+' / '+str(i)]=b
    for fn in sorted(set(delta)|set(applied)):
        if fn==info['options']['pdf'] and len(delta)>1:
            continue
        if fn not in applied or applied[fn]!=info['draft'].get(fn):
            history[prev['id']+' / '+fn]='核对变更内容及受影响的主张、交叉引用与最终 PDF。'
        if fn in current or fn in old:
            diff.extend(unified_diff(old.get(fn,'').splitlines(),current.get(fn,'').splitlines(),
                                     prev['id']+'/'+fn,info['scan']+'/'+fn,lineterm=''))
    if diff:
        put(out/'changes.diff','\n'.join(diff)+'\n')
        info['diff']=(out/'changes.diff').relative_to(p).as_posix()
    return history


def amend(p,cfg,rows,scan,info,file):
    """Apply exact, nonoverlapping literals. Preserve line endings, UTF-8 BOM and a before image."""
    req=load(inside(p,file))
    require(isinstance(req,dict) and set(req)=={'scan','edits'} and req['scan']==scan['id'],'请按当前稿号改稿')
    edits=req['edits']
    require(isinstance(edits,list) and edits,'请给出具体修改')
    protected={name for r in rows for group in ('files','inputs','outputs','locked') for name in r.get(group,{})}
    original={}
    ranges={}
    for e in edits:
        require(isinstance(e,dict) and set(e)=={'file','old','new','reason','point'},'修改须给出文件、原句、新句、依据和核查位置')
        text(e['reason'],'修改原因')
        require(text(e['point'])==e['point'] and e['point'] in info['points'],'修改应关联本版核查位置')
        fn=text(e['file'],'TeX 路径')
        require(fn.startswith('paper/') and fn.lower().endswith('.tex') and fn in scan['draft']
                and fn not in protected,'仅可修改本版 paper/ 中未登记为证据的 TeX 源文件')
        path=inside(p,fn)
        require(path.relative_to(p).as_posix()==fn and path.stat().st_nlink==1,'拒绝别名或链接')
        if fn not in original:
            original[fn]=path.read_bytes().decode('utf8')
        s=original[fn]
        old,new=e['old'],e['new']
        require(isinstance(old,str) and old.strip() and isinstance(new,str) and '\0' not in new and old!=new,
                '须提供实际改动。删句可将新句设为空字符串')
        if '\r\n' not in s or '\n' not in s.replace('\r\n',''):
            eol='\r\n' if '\r\n' in s else '\n'
            old,new=(part.replace('\r\n','\n').replace('\n',eol) for part in (old,new))
        start=s.find(old)
        require(start>=0 and s.find(old,start+1)<0,'原句不在本版或位置不唯一，补充上下文 · '+fn)
        ranges.setdefault(fn,[]).append((start,start+len(old),new))
    after={}
    for fn,s in original.items():
        limit=len(s)
        for start,end,new in sorted(ranges[fn],reverse=True):
            require(end<=limit,'修改范围重叠 · '+fn)
            s=s[:start]+new+s[end:]
            limit=start
        require(s.lstrip('\ufeff').strip() and s!=original[fn],'拒绝清空文件或无变化的改稿')
        after[fn]=s
    out=extras.output(p,'review/edit')
    backup=out/'before.json'
    write_json(backup,original)
    write_json(out/'edits.json',req)
    artifacts=evidence(p,[f.relative_to(p).as_posix() for f in [backup,out/'edits.json']])
    written={}
    try:
        for fn,s in after.items():
            path=inside(p,fn)
            require(sha(path)==scan['draft'][fn],'稿件在改稿期间发生变化')
            put(path,s)
            written[fn]=sha(path)
        add(p,cfg,rows,dict(type='draft_edit',scan=scan['id'],files=artifacts,after=written,
            edits=[{k:e[k] for k in ('file','point','reason')} for e in edits],
            text=scan['id']+' · 已改稿，重编后复核'))
    except Exception:
        for fn,h in written.items():
            if sha(inside(p,fn))==h:
                put(inside(p,fn),original[fn])
        raise
    return dict(edited=list(after),backup=backup.relative_to(p).as_posix(),author_approved=False)
