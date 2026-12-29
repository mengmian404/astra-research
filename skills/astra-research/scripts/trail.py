"""Bounded local recall derived solely from a verified journal, never from model summaries."""
from __future__ import annotations
from collections import defaultdict
from difflib import SequenceMatcher
from journal import live,normalized,require

def prior_runs(card,rows):
    """Hint about the same registered invocation, not a cache or a judgement of scientific equivalence."""
    test=card['test']
    pinned=card['pinned']
    args=list(test.get('args',[]))
    if args[:1]==['--']:args=args[1:]
    starts={e['id']:e for e in rows if e['type']=='run_start' and e['phase']=='explore'}
    owners={e['id']:e.get('idea_id') for e in rows if e['type']=='focus'}
    hits=[]
    for e in reversed(rows):
        if e['type']!='run' or e['id'] not in starts:continue
        r=starts[e['id']]
        owner=owners.get(r.get('focus_id'))
        if not owner or owner==card['id']:continue
        if r['args']==args and {r['script']:r['script_hash'],**r['inputs']}==pinned and (
                r['script']==test['script'].replace('\\','/').removeprefix('./')):
            hits.append(dict(idea=owner,run=r['id'],status=e['status']))
            if len(hits)==3:break
    return hits

def compact(t,n=300):
    return t if len(t)<=n else t[:n-1]+'…'

def timeline(rows,book,idea,limit,before):
    require(idea in book,'--idea 使用当前项目的候选编号 I…')
    chain={}
    i=idea
    while i:
        require(i in book and i not in chain,'候选修订链缺失或成环')
        chain[i]=book[i]
        i=book[i]['card'].get('revision')
    limit=20 if limit is None else limit
    branches={x['track']:i for i,x in chain.items() if x['track']}
    started={e['id']:e for e in rows if e['type']=='run_start'}
    events=[]
    for e in reversed(live(rows)):
        if before is not None and e['seq']>=before:continue
        kind=e['type']
        if kind not in ('run','verdict','screen_error','freeze','focus'):continue
        ident=branches.get(e.get('focus_id'))
        if not ident:continue
        row=dict(idea=ident,seq=e['seq'],type=kind)
        for key in ('id','phase','plan','status','outcome','run','recheck_of'):
            if e.get(key):row[key]=e[key]
        if kind=='run':
            r=started[e['id']]
            row.update(script=r['script'],record='runs/'+e['id']+'/run.json')
            if e.get('status')=='ok':row['result']='runs/'+e['id']+'/'+r['output']
            if 'agreement' in e:row['agreement']=e['agreement']['status']
        detail=e.get('reason') or (e.get('text') if kind=='screen_error' else '')
        if detail:row['reason']=compact(detail)
        if 'signal' in e:row['next_test']=compact(e['signal']['test'])
        if 'paired' in e:
            d=e['paired']
            row['conditions']=dict(passed=len(d['passed']),total=len(d['by_condition']),reversed=d['reversed'])
        events.append(row)
        if len(events)>limit:break
    lineage=[]
    for k,item in list(chain.items())[:limit]:
        c=item['card']
        lineage.append(dict(id=k,parent=c.get('revision'),status=item['status'],focus=item['track'],
                            question=compact(c['question']),change=compact(c.get('change','')),
                            reason=compact(item['why'] or c['why']),run=item['run']))
    children=[k for k,x in book.items() if x['card'].get('revision')==idea]
    return dict(idea=idea,lineage=lineage,ancestor_count=len(chain)-1,
                revisions=children[-limit:],revision_count=len(children),
                events=events[:limit],next_before=events[limit-1]['seq'] if len(events)>limit else None,
                scope='本项目，按修订向前追溯。按序号从新到旧，next_before 可传 --before。路径是索引，采用证据前先 check 并核实原件。')

def search(projects,current,query,limit,ledger,key_of):
    key=key_of(query) if query else None
    hits=[];signals=[]
    for path,events in projects:
        entries=ledger(events)
        extra=defaultdict(list)
        by_focus={x['track']:i for i,x in entries.items() if x['track']}
        other=[]
        for ev in live(events):
            kind=ev['type']
            if kind=='focus' and not ev.get('idea_id'):
                for n,opt in enumerate(ev['options'],1):
                    other.append((ev['id']+'/'+str(n),opt,'prior' if n==ev['selected'] else 'rejected',
                                  opt.get('drop',ev['reason']),None))
            if kind=='verdict' and ev.get('signal') and path==current:
                signals.append(dict(id=ev['id'],idea=ev['idea'],run=ev.get('run'),**ev['signal']))
            if not key:continue
            ident=by_focus.get(ev.get('focus_id'))
            if ident is None:continue
            terms=extra[ident]
            if kind=='verdict':
                terms.append(('verdict',ev['reason'],ev.get('run')))
                for label,value in ev.get('signal',{}).items():terms.append((label,value,ev.get('run')))
            if kind=='screen_error':terms.append(('screen_error',ev['text'],ev['run']))
            if kind=='run':
                terms.append(('run',ev['id'],ev['id']))
                if ev.get('reason'):terms.append(('failure',ev['reason'],ev['id']))
        items=[(i,x['card'],x['status'],x['why'] or x['card']['why'],x['run']) for i,x in entries.items()]
        for i,c,status,reason,run in items+other:
            field='question';score=1.0;matched_run=None
            q=c['question']
            if key:
                qkey=key_of(q)
                if key not in qkey:
                    options=[('id',i,None)]+extra[i]+[('reason',reason,run)]+[
                        (k,c[k],None) for k in ('gap','rival','probe','risk','control','reject_if','change','prediction','decision') if k in c]
                    exact=next(((k,r) for k,t,r in options if key in ''.join(normalized(t).split())),None)
                    if exact:field,matched_run=exact
                    else:
                        score=SequenceMatcher(None,key,qkey,autojunk=False).ratio()
                        if score<.55:continue
            m=dict(project=path.name,id=i,question=q,status=status,reason=reason,run=run,similarity=round(score,3))
            if key:m.update(matched=field,matched_run=matched_run)
            if limit is not None:m.update(question=compact(q),reason=compact(reason))
            hits.append(m)
    if limit is not None:hits.reverse()
    hits.sort(key=lambda r:-r['similarity'])
    total=len(hits)
    hits=hits[:limit]
    ids={m['id'] for m in hits if m['project']==current.name}
    if key or limit is not None:signals=[s for s in signals if s['idea'] in ids]
    if limit is not None:signals=signals[-limit:]
    return dict(matches=hits,total=total,signals=signals,scope='仅本机同根目录。题名近似或字段包含关键词，无语义检索。旧结论和异常须回原件复核。')
