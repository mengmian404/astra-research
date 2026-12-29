"""Astra 3 discovery controller. The host researcher supplies falsifiable ideas and reviews.
All scientific state lives in the project journal. Merely asking for status never runs code.
"""
from __future__ import annotations
import math
import re
import pilots
import trail
from types import SimpleNamespace
from difflib import SequenceMatcher
from journal import (DEFAULTS, PROJECT, add, continuous, evidence, inside, limits, live, load, normalized,
                     obj_hash, read_project, require, text, changes)
from protocol import FIELDS, choose, clock, current_focus, allowed_seconds

OPS=pilots.OPS
LENSES=('nearest','transfer','failure','counterexample','anomaly')
HINTS={
    'nearest':'查不限年份的最近邻和近 14 天更新，找会改变一项具体选择的条件差异。',
    'transfer':'到相邻学科找同一决策结构，写出可迁移的机制及不成立的假设，用直接对照拆开。',
    'failure':'从淘汰记录找失效边界，改变可辨认性、数据来源或使用者要做的决定，避免同义改写。',
    'counterexample':'构造能区分主解释、最强替代解释与实现错误的反例，尝试相反预测。',
    'anomaly':'先查异常的单位、分母、泄漏、实现和随机性。复现后才提出新机制，用未见数据确认。'
}

def sized_budget(window,explicit,keep_going=True):
    # A planning envelope. Execution caps are upper bounds, never quotas to fill.
    local=explicit.get('seconds',DEFAULTS['seconds'])
    span=min(local,window['wall_seconds']) if window['wall_seconds'] is not None else local
    size=max(6,math.ceil(span/900))
    # One written review per possible candidate and three for the final paper. Never override an explicit cap.
    reviews=DEFAULTS['reviews']+(3*explicit.get('batches',size) if keep_going else 0)
    return {**DEFAULTS,'runs':size*3+6,'rounds':size*3,'batches':size,'reviews':reviews,**explicit}

def key_of(q):
    # Ignore decorative punctuation and space, but preserve decimal points and mathematical comparisons.
    key=re.sub(r'\s+','',normalized(q)).rstrip('。!?.;,、:…')
    require(any(c.isalnum() for c in key),'候选问题缺少可检索的文字')
    return key

def number(v,name):
    require(type(v) in (float,int) and math.isfinite(v),name+' 必须是有限数字')
    return v

def ledger(rows):
    book={}
    for event in rows:
        if event['type']=='batch':
            for opt in event['ideas']:
                status='rejected' if 'drop' in opt else 'queued'
                book[opt['id']]=dict(card=opt,batch=event['id'],status=status,why=opt.get('drop',''),
                                    sources=event['sources'],evidence=event['files'],track=None,run=None)
        elif event['type']=='focus' and event.get('idea_id') in book:
            book[event['idea_id']].update(status='pilot',track=event['id'])
        elif event['type']=='verdict':
            stage={'drop':'rejected','park':'parked','pass':'challenge','deepen':'validate',
                   'finish':'finished','signal':None}[event['outcome']]
            item=book[event['idea']]
            if stage:item.update(status=stage,why=event['reason'],run=event.get('run'))
    return book

def retractable(rows,ids):
    active={e['id'] for e in live(rows) if e['type']=='source'}
    require(isinstance(ids,list) and all(isinstance(x,str) and x in active for x in ids),
            '来源编号不存在或已撤回')

def underway(rows):
    return any(e['type']=='batch' for e in rows)

def track(rows):
    f=current_focus(rows)
    return (f or {}).get('idea_id')

def work(rows):
    ident=(current_focus(rows) or {}).get('id')
    return [e for e in live(rows) if e.get('focus_id')==ident] if ident else []

