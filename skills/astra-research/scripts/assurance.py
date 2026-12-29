"""Observable experimental units, selection history and split identity. No model calls."""
from __future__ import annotations

import math
import zlib
from collections import Counter, defaultdict
from journal import changes, inside, load, normalized, obj_hash, require, text

# Only inputs or stable lineage identify a sample. Never treat an answer class as content.
INPUTS = ('query','question','prompt','text','sentence','passage','context','source_text',
          'input','content','document','image_sha256','source_sha256','original_id','parent_id')
LABELS = {'target','label','answer','prediction','pred','hit','score','weight','base','candidate','output'}
IDS = {'sample_id','example_id','record_id','item_id','id'}


def split_keys(spec):
    spec = spec or {}
    require(isinstance(spec,dict) and set(spec)<={'id','group','content','lineage'},
            'split_keys 使用 id、group、content 和 lineage')
    keys = {k:text(v,k,128).strip().casefold() for k,v in spec.items() if k!='content'}
    if 'content' in spec:
        cols=spec['content']
        require(isinstance(cols,list) and 0<len(cols)<=32,'content 指定共同的稳定输入列数组')
        cols=[text(k,'content',128).casefold() for k in cols]
        require(len(set(cols))==len(cols) and not set(cols)&(IDS|LABELS|set(keys.values())),
                '内容标识不能用答案、分数、来源组或行号')
        keys['content']=cols
    return keys


def signature(row,keys,strict,near):
    cols=keys.get('content') or [k for k in INPUTS if k in row and k not in keys.values()]
    source=keys.get('lineage')
    if source and strict:
        require(source in row and str(row[source] or '').strip(),'缺失原始来源 lineage')
    if not cols or not all(k in row and row[k] is not None and str(row[k]).strip() for k in cols):
        require(not (strict and keys.get('content')),'缺失已声明的稳定内容列')
        return None
    values=[normalized(str(row[k])) for k in cols]
    value=obj_hash(values)
    # Bound approximate work. Only counts and opaque fingerprints leave this function.
    if near is not None and len(near)<4000 and len(' '.join(values))>=24:
        s=' '.join(values)[:2048]
        # Keep a deterministic, bounded sketch rather than millions of Python strings.
        grams={zlib.crc32(s[i:i+5].encode('utf8')) for i in range(len(s)-4)}
        near[value]=set(sorted(grams)[:128])
    return value


def candidates(a,b):
    """Advisory character-shingle similarity only. Cap work per row and disclose truncation."""
    index=defaultdict(list)
    matches=[]
    limited=False
    for k,grams in b.items():
        for gram in grams:index[gram].append(k)
    for k,grams in a.items():
        votes=Counter()
        for g in grams:
            if len(index[g])>128:
                limited=True
                continue
            votes.update(index[g])
        if len(votes)>32:limited=True
        for other in sorted(votes,key=lambda name:(-votes[name],name))[:32]:
            if k!=other and len(grams&b[other])>=.78*len(grams|b[other]):
                matches.append((k,other))
    return dict(count=len(matches),limited=limited or max(len(a),len(b))>=4000,
                sample_pairs=[(x[:12],y[:12]) for x,y in sorted(matches)[:10]],
                fingerprint=obj_hash(sorted(matches)) if matches else None)


def effort(p,rows,focus,audit):
    """Count all selections, including unselected variants and internal searches, once per run."""
    from quality import run_data
    selected={audit['baseline']:'reference',audit['method']:'method'}
    start={r['id']:r for r in rows if r['type']=='run_start'}
    totals={'reference':0,'method':0}
    costs={k:0. for k in totals}
    missing=[]; history=[]
    for r in rows:
        if r['type']!='run' or r.get('focus_id')!=focus or r['phase'] not in ('baseline','explore'):
            continue
        rid=r['id']
        s=start[rid]
        if rid==audit['controls']['run']:continue
        meta=s.get('effort',{})
        side=meta.get('family',selected.get(rid,'reference' if r['phase']=='baseline' else 'method'))
        purpose=meta.get('purpose','search')
        costs[side]+=r['seconds']
        n=0
        if rid in selected:
            require(side==selected[rid] and purpose=='search','所选基线与方法必须分别登记实际搜索机会')
        if r['status']=='ok':
            try:
                raw=run_data(p,rows,r)
            except (ValueError,OSError):
                raw=None
            block=raw.get('comparison') if isinstance(raw,dict) else None
            trials=block.get('trials') if isinstance(block,dict) else None
            # A calibration can be corrected and repeated. It cannot double as a competing trial.
            if (not meta and rid not in selected and '--self-test' in s['args'] and
                    isinstance(raw,dict) and set(raw)=={'controls'} and isinstance(raw['controls'],dict)
                    and set(raw['controls'])=={'known','broken'}):
                purpose='control'
            if purpose=='search':
                if type(trials) is int and trials>=1:n=trials
                else:missing.append(rid)
            elif purpose=='repeat' and (not isinstance(block,dict) or trials!=1):
                missing.append(rid)
            elif purpose in ('pilot','control') and block:
                missing.append(rid)
        elif purpose=='search':
            # Failed attempts cost resources. Do not infer how many scores the optimizer saw.
            missing.append(rid)
        totals[side]+=n
        history.append(dict(run=rid,family=side,purpose=purpose,trials=n,status=r['status'],
                            parent=meta.get('parent'),reason=meta.get('reason'),seconds=r['seconds']))
    return dict(history=history,unknown=missing,trials=list(totals.values()),
                wall_seconds=[round(v,4) for v in costs.values()],
                confirmations=sum(e['type']=='run_start' and e['phase']=='confirm' and
                                  e.get('focus_id')==focus for e in rows))


