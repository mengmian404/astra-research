"""Local CLI used by $astra-research. Each task continues inside the current Codex conversation."""
from __future__ import annotations
import argparse,sys,os,math
from pathlib import Path
from journal import (VERSION,PROJECT,LOG,DEFAULTS,KIND,read_project,workspace,add,lock,directory,records,
                     text,require,limits,render,input_obj,summary,say,inside)
import execute
import protocol
import discovery

def budget_options(q):
    for name in (*DEFAULTS,'batches'):q.add_argument('--'+name,type=int)
def budget(a):
    updates={k:getattr(a,k) for k in (*DEFAULTS,'batches') if getattr(a,k,None) is not None}
    for k,v in updates.items():require(v>0 or (v==0 and k in ('rounds','reviews','runs')),f'预算值无效 · {k}')
    return updates

def timing_options(q):
    q.add_argument('--wall-seconds',type=int,help='Total task seconds from the original start, including preparation')
    q.add_argument('--reserve-seconds',type=int,help='Reserve the end of this task for confirmation, checks and delivery')

def discovery_options(q):
    g=q.add_mutually_exclusive_group()
    g.add_argument('--until-reserve',dest='until_reserve',action='store_true',
                   help='Keep exploring after verified results until the reserve (new discover projects default)')
    g.add_argument('--stop-after-first',dest='until_reserve',action='store_false',
                   help='Stop the queue after the first fully verified result')
    q.set_defaults(until_reserve=None)

def parser():
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    cli.add_argument('--version',action='version',version=VERSION)
    sub=cli.add_subparsers(dest='action',required=True)
    def project(name,description):
        q=sub.add_parser(name,help=description,allow_abbrev=False)
        q.add_argument('--project',type=Path,required=True,help='Path returned by start')
        return q
    q=sub.add_parser('start',help='Create or resume a workspace, without starting another model',allow_abbrev=False)
    source=q.add_mutually_exclusive_group(required=True)
    source.add_argument('--topic');source.add_argument('--topic-file',type=Path)
    q.add_argument('--root',type=Path,default=None)
    q.add_argument('--venue',default='ICML 2027');q.add_argument('--kind',choices=KIND,default='auto')
    q.add_argument('--mode',choices=('discover','fixed'),help='Default discover for new empirical/auto projects, fixed for theory/survey')
    q.add_argument('--new',action='store_true');budget_options(q);timing_options(q);discovery_options(q)
    q.add_argument('--paper-workflow',action='store_true',help='Use calibrated experimental and contribution checks for a new manuscript project')
    q.add_argument('--started-at',help='Timezone-aware task start (ISO 8601). Resume always uses the recorded start')
    q=sub.add_parser('list',help='List the research folders under one root')
    q.add_argument('--root',type=Path,default=None)
    project('status','Read current state without writes')
    project('check','Verify hashes, evidence coverage and unresolved work')
    q=project('record','Register a JSON object or list of notes, sources, claims, corrections or reviews')
    q.add_argument('--file',required=True,help='JSON path relative to caller, or - for UTF-8 stdin')
    q=project('note','Short checkpoint')
    q.add_argument('--text',required=True);q.add_argument('--next')
    q.add_argument('--type',choices=['note','decision','ai','gap'],default='note')
    q=project('ideas','Register 1-3 grounded questions, rank them in file order and prepare the first surviving pilot')
    q.add_argument('--file',required=True)
    q.add_argument('--adopt',action='store_true',help='Explicitly adopt the discovery protocol in an existing v1/v2 or manual study')
    q=project('advance','Recover a registered queue without executing any code, or explicitly continue after finishing')
    q.add_argument('--after-finish',action='store_true')
    q.add_argument('--reason',help='Why the user wants to continue after the current result')
    q=project('recall','Recall past decisions and signals, including similar questions if requested')
    q.add_argument('--query')
    q.add_argument('--related',action='store_true')
    q.add_argument('--idea',help='Trace this local idea and its revisions, newest records first')
    q.add_argument('--limit',type=int,help='Bound results to 1..100 entries')
    q.add_argument('--before',type=int,help='With --idea, continue before this journal sequence')
    q=project('screen','Test the named, reviewed, pinned local pilots until one survives, or until the approved prefix ends')
    q.add_argument('--allow',nargs='+',required=True,metavar='I001')
    q=project('judge','Record an evidence-linked decision: drop, park, signal, deepen or finish')
    q.add_argument('--file',required=True)
    q=project('focus','Choose or pivot among falsifiable questions inside the same project and budget')
    q.add_argument('--file',required=True,help='Project-relative JSON with options, selected, reason')
    q=project('direction','Blind comparison, then record the value of the next experiment')
    q.add_argument('--file',required=True)
    q=project('freeze','Archive an empirical evaluation plan and the identities of its inputs')
    q.add_argument('--plan',required=True,help='JSON path inside project')
    q=project('run','Execute a reviewed local Python entry point once with a time limit')
    q.add_argument('--script',required=True)
    q.add_argument('--input',action='append',help='Project-relative file to fingerprint, repeatable')
    q.add_argument('--phase',choices=['baseline','explore','confirm','check'],required=True)
    q.add_argument('--plan');q.add_argument('--result',default='result.json')
    q.add_argument('--timeout',type=float,default=None)
    q.add_argument('--effort',help='Predeclare family, purpose and parent of a development run')
    q.add_argument('--scale',action='store_true',help='Require a current continuation decision before a costly experiment')
    q.add_argument('args',nargs=argparse.REMAINDER)
    q=project('interrupt','After verifying the process exited, close an orphaned event as interrupted')
    q.add_argument('--id',required=True);q.add_argument('--reason',required=True)
    q=project('limits','Record an explicit change to the budget or discovery policy');budget_options(q);timing_options(q);discovery_options(q);q.add_argument('--reason',required=True)
    sub.add_parser('doctor',help='Show local helper paths and optional features')
    q=project('gallery','Optional local FigGenie search using an English method brief')
    q.add_argument('--brief',required=True)
    q=project('paper','Prepare a blank local conference template on demand')
    q=project('preflight','Scan a manuscript and start evidence checks. Never runs the submitted TeX')
    q.add_argument('--tex',default='paper/main.tex');q.add_argument('--pdf')
    q.add_argument('--reproduce',help='Run a reviewed, digest-pinned local ZIP recipe in a fresh directory (empirical papers)')
    q.add_argument('--include',action='append',default=[],help='Additional project-relative attachment, repeatable')
    q.add_argument('--focus',action='append',help='Limit the paper to a specific Qxxx, repeatable')
    q.add_argument('--kind',choices=KIND[1:],help='Resolve an auto project to a manuscript type')
    q=project('audit','Resume manuscript checks, or evaluate a completed evidence packet')
    actions=q.add_mutually_exclusive_group()
    actions.add_argument('--file',help='Completed project-relative JSON packet')
    actions.add_argument('--preview',help='Evaluate the same packet and merge findings without spending a review or granting handoff')
    actions.add_argument('--amend',help='Apply reviewed TeX replacements from a project-relative JSON file and require a new scan')
    for cmd,helptext in [('brief','Check the evidence for the proposed contribution before writing'),
                         ('rebuttal','Register author-supplied reviews and prepare an unsigned response worksheet')]:
        q=project(cmd,helptext)
        q.add_argument('--file',required=True,help='Project-relative JSON')
    return cli