def balance(cfg,rows):
    hist=limits(cfg,rows)
    left={k:round(n-hist['used'].get(k,0),4) for k,n in hist['limit'].items()}
    left.setdefault('batches',max(6,hist['limit']['rounds'])-hist['used'].get('batches',0))
    tm=clock(cfg,rows)
    rem=max(0,left['seconds'])
    wall=tm['explore_seconds_left']
    stage=tm['stage']
    # Reserve two calls and a fraction of local execution for blind confirmation and recomputation.
    reserve=hist['limit']['seconds']/3
    if cfg.get('paper_workflow'):
        from quality import planning
        timing=planning(cfg,rows,tm,hist)
        reserve=max(reserve,timing['projected_confirmation_pair_seconds'] or 0)
    pool=max(0.0,rem-reserve)
    if wall is not None:pool=min(pool,wall)
    # Keep one shared final package run available in addition to the last confirmation pair.
    slots=max(0,left['runs']-(3 if cfg.get('checks_version') else 2))
    cap=lambda n:round(math.floor(max(0,n)*1000)/1000,3)
    trial=cap(min(pool, max(1,pool/min(max(3,slots),12)))) if slots and left['rounds']>0 else 0
    expand=cap(min(pool, max(1,pool/2))) if slots else 0
    return dict(left=left,pending=hist['pending'],stage=stage,search_calls=slots,
                pilot_cap_seconds=trial,validation_cap_seconds=expand,search_seconds=cap(pool),
                reserve_local_seconds=round(reserve,3))

def lens(rows):
    past=[e for e in rows if e['type']=='batch']
    signals=[e for e in rows if e.get('signal') and e['type']=='verdict']
    if signals and (not past or signals[-1]['seq']>past[-1]['seq']):return 'anomaly',signals[-1]['signal']
    order=('nearest','transfer','failure','counterexample')
    return order[len(past)%len(order)],None

def room_for_next(b,queued):
    # The final pair of executions and the delivery window remain off limits.
    return (not b['pending'] and b['stage'] in ('open','unlimited')
            and b['pilot_cap_seconds']>.05 and b['left']['reviews']>0
            and bool(queued or b['left']['batches']>0))

