"""Evidence checks for local research. No networking, model calls or extra experiments."""
from __future__ import annotations
import csv
import json
import math
import re
import statistics
import assurance
import unicodedata
from decimal import Decimal, localcontext
from pathlib import Path

from journal import (changes, evidence, inside, live, load, obj_hash, require, text)

IDS=('sample_id','example_id','record_id','item_id','id')
FORMATS={'.csv','.tsv','.jsonl','.ndjson','.json'}


def table(f):
    if f.suffix.lower() not in FORMATS:
        return
    with f.open(encoding='utf-8-sig',newline='') as src:
        ext=f.suffix.lower()
        if ext in ('.csv','.tsv'):
            reader=csv.DictReader(src,delimiter='\t' if ext=='.tsv' else ',')
            fields=reader.fieldnames or []
            if not fields:
                return
            if len(set(fields))!=len(fields):
                return
            for row in reader:
                if None in row or None in row.values():
                    raise ValueError('数据列数不符，请检查划分清单')
                yield row
        elif ext=='.json':
            data=json.load(src)
            if isinstance(data,list):
                yield from data
        else:
            for line in src:
                if line.strip():
                    yield json.loads(line)


def identity(value):
    require(type(value) in (str,int,float) and str(value).strip(),'样本或来源组标识为空或类型无效')
    return unicodedata.normalize('NFKC',str(value).strip())


def identities(p,names,keys,*,strict=False,near=None):
    contents=set();lineages=set();missing=0
    ids,groups,rows=set(),set(),set()
    covered=[];opaque=[];duplicates=0
    for name in sorted(set(names)):
        f=inside(p,name)
        if f.suffix.lower() not in FORMATS:
            opaque.append(name)
            continue
        seen=0;tagged=0
        try:
            for row in table(f):
                if not isinstance(row,dict) or not row:
                    require(not strict,'索引每行应提供非空对象 · '+name)
                    continue
                seen+=1
                normalized={key.strip().casefold():v for key,v in row.items()}
                require(len(normalized)==len(row),'规范化后出现重复列 · '+name)
                row=normalized
                # Align simple rows across formats. Never persist identifiers, labels or sample text.
                if len(row)>1:
                    rows.add(obj_hash({k:str(v).strip() for k,v in row.items()}))
                if near is not None:
                    sig=assurance.signature(row,keys,strict,near)
                    if sig:contents.add(sig)
                    else:missing+=1
                    src=keys.get('lineage')
                    if src and src in row:lineages.add(obj_hash(identity(row[src])))
                key=keys.get('id') or next((s for s in IDS if s in row),None)
                if key and key in row:
                    ident=obj_hash(identity(row[key]))
                    duplicates+=int(ident in ids)
                    ids.add(ident)
                    tagged+=1
                group=keys.get('group')
                if group and group in row:
                    groups.add(obj_hash(identity(row[group])))
                elif group and strict:
                    raise ValueError('样本清单缺少分组列 '+group)
        except (UnicodeError,csv.Error,json.JSONDecodeError) as exc:
            if strict:
                raise ValueError('无法读取划分清单，请提供规范的 UTF-8 样本索引') from exc
            opaque.append(name)
            continue
        if seen and tagged==seen:
            covered.append(name)
        else:
            opaque.append(name)
            require(not strict,'划分清单需要完整的样本 ID 列 · '+name)
    meta=dict(indexed=covered,unindexed=opaque,samples=len(ids),groups=len(groups),repeated_ids=duplicates)
    if near is not None:
        meta.update(content_units=len(contents),missing_content=missing,original_sources=len(lineages))
        return (ids,groups,rows,contents,lineages),meta
    return (ids,groups,rows),meta


