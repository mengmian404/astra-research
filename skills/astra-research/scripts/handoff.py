"""Contribution decisions and author-controlled response drafts. Nothing is sent."""
from __future__ import annotations
from journal import (add, changes, evidence, inside, live, load, obj_hash, put,
                     require, summary, text, write_json, limits)
from extras import output
from postdraft import clean
from protocol import clock
from quality import last_agreement, raw_path

DEPENDENCIES={'run','run_start','freeze','source','claim','resolve','gap','verdict','focus','batch','cards','blind','value'}


def basis(rows):
    return obj_hash([e['digest'] for e in rows if e['type'] in DEPENDENCIES])


def brief_state(rows,cfg):
    doc=next((e for e in reversed(rows) if e['type']=='brief'),None)
    return dict(required=bool(cfg.get('paper_workflow')),current=bool(doc and doc['basis']==basis(rows)),
                report=doc and doc['report'],decision=doc and doc['decision'],
                focus=doc and doc['focus'],kind=doc and doc['kind'],claims=doc and doc['claims'])


def brief(p,cfg,rows,data):
    require(set(data)=={'question','delta','closest','objection','answer','remaining','claims','kind','decision'},
            '按 references/quality.md 提供问题、增量、近邻、反例、回应、剩余贡献、主张、类型和决定')
    for k in ('question','delta','objection','answer','remaining'):text(data[k],k)
    require(data['objection'].strip()!=data['answer'].strip(),'最强质疑应与处理意见分开')
    kind=data['kind']
    require(kind in ('theory','empirical','survey') and cfg['kind'] in (kind,'auto'),'稿件类型不符')
    require(not any(e['type']=='run' and e['phase']=='confirm' for e in rows) or kind=='empirical',
            '有实证确认结果，须纳入实证审查')
    decision=data['decision']
    require(decision in ('write','narrow','park'),'写稿决定须为 write、narrow 或 park')
    events=live(rows)
    ids={r['id']:r for r in events if r.get('id')}
    nearest=ids.get(data['closest'])
    require(nearest and nearest['type']=='source' and nearest['depth'] in ('primary','full'),'近邻需为一手或全文记录')
    claim_ids=data['claims']
    require(isinstance(claim_ids,list) and claim_ids and all(isinstance(k,str) for k in claim_ids)
            and len(set(claim_ids))==len(claim_ids),'逐一列出主张编号，避免重复')
    need={'theory':'theory','survey':'literature','empirical':'observed'}[kind]
    lines=['# 写稿前的贡献与证据审查','',clean(data['question']),'','原始方向　'+clean(cfg['topic']),
           '','最近邻　'+clean(nearest['title'])+' · '+clean(nearest['locator']),
           '','拟议增量　'+clean(data['delta']),'','## 核心主张与主表依据','']
    blockers=[];tracks=[]
    for cid in claim_ids:
        c=ids.get(cid)
        require(c and c['type']=='claim' and c['level']==need,'核心主张缺登记或类型不符 · '+cid)
        track=c.get('focus_id')
        if track not in tracks:tracks.append(track)
        lines.extend(['- '+cid+'　'+clean(c['text'])+'　'+clean(c['boundary']),
                      '  - '+clean(' · '.join([*c.get('files',{}),*c['sources']]))])
        if kind!='empirical':continue
        branch=[r for r in events if r.get('focus_id')==track]
        co=next((r for r in reversed(branch) if r['type']=='run' and r['phase']=='confirm' and r['status']=='ok'),None)
        chk=last_agreement(branch,co) if co else None
        if not chk or chk['status']!='match' or chk.get('confirm')!=co['id']:
            blockers.append(cid+' 缺少独立且一致的复算')
            continue
        ck=next(r for r in branch if r['type']=='run' and r['id']==chk['run'])
        if not {raw_path(rows,co),raw_path(rows,ck)}.intersection(c['files']):
            blockers.append(cid+' 主张未关联相应的确认或复算输出')
        plan=ids[co['plan']]
        spec=plan.get('audit')
        if spec:
            if spec['source'] not in ids:blockers.append('冻结时的最近邻已撤回')
            if spec['source']!=data['closest']:
                lines+=['  - 最近邻已更新，请核对 '+spec['source']+' 与 '+data['closest']+' 对原贡献的影响。']
            lines+=['  - 冻结时的贡献　'+clean(spec['delta']),
                    '  - 基线和方法调参次数　'+str(spec['search_trials'])+' · '+spec['scope']+' · '+spec['precision']['kind']]
            if spec['scope']=='separate' or spec['precision']['kind']=='descriptive':
                if decision=='write':blockers.append('条件不匹配或证据仅限描述，只能收窄后写稿或暂存')
        elif cfg.get('paper_workflow'):blockers.append('缺少预先冻结的指标与对照记录')
        for item in ck['agreement']['metrics']:
            lines+=['  - '+clean(f"{co['id']} / {ck['id']} · {item['keys']} · {item['confirmed']} / {item['recounted']} {item['unit']}")]
    if cfg.get('checks_version'):
        from direction import state as direction_state
        for track in tracks:
            d=direction_state(cfg,rows,track)
            if d['action']!='ready':blockers.append('先完成本题的匿名对照与价值复核 · '+d['action'])
            if d['decision']=='narrow' and decision=='write':blockers.append('实验中已收窄贡献，应按实际边界 narrow')
            lines+=['','## 研究问题与实验选择','',clean(d['original']),
                    '','初判　'+clean(d['role'] or '无可比工作')+' · '+clean(d['probe'] or '未登记反例'),
                    '','开发阶段剩余贡献　'+clean(d['remaining'] or '待核实')]
            if kind=='empirical':
                co=next((e for e in reversed(events) if e['type']=='run' and e.get('focus_id')==track
                        and e['phase']=='confirm' and e['status']=='ok'),None)
                if not co:continue
                audit=ids[co['plan']]['audit']
                if d['value']!=audit['direction']['value']:blockers.append('最终研究判断与冻结版本不符')
                trace=co['trace']
                lines+=['','双方搜索机会　'+clean(audit['search_trials'])+' · 未核实运行　'+clean(audit['effort']['unknown']),
                        '','生效开关　'+clean(trace['resolved'])+' · 运行时可见范围　'+clean(trace['visibility'])]
    if any(r['type']=='batch' for r in rows):
        finished={r.get('focus_id') for r in rows if r['type']=='verdict' and r['outcome']=='finish'}
        if set(tracks)-finished:blockers.append('候选尚未完成复核')
        import discovery
        if discovery.guidance(cfg,rows)['action'] not in ('done','report'):
            blockers.append('尚在持续选题阶段，保留研究记录，进入交付时再定稿')
    blockers.extend(r['id']+' · '+r['text'] for r in events if r['type']=='gap' and r.get('focus_id') in [None,*tracks])
    if decision=='park':blockers.append('本次决定暂不写稿')
    lines+=['','## 最强反对理由','',clean(data['objection']),'',clean(data['answer']),
            '','## 经反证后仍成立的贡献','',clean(data['remaining']),'','决定　'+('park' if blockers else decision)+' · HOLD']
    lines+=['- '+clean(s) for s in blockers]
    return lines,dict(decision='park' if blockers else decision,focus=tracks,kind=kind,claims=claim_ids,
                      basis=basis(rows),blockers=blockers),{}