def guidance(cfg,rows):
    managed=underway(rows)
    if not managed and (cfg.get('mode')!='discover' or any(e['type'] in ('focus','freeze') for e in rows)):
        return None
    b=balance(cfg,rows)
    items=ledger(rows)
    active=track(rows)
    slot=items.get(active)
    stack=[i for i,v in items.items() if v['status']=='queued']
    kept=[i for i,v in items.items() if v['status']=='parked']
    lost=[i for i,v in items.items() if v['status']=='rejected']
    kind,signal=lens(rows)
    finished=[i for i,v in items.items() if v['status']=='finished']
    keep_going=continuous(cfg,rows)
    state=dict(active=active,finished=finished,until_reserve=keep_going,
               stage=slot['status'] if slot else 'search',queued=stack,
               parked=kept,rejected_count=len(lost),batch_count=sum(r['type']=='batch' for r in rows),
               last_rejections=[dict(id=i,question=items[i]['card']['question'],reason=items[i]['why']) for i in lost[-3:]],
               lens=kind,signal=signal,budget=b)
    if slot:
        card=slot['card']
        state['screening']={k:card[k] for k in ('risk','control','test') if k in card}
        if slot['status']=='challenge':
            trial=next((e.get('paired') for e in reversed(rows) if e['type']=='verdict'
                        and e['idea']==active and e['outcome']=='pass'),None)
            if trial and trial.get('sensitive'):
                state['sensitive']=trial['sensitive']
        if 'test' in card and slot['status']=='pilot':
            earlier=trail.prior_runs(card,rows)
            if earlier:state['previous_runs']=earlier
    def send(action,msg):
        if cfg.get('checks_version') and action in ('freeze','challenge','validate'):
            from direction import state as direction_state
            d=direction_state(cfg,rows)
            if d['action']!='ready':
                state['before']=action
                action='direction'
                msg=d['instruction']+' 由会话完成 direction 后接续，或 park 保留反例。'
        if finished and (action in ('done','report') or b['stage'] in ('delivery','expired')):
            # Finished evidence belongs to its original track. Never make it the current branch's results.
            confirms={e['focus_id']:e for e in rows if e['type']=='run' and e['phase']=='confirm'
                      and e['status']=='ok' and e.get('focus_id')}
            state['completed']=[dict(idea=i,question=items[i]['card']['question'],
                                     plan=confirms.get(items[i]['track'],{}).get('plan'),
                                     focus=items[i]['track'],check_run=items[i]['run'],
                                     reason=items[i]['why']) for i in finished]
            state['rechecks']=[dict(idea=r['recheck_of'],run=r['id'],plan=r.get('plan'),status=r['status'])
                               for r in rows if r['type']=='run' and r.get('recheck_of')]
            if action in ('done','report'):
                msg+=' 核对 completed 中各题的复算与适用范围，按贡献、证据和可复现性整理交付，勿按测试集得分挑题。'
                if b['stage']!='expired' and b['left']['runs']>0 and b['left']['seconds']>.05:
                    msg+=' 需要回查时用 run --phase check --plan 原编号，保留原分支。'
                if any(x['status']!='ok' for x in state['rechecks']):
                    msg+=' 有追加复算未成功，需核实并在交付时说明。'
        if action=='screen' and state.get('previous_runs'):
            msg+=' 已有相同入口、登记输入和参数的运行。先用 recall --idea 回查，核实新一次执行能检验什么。'
        if action in ('challenge','direction') and state.get('sensitive'):
            msg+=' 小试对单个单元敏感，先查 sensitive 中列出的单元。保留所有单元，优先做新配对复测。'
        return dict(**state,action=action,instruction=msg)
    if b['pending']:return send('recover','核对未结进程和输出。确认退出后才记 interrupt，禁止自动重复执行。')
    if b['stage']=='clock_error':return send('clock','系统时间异常，先核查时间。')
    if slot and slot['status']=='finished':
        if keep_going:
            if room_for_next(b,stack):
                return send('resume','已有完成记录，接续设置已开启。核实 check 后执行 advance --after-finish 并说明依据，沿用原预算。')
            if b['stage']=='expired':return send('done','总时限已到，停止新运行，交付已有成果。')
            if b['stage']=='delivery':return send('done','已到复核时段。保留成果，不再启动新题。')
            return send('done','本题已复核，探索或审查额度不足，保留候补并交付。')
        return send('done','本题已复核，沿用原停止设置。只有明确要求继续时才用 advance --after-finish。')
    if b['stage']=='expired':return send('report','总时限已到，保留当前结果、失败与可继续的候选，停止新实验。')
    if slot:
        branch=work(rows)
        runs=[r for r in branch if r['type']=='run']
        passed=[e for e in runs if e['status']=='ok']
        phases={r['phase'] for r in passed}
        last=runs[-1] if runs else None
        plans=[r['id'] for r in branch if r['type']=='freeze']
        if 'confirm' in phases:
            confirm=next(r for r in reversed(passed) if r['phase']=='confirm')
            from quality import last_agreement
            agreement=last_agreement(branch,confirm)
            if agreement:
                state['agreement']=agreement
            if agreement and agreement['status'] not in ('match','legacy'):
                return send('recompute' if b['left']['runs'] and b['left']['seconds']>.05 else 'report',
                            '最近复算未通过或仅为重放。核实原始输出与单位，修复后独立复算，无法验证时保留缺口。')
            if agreement and any(r['phase']=='check' and r['seq']>confirm['seq'] for r in passed):
                last_check=max(e['seq'] for e in passed if e['phase']=='check')
                if b['left']['reviews']<=0 and not any(e['type']=='review' and e['seq']>last_check for e in branch):
                    return send('report','书面审查额度已用完，标明尚未完成审查。不得把未审查的结果标为已完成。')
                return send('review','独立核对结果和原始输出，审查最强拒稿理由。记录主张、自查与 AI 用途，再 judge finish 或报告缺口。')
            if b['left']['runs']>0 and b['left']['seconds']>.05:
                return send('recompute','从原始输出独立复算，用 check 阶段记录。复算不算第二份独立证据。')
            return send('report','只完成了确认，缺少复算额度，交付证据和缺口。')
        if last and (last['status']!='ok' or any(r['type']=='screen_error' and r['run']==last['id'] for r in branch)):
            if b['left']['runs']<=0 or b['left']['seconds']<=.05:return send('report','执行失败且额度已尽，报告故障及尚未验证的判断。')
            return send('repair','核实 '+last['id']+' 的错误，修复或记录阻碍后 park。执行失败不能当作假设被否定。')
        if plans:
            if b['left']['runs']<2 or b['left']['seconds']<=.1:return send('report','没有足够额度完成确认和复算，先报告未验证的部分。')
            return send('confirm','检查冻结计划 '+plans[-1]+'，按计划确认一次并预留独立复算。')
        if slot['status']=='validate' and 'baseline' in phases:
            return send('freeze','评估证据与精度。达标后 freeze 并确认。尚需对照时仅在探索额度内补测，或缩小主张。')
    if b['stage']=='delivery' or b['validation_cap_seconds']<=.05 or b['left']['runs']<=2:
        return send('report','已进入预留阶段或剩余额度不足。停止拓题，复核现有证据，交付失败与备选清单。')
    if slot:
        if slot['status']=='validate':
            return send('validate','把更多预算用于通过初筛的题，先跑公平 baseline 及有区分力的对照，决定冻结或换题。')
        if slot['status']=='challenge' or passed:
            return send('challenge','核对结果和反例，按最强拒稿理由审查。用 judge deepen、park 或 drop 给出证据，不能把通过阈值当成果。')
        if b['pilot_cap_seconds']<=.05:return send('report','探索额度已尽，列出未验证的题和可复核记录。')
        if 'test' in slot['card']:
            return send('screen','核对已登记的脚本、输入和阈值，按队列对已审阅的编号执行 screen。')
        return send('pilot','做最便宜的判别试验，用 run --phase explore 登记，或凭原文/阻碍证据直接淘汰。')
    if b['pilot_cap_seconds']<=.05:return send('report','本地探索额度不足，保留候选，不以其他阶段绕过上限。')
    if finished and b['left']['reviews']<=0:return send('report','审查额度已用完，保留成果和备选。')
    if stack:return send('advance','用 advance 继续已登记的队列，不重建候选。')
    if b['left']['batches']<=0:return send('report','已用完本次候选批次，交付证据、失败和最有价值的备选。')
    return send('generate','在本轮继续。'+HINTS[kind]+' 离线时依据获准的本地资料或可复核的反例，并标注查新边界。用 recall 查重，提出 1–3 个可证伪的新问题，立即执行 ideas。')