def split_check(p,rows,names,keys=None,*,full=False,reverse=False,enhanced=False):
    """Compare sealed identities with development and other reserved inputs, in either order."""
    if keys is None:keys={}
    keys=assurance.split_keys(keys)
    prior={}
    if reverse:
        for e in rows:
            if e['type']=='freeze' and (e.get('split') or {}).get('keys',{})==keys:
                prior.update({k:h for k,h in e['locked'].items() if h in e['data_hashes']})
    else:
        # A plan may be amended before first use. Do not treat an unused plan as a new observation.
        used={r['plan'] for r in rows if r['type']=='run_start' and r['phase']=='confirm'}
        for e in rows:
            if e['type']=='freeze' and e['id'] in used:
                prior.update({k:h for k,h in e['locked'].items() if h in e['data_hashes']})
            elif e['type']=='run_start' and e['phase'] in ('baseline','explore','check'):
                prior.update({k:h for k,h in e['inputs'].items() if not k.startswith('runs/')})
    if reverse and not prior:
        return {}
    require(not changes(p,prior),'既往数据发生变化，先恢复材料再查重')
    left,right=({},{}) if enhanced else (None,None)
    current,info=identities(p,names,keys,strict=full,near=left)
    past,other=identities(p,prior,keys,near=right)
    overlaps={k:len(a&b) for k,a,b in zip(('sample_id','group','row','content','lineage'),current,past)}
    if enhanced:
        info['near']=assurance.candidates(left,right)
        info['coverage']='partial' if (info['missing_content'] or other['missing_content'] or
            other['unindexed'] or not current[3] or not past[3]) else 'indexed'
    require(not any(overlaps.values()),'确认样本、分组或逐行内容重合 · '+str(overlaps))
    info.update(against=other,overlap=overlaps,keys=keys)
    if full:
        require(not info['unindexed'],'确认输入需有完整的样本索引，脚本、配置等文件另列 dependencies')
        require(info['samples'] and other['samples'],'要求实测的独立划分须登记开发和确认样本索引')
        require(not keys.get('group') or other['groups'],'缺少开发来源组，无法核验组间独立性')
        require(not info['repeated_ids'],'确认样本 ID 重复，逐单位去重或使用唯一复合 ID')
    return info


def finite(v,label,*,positive=False):
    require(type(v) in (int,float) and math.isfinite(v) and (v>0 if positive else v>=0),label+' 数值无效')
    return v


def field(value,keys):
    require(isinstance(keys,list),'指标路径使用数组')
    for key in keys:
        if isinstance(value,list):
            require(type(key) is int and 0<=key<len(value),'指标下标越界')
        else:
            require(isinstance(value,dict) and isinstance(key,str) and key in value,'指标键不存在')
        value=value[key]
    require(type(value) in (int,float) and math.isfinite(value),'指标须为有限数值')
    return value


def metric_spec(m):
    require(isinstance(m,dict) and {'keys','check_keys','unit'}<=set(m)<=
            {'keys','check_keys','unit','atol','rtol'},'声明指标键、复算键、单位及可选的绝对和相对误差')
    text(m['unit'],'unit',100)
    for k in ('keys','check_keys'):
        require(isinstance(m[k],list) and all(isinstance(s,str) or type(s) is int and s>=0 for s in m[k]),k+' 格式无效')
    for k in ('atol','rtol'):
        finite(m.get(k,0),k)
    require(m.get('rtol',0)<1,'请使用相对误差小数')


def close(a,b,spec):
    with localcontext() as ctx:
        ctx.prec=80
        x,y=Decimal(str(a)),Decimal(str(b))
        return abs(x-y)<=Decimal(str(spec.get('atol',0)))+abs(x)*Decimal(str(spec.get('rtol',0)))


def raw_path(rows,r):
    s=next(e for e in rows if e['type']=='run_start' and e['id']==r['id'])
    return 'runs/'+r['id']+'/'+s['output']


def run_data(p,rows,r):
    file=raw_path(rows,r)
    require(file in r['outputs'] and not changes(p,r['outputs']),'原始输出变动或未登记')
    return load(inside(p,file))