def collection(a):
    if a.root is not None:return directory(a.root)
    if os.environ.get('ASTRA_RESEARCH_HOME'):return directory(os.environ['ASTRA_RESEARCH_HOME'])
    cwd=Path.cwd()
    if (cwd/PROJECT).is_file():return directory(cwd.parent)
    if cwd.name.casefold()=='research':return directory(cwd)
    return directory(cwd/'research')

def main():
    a=parser().parse_args()
    if a.action=='doctor':
        import extras
        say(extras.doctor());return 0
    if a.action=='list':
        root=collection(a)
        result=[]
        for p in sorted(root.glob('ar-*/project.json')):
            if p.parent.is_symlink() or getattr(p.parent,'is_junction',lambda:False)():continue
            try:
                meta,events=read_project(p.parent)
                result.append(dict(project=str(p.parent),venue=meta['venue'],topic=meta['topic'],
                                   focus=protocol.describe_focus(events),updated=events[-1]['time']))
            except (OSError,ValueError,KeyError) as e:result.append(dict(project=str(p.parent),error=str(e)))
        say({'root':str(root),'projects':result});return 0
    if a.action=='start':
        topic=a.topic if a.topic is not None else a.topic_file.read_text(encoding='utf-8-sig')
        p,cfg,rows,created=workspace(collection(a),topic,a.venue,a.kind,budget(a),a.new,started_at=a.started_at,
                                     wall_seconds=a.wall_seconds,reserve_seconds=a.reserve_seconds,mode=a.mode,until_reserve=a.until_reserve,
                                     paper_workflow=a.paper_workflow)
        report=summary(p,cfg,rows,not created)
        if a.paper_workflow and not report['paper_workflow']:
            report['workflow_notice']='当前是旧项目，保留原有方案。请按现有证据补审，不能追认事前登记。'
        import extras
        try: tools=extras.doctor()
        except (ValueError,OSError,RuntimeError) as err:tools={'note':'可选工具未查全，继续建项。'+str(err)}
        say(dict(created=created,environment=tools,**report))
        return 3 if report['integrity_issues'] else 0
    p=directory(a.project)
    require((p/PROJECT).is_file() and (p/LOG).is_file(),'找不到研究目录，请先用 list 定位')
    if a.action=='recall':
        _,rows=read_project(p)
        say(discovery.recall(p,rows,a.query,a.related,idea=a.idea,limit=a.limit,before=a.before));return 0
    if a.action in ('status','check'):
        cfg,rows=read_project(p)
        report=summary(p,cfg,rows,a.action=='check')
        say(report)
        return 3 if report['integrity_issues'] else 0
    bad=False
    with lock(p):
        cfg,rows=read_project(p)
        if a.action in ('record','note'):
            if a.action=='note':
                batch={'type':a.type,'text':a.text}
                if a.next:batch['next']=a.next
            else:batch=input_obj(a.file)
            items=records(p,cfg,rows,batch)
            add(p,cfg,rows,*items)
            resp={'recorded':[r['id'] for r in items]}
        elif a.action=='limits':
            b=limits(cfg,rows)
            changes=budget(a)
            require(changes or a.wall_seconds is not None or a.reserve_seconds is not None or a.until_reserve is not None,
                    '指定至少一个预算或接续选项')
            if a.until_reserve is not None:
                require(cfg.get('mode')=='discover' or discovery.underway(rows),'接续设置仅适用于发现项目')
            require('batches' not in changes or 'batches' in b['used'],'尚未接入发现循环')
            new={**b['limit'],**changes}
            require(not b['pending'] and all(new[k]>=b['used'][k] for k in changes),'有未结运行或新上限低于已用额度')
            w=protocol.current_window(cfg,rows)
            if a.wall_seconds is not None or a.reserve_seconds is not None:
                total=a.wall_seconds if a.wall_seconds is not None else w['wall_seconds']
                w=protocol.window(w['started_at'],total,a.reserve_seconds)
            policy={} if a.until_reserve is None else {'until_reserve':a.until_reserve}
            add(p,cfg,rows,dict(type='limits',budget=new,window=w,text=text(a.reason),**policy))
            resp=dict(**limits(cfg,rows),clock=protocol.clock(cfg,rows))
        elif a.action=='ideas':resp=discovery.ideas(p,cfg,rows,a.file,a.adopt)
        elif a.action=='advance':
            if a.after_finish:resp=discovery.resume_after_finish(p,cfg,rows,a.reason)
            else:
                require(a.reason is None,'--reason 仅用于 --after-finish')
                resp=discovery.advance(p,cfg,rows)
        elif a.action=='screen':
            resp=discovery.screen(p,cfg,rows,a.allow)
            bad=any(x['status']!='ok' or x.get('screen_error') for x in resp['trials'])
        elif a.action=='judge':
            from journal import load
            resp=discovery.record_verdict(p,cfg,rows,load(inside(p,a.file)))
        elif a.action=='focus':resp=protocol.focus(p,cfg,rows,a.file)
        elif a.action=='direction':
            import direction
            resp=direction.submit(p,cfg,rows,a.file)
        elif a.action=='freeze':resp=execute.freeze(p,cfg,rows,a.plan)
        elif a.action=='run':
            if a.timeout is not None:require(a.timeout>.05 and math.isfinite(a.timeout),'timeout 的单位是秒且须为正数')
            resp=execute.run(p,cfg,rows,a);bad=resp['status']!='ok'
        elif a.action=='interrupt':resp=execute.interrupt(p,cfg,rows,a.id,a.reason)
        elif a.action in ('preflight','audit'):
            import postdraft
            resp=postdraft.perform(p,cfg,rows,a)
        elif a.action in ('brief','rebuttal'):
            import handoff
            resp=handoff.perform(p,cfg,rows,a)
        else:
            import extras
            resp=extras.perform(p,cfg,rows,a)
        doc=render(p,cfg,rows)
        if cfg.get('checks_version'):
            from direction import state as direction_state
            resp.update(direction=direction_state(cfg,rows))
        if any(r['type']=='draft_scan' for r in rows):
            state=summary(p,cfg,rows)
            resp.update(postdraft=state['postdraft'],next=state['next'])
        say({**resp,'discovery':discovery.guidance(cfg,rows),'clock':protocol.clock(cfg,rows),'progress':str(doc) if doc else '已有手写记录，请查看 events.jsonl','submission':'HOLD'})
    return 4 if bad else 0

if __name__=='__main__':
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf8')
    try:sys.exit(main())
    except (OSError,ValueError,KeyError,RuntimeError,TypeError,OverflowError) as err:
        say({'error':str(err),'submission':'HOLD'});sys.exit(2)