def lines_for_record(state,rows,safe):
    b=state['budget']
    record=['## 选题进度','',f"第 {state['batch_count']} 批，剩余 {b['left']['batches']} 批。下一步为 {state['action']}。小试单次最多 {b['pilot_cap_seconds']} 秒，深入验证单次最多 {b['validation_cap_seconds']} 秒。",'']
    if state['until_reserve']:
        record+=['复核一题后继续探索，进入预留时段或额度不足时收尾。已完成的候选及其复算记录会一直保留。','']
    for i,v in ledger(rows).items():
        label={'rejected':'淘汰','parked':'暂存','queued':'候补','pilot':'初试','validate':'验证','challenge':'待审查','finished':'已复核'}[v['status']]
        evidence=('　'+v['track']+' · 复算 '+v['run']) if v['status']=='finished' else ''
        record+=['- **'+i+'**　'+label+evidence+'　'+safe(v['card']['question'])+('　'+safe(v['why']) if v['why'] else '')]
    return record+['']

def guard_freeze(cfg,rows):
    if not underway(rows):return
    item=ledger(rows).get(track(rows))
    require(item and item['status']=='validate','先 judge deepen，明确最强拒稿理由与对照后再冻结')
    require(any(e['type']=='run' and e['status']=='ok' and e['phase']=='baseline' for e in work(rows)),
            '先完成当前题的基线')
    b=balance(cfg,rows)
    require(not b['pending'] and b['stage'] not in ('expired','clock_error') and b['left']['runs']>=2,
            '不足以进行独立确认和复算或有未结运行')

def running_limit(cfg,rows,phase):
    if not underway(rows):return math.inf
    item=ledger(rows).get(track(rows))
    if phase=='check' and (not item or item['status']=='finished'):
        raise ValueError('已完成题的追加复算须用 run --phase check --plan 原计划编号。请查看 status 的 completed。')
    require(item and item['status']!='finished','当前无可执行候选。查看 status 和 recall')
    b=balance(cfg,rows)
    if phase in ('baseline','explore'):
        require(not any(e['type']=='freeze' for e in work(rows)),'本题已冻结，不再调参。另一个问题需要新的确认数据')
        early=item['status'] in ('pilot','challenge')
        require(not early or phase=='explore','初试记 explore。审查通过再执行 baseline')
        cap=b['pilot_cap_seconds' if early else 'validation_cap_seconds']
        require(cap>.05,'已达到探索上限，保留确认与复算额度')
        return cap
    require(item['status']=='validate','尚未通过初试与拒稿审查')
    if phase=='confirm':
        require(b['left']['runs']>=2,'请预留一次独立复算')
        return b['left']['seconds']*.85
    require(any(e['type']=='run' and e['phase']=='confirm' and e['status']=='ok' for e in work(rows)),
            '复算前需有成功的确认，开发期对照用 explore')
    return math.inf