def assess(p,cfg,rows,plan,focus):
    """Check calibrated controls, logged search effort, and precision before confirmation."""
    audit=plan.get('audit')
    if audit is None and not cfg.get('paper_workflow'):
        return None
    required={'source','delta','alternative','controls','baseline','method','scope','precision','metrics'}
    require(isinstance(audit,dict) and set(audit)==required,'论文项目冻结前请按 references/quality.md 填写 audit')
    require(any(e['type']=='source' and e['id']==audit['source'] and e['depth'] in ('full','primary')
                for e in live(rows)),'查新需一手资料或可定位的最近邻全文')
    for k in ('delta','alternative'):text(audit[k],k)
    runs={r['id']:r for r in rows if r['type']=='run' and r.get('focus_id')==focus and r['status']=='ok'}
    starts={r['id']:r for r in rows if r['type']=='run_start'}
    def get(key):
        r=runs.get(key)
        require(r and r['phase'] in ('baseline','explore'),'需本题已执行的开发实验 · '+str(key))
        require(not changes(p,starts[key]['inputs']),'开发证据已改变')
        return r,run_data(p,rows,r)
    controls=audit['controls']
    require(isinstance(controls,dict) and set(controls)=={'run','known','broken'},'应提供评测器已知答案和失效对照')
    cr,probe=get(controls['run'])
    from journal import sha
    require(starts[cr['id']]['script_hash']==sha(inside(p,plan['evaluator'])),'须用同一评价入口做自检')
    for test in ('known','broken'):
        wanted=controls[test]
        require(type(wanted) in (int,float) and math.isfinite(wanted)
                and field(probe,['controls',test])==wanted,'评测器自检不符 · '+test)
    require(controls['known']!=controls['broken'],'失效对照须能区分好坏')
    br,bdata=get(audit['baseline'])
    mr,mdata=get(audit['method'])
    require(br['phase']=='baseline' and len({br['id'],mr['id'],cr['id']})==3,'需分别登记自检、强基线与方法测量')
    settings=[]
    for data in (bdata,mdata):
        e=data.get('comparison') if isinstance(data,dict) else None
        require(isinstance(e,dict) and type(e.get('trials')) is int and e['trials']>0
                and isinstance(e.get('conditions'),dict) and e['conditions'],'两边结果需给出实际调参次数和条件')
        for k in ('data','metric','budget'):text(e['conditions'].get(k),k)
        settings.append(e)
    b,m=settings
    require(audit['scope'] in ('matched','separate'),'选择 matched 或 separate')
    keys=assurance.split_keys(plan.get('split_keys'))
    indexes=[]
    for measure in (br,mr):
        files=starts[measure['id']]['inputs']
        idx,meta=identities(p,files,keys,strict=True)
        require(idx[0] and not meta['repeated_ids'],'基线和方法均需登记无重复的开发样本清单')
        indexes.append(idx)
    same=(b['conditions']==m['conditions'] and indexes[0]==indexes[1]
          and (bool(cfg.get('checks_version')) or b['trials']==m['trials']))
    if audit['scope']=='matched':
        require(same,'双方样本、条件或调参次数不同，先补齐公平对照或用 separate 分开报告')
    stats=audit['precision']
    require(isinstance(stats,dict) and stats.get('kind') in ('finite','paired','descriptive'),'precision 选 finite、paired 或 descriptive')
    text(stats.get('basis'),'精度依据')
    precision=dict(kind=stats['kind'],basis=stats['basis'])
    if stats['kind']=='paired':
        sd=finite(stats.get('dev_sd'),'开发集配对差标准差',positive=True)
        effect=finite(stats.get('effect'),'最小实际差异',positive=True)
        n=stats.get('n')
        require(type(n) is int and n>=2,'需要独立对数 n')
        half=1.96*sd/math.sqrt(n)
        required_n=math.ceil((1.96*sd/effect)**2)
        precision.update(planned_pairs=n,approx_half_width=half,minimum_for_precision=max(2,required_n),effect=effect)
        require(half<=effect,'预计区间半宽超过目标，按开发方差粗估至少需 '+str(required_n)+' 对，或改做 descriptive')
    metrics=audit['metrics']
    require(isinstance(metrics,list) and metrics,'请预先登记主要指标')
    for spec in metrics:metric_spec(spec)
    require(len({tuple(s['keys']) for s in metrics})==len(metrics),'主指标路径重复')
    extra={}
    if cfg.get('checks_version'):
        ledger=assurance.effort(p,rows,focus,audit)
        one,two=ledger['trials']
        same=same and not ledger['unknown'] and one==two
        if audit['scope']=='matched':
            require(same,'完整搜索历史不等或缺记录 · '+str(ledger['trials'])+' · 未知 '+str(ledger['unknown'])+
                    '。补齐开发对照后重查，无法匹配则 separate 收窄结论')
        extra.update(effort=ledger,items=assurance.item_rule(plan))
    return dict(source=audit['source'],delta=audit['delta'],alternative=audit['alternative'],
                controls=controls,baseline=br['id'],method=mr['id'],scope=audit['scope'],
                search_trials=extra['effort']['trials'] if extra else [b['trials'],m['trials']],
                matched=same,precision=precision,metrics=metrics,**extra)


def implicit(a,b):
    # For earlier plans, only unambiguous shared scalar keys or single measurements.
    def numbers(v):
        if not isinstance(v,dict):return []
        return [k for k,x in v.items() if type(x) in (int,float) and k not in ('seed','seconds','elapsed','timestamp')]
    x,y=numbers(a),numbers(b)
    shared=[(i,i) for i in x if i in y]
    if not shared and len(x)==len(y)==1:shared=[(x[0],y[0])]
    if not shared and len(x)==1 and isinstance(b,dict) and len(b)==1:
        k=next(iter(b))
        if isinstance(b[k],list) and len(b[k])==1:
            return [dict(keys=[x[0]],check_keys=[k,0],unit='待核实')]
    return [dict(keys=[i],check_keys=[j],unit='待核实') for i,j in shared]