def declaration(p,rows,focus,args,script_hash,inputs,params):
    file=getattr(args,'effort',None)
    if not file:return {}
    require(args.phase in ('baseline','explore'),'只有开发运行登记搜索用途')
    meta=load(inside(p,file))
    require(isinstance(meta,dict) and {'family','purpose','reason'}<=set(meta)<={'family','purpose','reason','parent'},
            'effort 需 family、purpose、reason，可附 parent')
    require(meta['family'] in ('reference','method') and meta['purpose'] in ('search','repeat','pilot','control','retry'),
            '搜索系列或运行用途无效')
    text(meta['reason'],'用途依据')
    if 'parent' in meta or meta['purpose'] in ('repeat','retry'):
        prior=[e for e in rows if e.get('focus_id')==focus and e.get('id')==meta.get('parent')]
        src=next((e for e in prior if e['type']=='run_start'),None)
        end=next((e for e in prior if e['type']=='run'),None)
        require(src and end and src['phase'] in ('baseline','explore'),'父运行须已结束且同题')
        require(src.get('effort',{}).get('family','reference' if src['phase']=='baseline' else 'method')==meta['family'],
                '父运行不在同一方法系列')
        if meta['purpose'] in ('repeat','retry'):
            require((end['status']=='ok')==(meta['purpose']=='repeat') and src['inputs']==inputs
                    and src['script_hash']==script_hash and src['args']==params,
                    '重复或原样重试必须同脚本、参数和数据，并引用对应成功或失败记录')
    return meta


def item_rule(plan):
    spec=plan.get('items',{})
    require(isinstance(spec,dict) and set(spec)<={'id','fields','atol','rtol'},'items 使用 id、fields、atol、rtol')
    ident=text(spec.get('id','id'),'items.id',128)
    cols=spec.get('fields')
    if cols is not None:
        require(isinstance(cols,list) and cols and all(text(c,'逐项字段',128) for c in cols)
                and ident not in cols and len(set(cols))==len(cols),'逐项字段须非空且不重复')
    for k in ('atol','rtol'):
        val=spec.get(k,0)
        require(type(val) in (int,float) and math.isfinite(val) and val>=0 and
                (k!='rtol' or val<1),'逐项容差无效')
    return dict(id=ident,fields=cols,atol=spec.get('atol',0),rtol=spec.get('rtol',0))


def paired(p,plan,a,b):
    """Compare two scorers of the SAME predictions, never two competing models."""
    from quality import close, identity, identities
    rule=plan['audit']['items']
    key=rule['id']
    keys=plan['split']['keys']
    inputs=[k for k,h in plan['locked'].items() if h in plan['data_hashes']]
    require(not changes(p,plan['locked']),'复算前冻结材料变化')
    expected=identities(p,inputs,keys,strict=True)[0][0]
    def index(x):
        rows=x.get('rows') if isinstance(x,dict) else None
        require(isinstance(rows,list) and rows,'只核实汇总，缺逐例 rows 数组')
        out={}
        for item in rows:
            require(isinstance(item,dict) and key in item,'逐例结果缺 ID')
            digest=obj_hash(identity(item[key]))
            require(digest not in out,'逐例结果有重复 ID')
            out[digest]=item
        return out
    x,y=index(a),index(b)
    cols=set(rule['fields'] or [])
    if not cols:
        for k in ('hit','score','value','prediction'):
            if all(k in row for row in x.values()):
                cols.add(k)
                break
    require(cols,'须指定核对的实际逐例值，不能只核对 ID')
    for col in ('weight','group','status','failed','excluded','denominator','tie','missing'):
        if any(col in row for table in (x,y) for row in table.values()):cols.add(col)
    wrong=Counter(); sample=[]
    for k in x.keys()&y.keys():
        for col in cols:
            if col not in x[k] or col not in y[k]:
                wrong[col]+=1
            else:
                v,w=x[k][col],y[k][col]
                if type(v) in (int,float) and type(w) in (int,float):
                    exact=col in {'weight','group','status','failed','excluded','denominator','tie','missing'}
                    if math.isfinite(v) and math.isfinite(w) and close(v,w,{} if exact else rule):continue
                elif v is not None and obj_hash(v)==obj_hash(w):continue
                wrong[col]+=1
            if len(sample)<8:sample.append(k[:12])
    diff=len(expected^x.keys())+len(expected^y.keys())
    return dict(status='mismatch' if wrong or diff else 'match',count=len(expected),
                fields=sorted(cols),id_differences=diff,differences=dict(wrong),examples=sample)