def verify_test(p,spec):
    keys={'script','inputs','args','metric','op','threshold','timeout','paired'}
    require(isinstance(spec,dict) and set(spec)<=keys,'test 仅接受小试脚本、输入、参数、指标、比较符、阈值、超时与 paired')
    path=text(spec.get('script'),'test.script')
    entry=inside(p,path)
    require(entry.suffix.lower()=='.py' and entry.relative_to(p).parts[0]=='src','小试入口放在项目 src/ 下')
    text(spec.get('metric'),'test.metric',160)
    require(spec.get('op') in OPS,'test.op 请选择 >、>=、< 或 <=')
    number(spec.get('threshold'),'test.threshold')
    if 'timeout' in spec:require(number(spec['timeout'],'test.timeout')>.05,'test.timeout 太小')
    params=spec.get('args',[])
    require(isinstance(params,list) and all(isinstance(x,str) and not x.lower().startswith(
        ('--token','--password','--api-key','--secret')) for x in params),'参数必须是无凭据的字符串列表')
    data=spec.get('inputs',[])
    require(isinstance(data,list) and all(isinstance(x,str) for x in data),'test.inputs 须为文件列表')
    pilots.verify(spec)
    stamps=evidence(p,[path]+data)
    return stamps

def resume_after_finish(p,cfg,rows,reason):
    state=guidance(cfg,rows)
    require(state and state['action'] in ('done','resume'),'只有已完成且尚未接续的发现课题才能用此入口')
    allowed_seconds(cfg,rows,'focus')
    b=state['budget']
    require(room_for_next(b,state['queued']),'没有可用的备选或剩余探索、审查额度')
    from journal import summary
    require(not summary(p,cfg,rows,True)['integrity_issues'],'先解决原课题的完整性问题')
    add(p,cfg,rows,dict(type='resume_queue',completed=state['active'],text=text(reason,'继续备选的用户依据')))
    return dict(previous_finished=state['active'],**advance(p,cfg,rows))

def advance(p,cfg,rows):
    require(underway(rows),'还没有候选，先提交 ideas')
    state=guidance(cfg,rows)
    if state['action']!='advance':return {'activated':None}
    ident=state['queued'][0]
    item=ledger(rows)[ident]
    opt=item['card']
    retractable(rows,item['sources'])
    require(not changes(p,item['evidence']),'选题证据已变化，请先修复')
    allowed_seconds(cfg,rows,'focus')
    proposal=dict(options=[{k:opt[k] for k in FIELDS}],selected=1,
                  reason=opt['why'],sources=item['sources'],files=list(item['evidence']))
    choice=choose(p,cfg,rows,proposal,idea_id=ident)
    return dict(activated=ident,focus=choice['focus'])

