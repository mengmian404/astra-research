"""Blind comparison and continuation decisions on the current research question."""
from __future__ import annotations

import re
import secrets
from journal import (add, changes, evidence, inside, limits, live, load,
                     normalized, obj_hash, require, text, write_json)
from protocol import allowed_seconds, current_focus


def state(cfg,rows,track=...):
    if not cfg.get('checks_version'):return None
    f=current_focus(rows) if track is ... else next((r for r in rows if r['type']=='focus' and r['id']==track),None)
    focus=f['id'] if f else None
    here=[r for r in rows if r.get('focus_id')==focus]
    original=f.get('question',cfg['topic']) if f else cfg['topic']
    trial=next((r['id'] for r in reversed(here) if r['type']=='run' and r['phase'] in ('baseline','explore')),None)
    cards=next((r for r in reversed(here) if r['type']=='cards'),{})
    live_ids={r['id'] for r in live(rows) if r['type']=='source' and r['depth'] in ('full','primary')}
    if cards and cards['source'] not in live_ids:cards={}
    votes=next((r for r in reversed(here) if r['type']=='blind' and r['seq']>cards.get('seq',0)),{})
    value=next((r for r in reversed(here) if r['type']=='value' and r['seq']>cards.get('seq',0)),{})
    if not cards:
        action='cards'
        votes=value={}
    elif cards['comparable'] and not votes:action='blind'
    elif not value or value['after']!=trial:action='value'
    elif value['decision'] in ('park','redirect'):action=value['decision']
    else:action='ready'
    return dict(action=action,original=original,topic=cfg['topic'],after=trial,focus=focus,
                cards=cards.get('id'),files=list(cards.get('files',{})),role=votes.get('role'),
                order_stable=votes.get('stable'),source=cards.get('source'),comparable=cards.get('comparable'),
                probe=votes.get('probe',cards.get('counterexample')),value=value.get('id'),
                remaining=value.get('remaining'),decision=value.get('decision'),
                instruction={'cards':'先登记同条件匿名对照。无可比工作要说明检索范围与反例。',
                'blind':'只读两份匿名短卡，锁定换序前后的判断与区分性检验，再看结果。',
                'value':'结合最新开发证据，写明阳性、阴性和不确定时各改变什么判断。',
                'park':'当前检验不能改变决策，保留负结果并暂停投入。',
                'redirect':'改用可区分的对照，重查其价值，固定题保留原问题。',
                'ready':'按已登记的检验推进，依据变化后复核。'}[action])


def guard(cfg,rows,stage):
    d=state(cfg,rows)
    if not d:return
    require(d['action']=='ready',stage+'前先 direction · '+d['action']+' · '+d['instruction'])
    return d


def card(x):
    fields=('question','method','test')
    require(isinstance(x,dict) and set(x)==set(fields),'每张匿名短卡应包含 question、method、test')
    out={k:text(x[k],k,500) for k in fields}
    joined=' '.join(out.values())
    require(not re.search(r'https?://|github\.|arxiv|[\w.+-]+@|\\cite|(?:ICML|ICLR|NeurIPS|CVPR|AAAI)\b|'
                          r'(?<!\w)S\d{3,}\b|(?:20\d{2})\s*年|\d+(?:\.\d+)?\s*[%％]',joined,re.I),
            '去除作者、会议、引用编号、结果数字和链接后再盲读')
    return out