def reconcile(p,rows,start,result,focus):
    """Record agreement separately from the process exit status. Never bless a replay."""
    branch=[r for r in rows if r.get('focus_id')==focus and r['type']=='run' and r['phase']=='confirm' and r['status']=='ok']
    if not branch:
        return dict(status='unlinked',reason='没有可用确认运行')
    co=branch[-1]
    if start['plan']:
        co=next((r for r in reversed(branch) if r['plan']==start['plan']),co)
    ref=next(r for r in rows if r['type']=='run_start' and r['id']==co['id'])
    raw=raw_path(rows,co)
    pair=dict(confirm=co['id'],plan=co['plan'])
    if ref['script_hash']==start['script_hash']:
        return dict(**pair,status='replay',reason='入口相同，仅计为复跑')
    if raw not in start['inputs'] or start['plan'] not in (None,co['plan']):
        return dict(**pair,status='unlinked',reason='须用 --input 登记对应确认输出 '+raw)
    try:
        plan=next(r for r in rows if r['type']=='freeze' and r['id']==co['plan'])
        a,b=run_data(p,rows,co),load(result)
        rules=plan.get('audit') or {}
        specs=rules.get('metrics') or implicit(a,b)
        require(specs,'无法自动识别指标，需检查原始文件和预先指定的指标路径')
        details=[]
        for m in specs:
            av=field(a,m['keys']);bv=field(b,m['check_keys'])
            details.append(dict(**m,confirmed=av,recounted=bv,matched=close(av,bv,m)))
        status='match' if all(x['matched'] for x in details) else 'mismatch'
        result=dict(**pair,status=status,metrics=details,predeclared=bool(rules))
        if 'items' in rules:
            result['aggregate']=status
            try:
                result['items']=assurance.paired(p,plan,a,b)
            except (ValueError,TypeError,OSError,OverflowError,KeyError) as exc:
                result['items']=dict(status='unverified',reason=str(exc)[:350])
            if status=='match':result['status']=result['items']['status']
        return result
    except (ValueError,TypeError,OSError,OverflowError,KeyError) as exc:
        return dict(**pair,status='unverified',reason=str(exc)[:350])


def last_agreement(branch,co):
    checks=[r for r in branch if r['type']=='run' and r['phase']=='check' and r['seq']>co['seq']
            and r.get('plan') in (None,co['plan'])]
    if not checks:return None
    for r in reversed(checks):
        a=r.get('agreement',{})
        if a.get('status')=='replay' and r['status']=='ok':continue
        return dict(run=r['id'],status=a.get('status','legacy') if r['status']=='ok' else 'failed',
                    confirm=a.get('confirm'),**{k:a[k] for k in ('items','aggregate') if k in a})
    return dict(run=checks[-1]['id'],status='replay')


def planning(cfg,rows,tm,budget):
    from collections import Counter
    by_phase={}
    for e in rows:
        if e['type']=='run':
            by_phase.setdefault(e['phase'],[]).append(e['seconds'])
    med={k:round(statistics.median(v[-5:]),3) for k,v in by_phase.items()}
    previous=[r for r in rows if r['type']=='verdict' and r['outcome'] in ('drop','park','finish')]
    stalled=len(previous)>=3 and all(r['outcome']!='finish' for r in previous[-3:])
    left=budget['limit']['runs']-budget['used']['runs']
    dev=med.get('explore') or med.get('baseline')
    costs=[med[k] for k in ('confirm','check') if k in med]
    estimate=round(sum(costs),3) if len(costs)==2 else None
    remain=max(0,budget['limit']['seconds']-budget['used']['seconds'])
    pool=max(0,remain-max(budget['limit']['seconds']/3,estimate or 0))
    if tm['explore_seconds_left'] is not None:
        pool=min(pool,tm['explore_seconds_left'])
    hints=[]
    if stalled:hints.append('连续三次淘汰或暂存。先区分设备故障、证据不足和假设失效，再从反例或新来源换方向。')
    if dev and pool<dev:hints.append('剩余开发时间短于近期一次小试，优先便宜的反证或收尾。')
    if estimate and estimate>remain:hints.append('预计确认与复算已超过剩余执行秒数，不再扩大实验。')
    return dict(recent_median_seconds=med,projected_confirmation_pair_seconds=estimate,
                estimated_pilots=min(max(0,left-(3 if cfg.get('checks_version') else 2)),max(0,budget['limit']['rounds']-budget['used']['rounds']),
                                     int(pool/dev)) if dev else None,
                failure_counts=dict(Counter(r['status'] for r in rows if r['type']=='run' and r['status']!='ok')),
                recent_decisions=[dict(idea=r['idea'],outcome=r['outcome'],reason=r['reason']) for r in previous[-3:]],
                suggestions=hints)