def ideas(p,cfg,rows,file,adopt=False):
    batch=load(inside(p,file))
    require(isinstance(batch,dict) and set(batch)<={'lens','basis','options','sources','files','from_domain','assumption'},
            '批次字段可用 lens、basis、options、sources、files、from_domain、assumption')
    require(not limits(cfg,rows)['pending'],'先核实未结运行')
    allowed_seconds(cfg,rows,'focus')
    require(cfg.get('mode')!='fixed','用户固定的课题不能自动换题。按原题检验并报告')
    old=not underway(rows) and (cfg.get('protocol',1)<3 or any(e['type'] in ('focus','freeze') for e in rows))
    if old:require(adopt,'旧研究接入前先复核已用数据及当前计划。确认要切换才加 --adopt')
    if underway(rows):require(guidance(cfg,rows)['action']=='generate','先完成当前小试、处理候补或按剩余预算交付')
    b=balance(cfg,rows)
    require(b['pilot_cap_seconds']>.05 and b['left']['batches']>0,'探索额度或候选批数已用完，保留确认和复算')
    basis=text(batch.get('basis'),'本批依据')
    kind=batch.get('lens')
    require(kind in LENSES,'lens 请选择 '+', '.join(LENSES))
    extra={}
    if kind=='transfer':
        for key in ('from_domain','assumption'):extra[key]=text(batch.get(key),key)
    sources=batch.get('sources',[])
    retractable(rows,sources)
    files=evidence(p,batch.get('files',[]))
    require(sources or files,'至少给出一个已登记的文献来源或本地依据文件')
    if kind=='anomaly':
        require(any(e.get('signal') for e in rows) or files,'异常线索要能追到实际观察或复核文件')
    opts=batch.get('options')
    require(isinstance(opts,list) and 1<=len(opts)<=3,'每批 1 到 3 个候选，可全部淘汰')
    book=ledger(rows)
    seen={key_of(x['card']['question']):i for i,x in book.items()}
    for ev in rows:
        if ev['type']=='focus' and not ev.get('idea_id'):
            for o in ev['options']:seen[key_of(o['question'])]=ev['id']
    cards=[];near=[]
    for idx,raw in enumerate(opts):
        require(isinstance(raw,dict) and set(raw)<=set(FIELDS)|{'why','drop','risk','control','test','revision','change'},'候选字段不符，见 references/discovery.md')
        card={k:text(raw.get(k),k) for k in (*FIELDS,'risk','control','why')}
        require(normalized(card['prediction'])!=normalized(card['rival']),'竞争解释必须有不同预测')
        require(normalized(card['risk'])!=normalized(card['control']),'拒稿理由与修补对照不能相同')
        name=key_of(card['question'])
        ident='I%03d'%(len(book)+1+idx)
        if 'revision' in raw or 'change' in raw:
            parent=text(raw.get('revision'),'revision')
            require(parent in book and book[parent]['status'] in ('rejected','parked'),'只可修订已淘汰或暂存的候选')
            require(seen.get(name,parent)==parent,'修订编号与重复的题目不匹配')
            card.update(revision=parent,change=text(raw.get('change'),'说明新数据、机制或对照改变了什么'))
            prev=book[parent]['card']
            require(any(normalized(card[k])!=normalized(prev[k]) for k in ('probe','gap','prediction','rival','reject_if')),
                    '修订需改变实际检验条件，不能只换措辞')
        else:
            require(name not in seen,'历史或本批已有同题 '+seen.get(name,'')+'。有实质变化才填写 revision 和 change')
            for check,oid in seen.items():
                if len(name)>=7 and SequenceMatcher(None,name,check,autojunk=False).ratio()>=.80:
                    near.append([ident,oid])
        require(all(name!=key_of(x['question']) for x in cards),'本批存在重复候选')
        seen[name]=ident
        card['id']=ident
        if 'drop' in raw:
            require('test' not in raw,'已淘汰项不应附带要执行的 test')
            card['drop']=text(raw['drop'],'drop')
        if 'test' in raw:
            card['pinned']=verify_test(p,raw['test'])
            card['test']=raw['test']
        cards.append(card)
    bid='B%03d'%(1+sum(e['type']=='batch' for e in rows))
    event=dict(type='batch',id=bid,lens=kind,ideas=cards,sources=sources,files=files,
               text=basis,near=near,adopted=old,**extra)
    add(p,cfg,rows,event)
    return dict(batch=bid,candidates=[c['id'] for c in cards],check_similarity=near,**advance(p,cfg,rows))

def signal_value(value):
    require(isinstance(value,dict) and set(value)=={'observation','alternative','test'},
            'signal 需给出 observation、alternative 和 test')
    return {k:text(v,k,1200) for k,v in value.items()}