def submit(p,cfg,rows,file):
    d=state(cfg,rows)
    require(d and not limits(cfg,rows)['pending'],'仅适用于 3.5 新论文项目，先处理未结执行')
    allowed_seconds(cfg,rows,'check')
    data=load(inside(p,file))
    require(isinstance(data,dict),'direction 使用 JSON 对象')
    phase=data.get('stage')
    require(phase in ('cards','blind','value'),'stage 选 cards、blind 或 value')
    focus=d['focus']
    require(not any(r['type']=='run_start' and r['phase']=='confirm' and r.get('focus_id')==focus for r in rows),
            '本题已看过确认数据。改方向前保留原记录，不能事后补写初判')
    refs={}
    if phase=='cards':
        require(set(data) in ({'stage','source','candidate','neighbor'},{'stage','source','search','counterexample'}),
                '提供两张短卡，或登记无可比工作的检索范围和最强反例')
        source=next((r for r in live(rows) if r['type']=='source' and r['id']==data['source']
                     and r['depth'] in ('full','primary')),None)
        require(source and not changes(p,source.get('files',{})),'须关联有效的最近邻原文')
        fields=dict(source=data['source'],comparable='candidate' in data)
        if fields['comparable']:
            x,y=card(data['candidate']),card(data['neighbor'])
            a,b=[sum(len(v) for v in q.values()) for q in (x,y)]
            require(x!=y and max(a,b)<=1.6*min(a,b),'卡片必须有实质区别且信息量相近')
            key=obj_hash([x,y,focus,data['source']])
            prior=next((r for r in reversed(rows) if r['type']=='cards' and r.get('key')==key),None)
            if prior and prior['id']==d['cards']:
                require(not changes(p,prior['files']),'已锁定的匿名卡发生变化')
                return dict(resumed=True,blind_files=list(prior['files']))
            from extras import output
            folder=output(p,'review/ideas')
            flip=secrets.randbelow(2)
            if flip:x,y=y,x
            for i,pair in enumerate(((x,y),(y,x)),1):
                name=folder/f'pair-{i}.json'
                write_json(name,dict(A=pair[0],B=pair[1]))
                refs.update(evidence(p,[name.relative_to(p).as_posix()]))
            fields.update(key=key,candidate='B' if flip else 'A')
        else:
            fields.update(search=text(data['search'],'检索范围'),counterexample=text(data['counterexample'],'最强反例'))
    else:
        require(data.get('cards')==d['cards'] and d['cards'],'匿名题卡已更新，先核对当前分支')
        cards=next(r for r in rows if r.get('id')==d['cards'] and r['type']=='cards')
        require(not changes(p,cards['files']),'匿名题卡有变化，先恢复快照')
        if phase=='blind':
            require(d['action']=='blind' and set(data)=={'stage','cards','first','reverse','role','reason','probe'},
                    '每对卡只锁定一次，需 first、reverse、role、reason 和 probe')
            require(data['role'] in ('self','isolated','external'),'如实登记读者来源')
            invert={'A':'B','B':'A','uncertain':'uncertain'}
            require(data['first'] in invert and data['reverse'] in invert,'判断用 A、B 或 uncertain')
            stable=invert[data['first']]==data['reverse'] and data['first']!='uncertain'
            fields=dict(cards=d['cards'],role=data['role'],first=data['first'],reverse=data['reverse'],stable=stable,
                        reason=text(data['reason'],'比较理由'),probe=text(data['probe'],'最低成本区分性检验'))
        else:
            require(d['action'] not in ('cards','blind') and set(data)=={'stage','cards','after','remaining',
                    'positive','negative','uncertain','alternative','decision','next'},'先锁定初判，再填写三种结果的影响、机会成本、决定与下一步')
            require(data['after']==d['after'],'须关联本题最新的开发记录')
            fields={k:text(data[k],k) for k in ('remaining','positive','negative','uncertain','alternative','next')}
            choice=data['decision']
            require(choice in ('continue','narrow','redirect','park'),'决定应为 continue、narrow、redirect 或 park')
            no_change=len({normalized(fields[k]) for k in ('positive','negative','uncertain')})==1
            fields.update(cards=d['cards'],after=d['after'],decision='redirect' if no_change and choice!='park' else choice,
                          original=d['original'],no_change=no_change)
    ident='T%03d'%(1+sum(r['type'] in ('cards','blind','value') for r in rows))
    add(p,cfg,rows,dict(type=phase,id=ident,files=refs,**fields))
    return dict(recorded=ident,blind_files=list(refs),author_approved=False)