def rebuttal(p,rows,data):
    required={'manuscript','reviews','items'}
    require(set(data)==required and isinstance(data['items'],list) and data['items'],'提交原稿、真实意见和逐项处理记录')
    paths=evidence(p,[data['manuscript'],data['reviews']])
    require(len(set(paths.values()))==2,'稿件和意见须为两个不同的文件')
    raw=inside(p,data['reviews']).read_text(encoding='utf-8-sig')
    notes=[s.strip() for s in raw.splitlines() if s.strip()]
    require(len(notes)==len(data['items']),'评语按一条一行整理，逐条对应，不能跳过')
    lines=['# 审稿意见与答复草稿','','仅供作者核实，未提交。HOLD。','',
           '对应稿件　'+clean(data['manuscript'])+'　'+paths[next(iter(paths))],'']
    blocked=[]
    for n,(point,it) in enumerate(zip(notes,data['items']),1):
        require(isinstance(it,dict) and set(it)=={'quote','state','reply','location','files'},'意见字段不完整')
        require(it['quote']==point and it['state'] in ('clarify','correct','experiment','unresolved'),'逐条核对原话和处理类型')
        refs=evidence(p,it['files'])
        reply=text(it['reply'],'答复或拟核问题')
        location=text(it['location'],'稿件位置')
        if it['state'] in ('unresolved','experiment'):
            blocked.append(n)
        else:require(set(refs.values())-{paths[inside(p,data['reviews']).relative_to(p).as_posix()]},'答复需要稿件、原文或实验依据')
        paths.update(refs)
        lines+=['## '+str(n)+'　'+clean(point),'',it['state']+'　'+clean(location),'',
                clean(reply),'','依据　'+clean(' · '.join(refs) or '待补'),'']
    lines+=['## 作者终审','','- [ ] 逐项核实依据、变更范围、字数及当届答辩规则。','- [ ] 由作者决定是否发送。']
    return lines,dict(unresolved=blocked,author_approved=False),paths


def perform(p,cfg,rows,args):
    mode=args.action
    data=load(inside(p,args.file))
    require(isinstance(data,dict),'请提供 JSON 对象')
    require(not limits(cfg,rows)['pending'] and not summary(p,cfg,rows,True,include_draft=False)['integrity_issues'],
            '须先核实证据或未结运行')
    if mode=='brief':
        require(clock(cfg,rows)['stage'] not in ('clock_error','expired'),'任务已到期或时钟异常，保留现有缺口')
        lines,extra,refs=brief(p,cfg,rows,data)
    else:
        lines,extra,refs=rebuttal(p,rows,data)
    key=obj_hash([data,extra,refs])
    last=next((e for e in reversed(rows) if e['type']==mode),None)
    if last and last.get('key')==key:
        return dict(resumed=True,report=last['report'],**extra)
    folder=output(p,'review/'+mode)
    doc=folder/('写稿前审查.md' if mode=='brief' else '答复草稿.md')
    put(doc,'\n'.join(lines)+'\n')
    write_json(folder/'record.json',dict(data=data,submission='HOLD',**extra))
    rel=doc.relative_to(p).as_posix()
    require(not changes(p,refs),'材料在审查期间发生变化')
    refs.update(evidence(p,[rel,(folder/'record.json').relative_to(p).as_posix()]))
    add(p,cfg,rows,dict(type=mode,key=key,report=rel,files=refs,text=rel,**extra))
    return dict(report=rel,resumed=False,**extra)