def record_verdict(p,cfg,rows,obj,*,automatic=False,paired=None):
    allowed={'idea','outcome','reason','run','files','sources','signal','objection','response'}
    require(isinstance(obj,dict) and set(obj)<=allowed,'judge 字段不符，见 references/discovery.md')
    require(not limits(cfg,rows)['pending'],'先核实未结运行')
    ident=text(obj.get('idea'),'idea')
    require(ident==track(rows),'裁决仅适用于当前候选，先用 status 确认编号')
    item=ledger(rows)[ident]
    action=obj.get('outcome')
    require(action in ('drop','park','deepen','signal','finish') or (automatic and action=='pass'),'未知裁决')
    require(item['status']!='finished','已复核的题保留原状态，用户明确要求继续才用 advance --after-finish')
    run_id=obj.get('run')
    branch=work(rows)
    executed=[e for e in branch if e['type']=='run']
    hit=next((r for r in executed if r['id']==run_id),None)
    if run_id:require(hit,'运行不属于当前选题或未结束')
    sources=obj.get('sources',[])
    retractable(rows,sources)
    data=evidence(p,obj.get('files',[]))
    require(hit or sources or data,'裁决需指向实际运行、原文或可检查的本地证据')
    if hit:
        require(not changes(p,hit['outputs']),'裁决所引运行的原始记录已变化')
        if hit['status']!='ok' or any(e['type']=='screen_error' and e['run']==run_id for e in branch):
            require(action=='park','运行故障不能判定为科研失败，只能先修复，或 park 记录阻碍')
    reason=text(obj.get('reason'),'reason')
    extra={}
    test=item['card'].get('test',{})
    if not automatic and 'paired' in test and item['status']=='pilot' and hit and action in ('drop','deepen'):
        # A repaired pilot uses a new run. Reapply the original rule before accepting its result.
        info=next(e for e in branch if e['type']=='run_start' and e['id']==run_id)
        require(info['phase']=='explore' and executed[-1]['id']==run_id,'修复后引用最新的开发小试')
        locked=item['card']['pinned']
        require(all(info['inputs'].get(k)==v for k,v in locked.items() if k!=inside(p,test['script']).relative_to(p).as_posix()),
                '配对小试修复后仍需登记原输入。改变样本须另开修订候选')
        path='runs/'+run_id+'/'+info['output']
        require(path in hit['outputs'],'配对小试须引用登记结果')
        expected,paired=pilots.evaluate(test,pilots.read_result(inside(p,path)))
        require(expected==('pass' if action=='deepen' else 'drop'),'修复后与原筛选规则冲突，先 park 记录局限或条件差异')
    if paired is not None:extra['paired']=paired
    if 'signal' in obj:
        require(data or (hit and hit['status']=='ok'),'异常须关联有效观察')
        extra['signal']=signal_value(obj['signal'])
    require(action!='signal' or 'signal' in extra,'缺少 signal')
    if action in ('deepen','finish'):
        require(not any(changes(p,e.get(key,{})) for e in branch for key in ('outputs','locked','inputs','files')),'先复核已变化的题目证据')
        require(hit and hit['status']=='ok','需要当前题成功运行的原始证据')
        require(not changes(p,item['evidence']),'立项依据已修改')
        retractable(rows,item['sources'])
        for n in ('objection','response'):extra[n]=text(obj.get(n),n)
        require(normalized(extra['objection'])!=normalized(extra['response']),'请具体回答最强拒稿理由')
    if action=='deepen':
        if cfg.get('paper_workflow'):
            require(any(e['type']=='source' and e['depth'] in ('full','primary') and e['id'] in sources
                        for e in live(rows)),'加大投入前在 judge 的 sources 登记最近邻一手依据，并解释与原问题的差别')
        if cfg.get('checks_version'):
            from direction import guard
            decision=guard(cfg,rows,'deepen')
            require(decision['source'] in sources,'须包含匿名比较的原文依据')
            extra['direction']=decision['value']
        require(item['status'] in ('pilot','challenge') and hit['phase']=='explore','选用本题的一次成功小试')
        require(executed[-1]['id']==run_id,'请先解释或修复最近运行，按本题最新结果裁决')
        allowed_seconds(cfg,rows,'focus')
        require(balance(cfg,rows)['validation_cap_seconds']>.05,'深入验证额度不足')
    if action=='finish':
        require(item['status']=='validate' and hit['phase']=='check' and guidance(cfg,rows)['action']=='review',
                '完成需要本题基线、冻结确认和之后的复算')
        agreement=guidance(cfg,rows).get('agreement',{})
        require(agreement.get('run')==run_id and agreement.get('status') in ('match','legacy'),'必须引用最近确认之后通过的独立复算')
        if cfg.get('paper_workflow'):
            require(agreement.get('status')=='match' and not any(e['type']=='gap' for e in branch),'先核对本题主指标与未结缺口')
        require(any(e['type']=='review' and e['seq']>hit['seq'] for e in branch),'复算之后保留真实的书面审查记录')
        require(any(e['type']=='claim' and e['level']=='observed' and e['files'] for e in branch),'缺少有依据的观察主张')
        require(any(e['type']=='ai' for e in live(rows)),'缺少 AI 用途与复核记录')
        from journal import summary
        require(not summary(p,cfg,rows,True)['integrity_issues'],'证据完整性检查未通过')
        # One durable verdict both preserves this result and releases the active focus.
        # If interrupted before choose(), status will point to advance or generate.
        if continuous(cfg,rows) and room_for_next(balance(cfg,rows),any(x['status']=='queued' for x in ledger(rows).values())):
            extra['resume_search']=True
    vid='J%03d'%(1+sum(e['type']=='verdict' for e in rows))
    add(p,cfg,rows,dict(type='verdict',id=vid,idea=ident,outcome=action,reason=reason,run=run_id,
                      sources=sources,files=data,automatic=automatic,text=ident+' · '+action+' · '+reason,**extra))
    more={}
    if action in ('drop','park') or extra.get('resume_search'):
        try:
            more=advance(p,cfg,rows)
        except (ValueError,OSError) as exc:
            # The decision remains durable even when the following choice is unavailable.
            raise ValueError(f'{vid} 已登记，禁止重复裁决。请检查候补、时钟与剩余额度后再 advance。{exc}') from exc
    if action=='finish':more['continued']=bool(extra.get('resume_search'))
    return dict(verdict=vid,idea=ident,outcome=action,**more)

def screen(p,cfg,rows,ids):
    """Run only explicitly selected, reviewed and unchanged pilot scripts. No shell or remote execution."""
    import execute
    require(underway(rows) and ids,'请给出已审阅的候选编号')
    g=guidance(cfg,rows)
    require(g['action']=='screen','当前不是自动小试步骤，请先看 status')
    order=[g['active']]+g['queued']
    require(order[:len(ids)]==ids,'仅按已审阅的队列前缀执行，先核对编号和顺序')
    items=ledger(rows)
    for i in ids:
        opt=items[i]['card']
        require('test' in opt and not changes(p,opt['pinned']),i+' 缺少已锁定的小试或输入/脚本有变化')
        require(not changes(p,items[i]['evidence']),i+' 立项证据有变化')
        retractable(rows,items[i]['sources'])
    completed=[]
    def halt(record,error):
        record.update(screen_error=str(error),outcome='inspect')
        add(p,cfg,rows,dict(type='screen_error',run=record['run'],idea=record['idea'],
                            text='小试输出不符 · '+str(error)[:600]))
    for i in ids:
        step=guidance(cfg,rows)
        if step['active']!=i or step['action']!='screen':break
        opt=items[i]['card'];spec=opt['test']
        require(verify_test(p,spec)==opt['pinned'],i+' 小试文件有变化')
        args=SimpleNamespace(phase='explore',script=spec['script'],args=spec.get('args',[]),result='result.json',
                             input=spec.get('inputs',[]),timeout=spec.get('timeout'),plan=None,pinned=opt['pinned'])
        result=execute.run(p,cfg,rows,args)
        record=dict(idea=i,**result)
        completed.append(record)
        if result['status']!='ok':break
        try:
            file=inside(p,'runs/'+result['run']+'/result.json')
            trial=None
            if 'paired' in spec:
                value=pilots.read_result(file)
                status,trial,detail,signal=pilots.decision(spec,value)
                actual=trial['mean']
                record['paired']=trial
            else:
                value=load(file)
                require(isinstance(value,dict),'小试 JSON 顶层需为对象')
                actual=number(value.get(spec['metric']),spec['metric'])
                status='pass' if OPS[spec['op']](actual,spec['threshold']) else 'drop'
                detail=f"{spec['metric']} = {actual}，预设门槛 {spec['op']} {spec['threshold']}。仅用于开发筛选。"
                signal=None
            verdict=dict(idea=i,run=result['run'],outcome=status,reason=detail)
            if 'astra_signal' in value:signal=signal_value(value['astra_signal'])
            if signal:verdict['signal']=signal
        except (OSError,TypeError,ValueError,OverflowError) as error:
            halt(record,error)
            break
        decision=record_verdict(p,cfg,rows,verdict,automatic=True,paired=trial)
        record.update(measurement=actual,**{k:v for k,v in decision.items() if k!='idea'})
        if status=='pass':break
    return dict(trials=completed)

def recall(p,rows,query=None,related=False,*,idea=None,limit=None,before=None):
    """Local memory, re-derived from verifiable project journals. Never read other roots."""
    require(limit is None or 1<=limit<=100,'--limit 接受 1 至 100')
    require(before is None or (idea is not None and before>0),'--before 需要 --idea 与正整数序号')
    if idea is not None:
        require(not related and query is None,'--idea 仅限本项目，不与 --query 或 --related 混用')
        return trail.timeline(rows,ledger(rows),idea,limit,before)
    projects=[(p,rows)]
    skipped=0
    if related:
        require(query,'跨项目检索请指定 --query，只在同一 research 根目录查找')
        for folder in sorted(p.parent.glob('ar-*')):
            if folder==p or folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():continue
            if not folder.is_dir() or not (folder/PROJECT).is_file():continue
            try:_,events=read_project(folder)
            except (ValueError,KeyError,OSError,TypeError,RuntimeError):skipped+=1;continue
            projects.append((folder,events))
    return dict(**trail.search(projects,p,query,limit,ledger,key_of),skipped=skipped)
