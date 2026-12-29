"""Run a reviewed Python experiment locally. No shell, scheduler, model launching or external API."""
from __future__ import annotations
import os, platform, shutil, subprocess, sys, time, json, math
from pathlib import Path
from journal import (sha,load,now,inside,changes,evidence,require,text,add,limits,write_json,normalized,
                     obj_hash)
from protocol import validate_design,allowed_seconds,current_focus
import quality

def freeze(p,cfg,rows,file):
    from discovery import guard_freeze
    guard_freeze(cfg,rows)
    source=inside(p,file)
    plan=load(source)
    require(isinstance(plan,dict),'计划应为 JSON 对象')
    for key in ('question','baseline','metric','split','stop','holdout','evaluator'):
        text(plan.get(key),key)
    require(isinstance(plan.get('args',[]),list) and all(isinstance(z,str) for z in plan.get('args',[])),'计划中的 args 必须是字符串数组')
    modern=cfg.get('protocol',1)>=2 or any(r['type']=='batch' for r in rows)
    design=validate_design(dict(cfg,protocol=3) if modern else cfg,plan)
    target=plan['evaluator']
    require(inside(p,target).suffix.lower()=='.py','评价脚本请选择项目内的 .py 文件')
    data=plan.get('inputs')
    require(isinstance(data,list)and data,'列出确认所用输入文件或独立评分端的封存清单')
    deps=plan.get('dependencies',[])
    require(isinstance(deps,list),'dependencies 应为项目内脚本、配置或环境清单的路径数组')
    data_map=evidence(p,data)
    dependency_map=evidence(p,[target]+deps)
    require(not set(data_map.values()).intersection(dependency_map.values()),'确认输入和代码依赖不能混用')
    locked={**data_map,**dependency_map}
    data_hashes=sorted(set(data_map.values()))
    identity=obj_hash([normalized(plan['holdout']),data_hashes])
    if modern:
        for prev in rows:
            if prev['type']=='run_start' and prev['phase'] in ('baseline','explore','check'):
                require(not set(data_hashes).intersection(prev['inputs'].values()),'确认数据与已登记的开发或复算输入重合。请使用未查看的独立数据')
            if prev['type']=='run':
                require(not set(data_hashes).intersection(prev['outputs'].values()),'已有实验输出不能充作独立的确认输入')
    for r in rows:
        if r['type']=='freeze':
            require(r['plan_hash']!=obj_hash([plan,locked]),'该版本已经冻结，可继续使用 '+r['id'])
    split=quality.split_check(p,rows,data_map,plan.get('split_keys'),full=bool(cfg.get('paper_workflow')))
    audit=quality.assess(p,cfg,rows,plan,(current_focus(rows) or {}).get('id'))
    if audit and audit['precision']['kind']=='paired':
        require(audit['precision']['planned_pairs']<=(split['groups'] or split['samples']),'独立单位数量不足，不能用同一组内的重复行充数')
    require(not changes(p,locked),'核查期间输入发生变化')
    ident='P%03d'%(1+sum(r['type']=='freeze' for r in rows))
    directory=inside(p,'plans/'+ident,exists=False);directory.mkdir(parents=True,exist_ok=False)
    dest=directory/'plan.json'
    shutil.copyfile(source,dest)
    require(load(dest)==plan,'计划在冻结过程中变化')
    meta=dict(type='freeze',id=ident,question=plan['question'],files=evidence(p,[dest.relative_to(p).as_posix()]),
          evaluator=inside(p,target).relative_to(p).as_posix(),locked=locked,holdout=plan['holdout'],identity=identity,
          data_hashes=data_hashes,design_recorded=design,plan_hash=obj_hash([plan,locked]),split=split,audit=audit,
          focus_id=(current_focus(rows) or {}).get('id'))
    write_json(directory/'locked.json',meta)
    add(p,cfg,rows,meta)
    return {'plan':ident,'frozen_files':list(locked),'design_recorded':design,'origin':str(dest),'split':split,'audit':audit,
            'scope':'本机快照。字段和哈希不能证明采样独立、精度充分或此前未见过测试集。'}

def time_used(limits_now):
    remain=limits_now['limit']['seconds']-limits_now['used']['seconds']
    require(remain>.05,'本地运行时间已用完')
    return remain

def completed_check(p,cfg,rows,args):
    """An explicit check of a closed branch does not make that branch active again."""
    if args.phase!='check' or not args.plan:return {}
    from discovery import ledger,guidance
    plan=next((e for e in rows if e['type']=='freeze' and e['id']==args.plan),None)
    track=(plan or {}).get('focus_id')
    if not track:return {}
    item=next((v for v in ledger(rows).values() if v['track']==track and v['status']=='finished'),None)
    if not item:return {}
    action=guidance(cfg,rows)['action']
    require(action in ('done','report'),'请先完成当前分支，在收尾阶段按原计划复查已完成题')
    confirm=next((r for r in rows if r['type']=='run' and r['phase']=='confirm' and r['status']=='ok'
                  and r.get('focus_id')==track and r.get('plan')==args.plan),None)
    require(confirm,'该计划没有已成功确认的运行')
    from journal import summary
    require(not summary(p,cfg,rows,True)['integrity_issues'],'先核对已完成项目的证据完整性')
    return dict(focus_id=track,recheck_of=item['card']['id'],confirmation=confirm['id'])

def run(p,cfg,rows,args):
    phase=args.phase
    modern=cfg.get('protocol',1)>=2 or any(r['type']=='batch' for r in rows)
    hist=limits(cfg,rows)
    require(not hist['pending'],'有未结运行，先核实进程与输出，再使用 interrupt 记为中断')
    require(hist['used']['runs']<hist['limit']['runs'],'执行次数已用完')
    if phase=='explore':require(hist['used']['rounds']<hist['limit']['rounds'],'探索次数已用完')
    remaining=min(time_used(hist),allowed_seconds(cfg,rows,phase))
    from discovery import running_limit
    recheck=completed_check(p,cfg,rows,args)
    timeout=min(remaining,args.timeout or remaining,remaining if recheck else running_limit(cfg,rows,phase))
    require(math.isfinite(timeout) and timeout>.05,'运行时限应大于 0.05 秒')
    code=inside(p,args.script)
    require(code.suffix.lower()=='.py','只支持项目内已审阅的 Python 入口')
    code_rel=code.relative_to(p).as_posix()
    params=list(args.args)
    if params[:1]==['--']:params=params[1:]
    require(not any(x.lower().startswith(('--token','--password','--api-key','--secret')) for x in params),'不要把凭据放入命令或实验日志')
    result_file=Path(args.result)
    output_name=result_file.as_posix()
    require(output_name not in {'run.json','stdout.txt','stderr.txt','entry.py'} and output_name not in ('.','..'),'结果名与内部记录冲突')
    locked=evidence(p,args.input or [])
    if modern and phase in ('baseline','explore'):
        require(not args.plan,'开发阶段不能读取冻结确认计划。只传开发输入')
        reserved={digest for e in rows if e['type']=='freeze' for digest in e['data_hashes']}
        require(not reserved.intersection(locked.values()),'开发输入与已冻结的确认集重合，请隔离两者')
        for keys in {tuple(sorted((e.get('split') or {}).get('keys',{}).items())) for e in rows if e['type']=='freeze'}:
            quality.split_check(p,rows,locked,dict(keys),reverse=True)
    if args.plan:
        plan=next((r for r in rows if r['type']=='freeze' and r['id']==args.plan),None)
        require(plan,'找不到冻结计划')
        require(not changes(p,{**plan['locked'],**plan['files']}),'冻结的评价脚本、计划或数据已经变化，停止执行')
        if recheck:
            # Only a verbatim replay of the frozen evaluator, or a check tied to its raw output.
            target=next(r for r in rows if r['type']=='run_start' and r['id']==recheck['confirmation'])
            raw='runs/'+target['id']+'/'+target['output']
            if code_rel==plan['evaluator']:
                require(not (set(locked)-set(plan['locked'])) and params==target['args'],
                        '复跑已完成的评价入口时须使用原参数和冻结输入')
            else:
                require(raw in locked,'独立复算必须通过 --input 登记原确认输出 '+raw)
                unrelated={h for r in rows if r.get('focus_id')!=recheck['focus_id'] and r['type'] in ('run','freeze')
                           for h in (list(r.get('outputs',{}).values())+r.get('data_hashes',[]))}
                require(not {h for k,h in locked.items() if k!=raw}.intersection(unrelated),'不能跨分支混用确认数据或运行输出')
        elif phase=='check' and (current_focus(rows) or {}).get('idea_id'):
            require(plan.get('focus_id')==current_focus(rows)['id'] and any(e.get('plan')==args.plan and e['type']=='run' and e['phase']=='confirm' and e['status']=='ok' for e in rows),'复算计划须指向当前问题已执行的确认')
        if phase=='confirm':
            require(plan.get('focus_id')==(current_focus(rows) or {}).get('id'),'确认计划不属于当前问题，请冻结与新问题一致的方案')
            require(not (set(locked)-set(plan['locked'])),'确认不得追加未冻结的输入，请先补齐计划')
        locked.update(plan['locked'])
    if phase=='confirm':
        require(args.plan,'确认运行需要 --plan P编号')
        require(code_rel==plan['evaluator'],'确认运行必须使用冻结的评价入口')
        require(params==load(inside(p,'plans/'+args.plan+'/plan.json')).get('args',[]),'命令参数与冻结计划不符')
        quality.split_check(p,rows,[k for k,h in plan['locked'].items() if h in plan['data_hashes']],
                            (plan.get('split') or {}).get('keys'),full=bool(cfg.get('paper_workflow')))
        earlier={r['plan'] for r in rows if r['type']=='run_start' and r['phase']=='confirm'}
        for r in rows:
            if modern and r['type']=='run_start' and r['phase']!='confirm':
                require(not set(plan['data_hashes']).intersection(r['inputs'].values()),'已在其他运行中使用确认输入，不再视为独立确认')
            if r['type']=='freeze' and r['id'] in earlier:
                overlap=bool(set(plan['data_hashes']).intersection(r['data_hashes'])) if modern else r['data_hashes']==plan['data_hashes']
                require(normalized(r['holdout'])!=normalized(plan['holdout']) and not overlap,
                        '此确认集已有执行记录。重现请记为 check，不能视为新的独立确认。')
    count=len([r for r in rows if r['type']=='run_start'])
    ident='R%03d'%(count+1)
    directory=inside(p,'runs/'+ident,exists=False)
    result=inside(directory,output_name,exists=False)
    require(result_file.parts[0].casefold() not in {'run.json','stdout.txt','stderr.txt','entry.py'},'输出名称与运行记录冲突')
    require(result!=directory,'结果应为文件')
    timeout=min(timeout,allowed_seconds(cfg,rows,phase))
    directory.mkdir(parents=True,exist_ok=False)
    (result.parent).mkdir(parents=True,exist_ok=True)
    shutil.copyfile(code,directory/'entry.py')
    entry_hash=sha(directory/'entry.py')
    expected=getattr(args,'pinned',None)
    if expected is not None and {**locked,code_rel:entry_hash}!=expected:
        (directory/'entry.py').unlink()
        directory.rmdir()
        raise ValueError('小试脚本或输入在准备执行时发生变化，停止运行')
    descriptor=dict(id=ident,phase=phase,started=now(),script=code_rel,script_hash=entry_hash,
                python=sys.executable,version=platform.python_version(),platform=platform.platform(),
                args=params,plan=args.plan,inputs=locked,timeout=timeout,output=output_name,**recheck)
    add(p,cfg,rows,dict(type='run_start',**descriptor))
    write_json(directory/'run.json',descriptor)
    env={**os.environ,'ASTRA_RUN_DIR':str(directory),'ASTRA_PROJECT':str(p),'ASTRA_RESULT':str(result),
         'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'}
    start=time.monotonic()
    status='error';reason='';returncode=None;outputs={}
    try:
        timeout=min(timeout,allowed_seconds(cfg,rows,phase))
        with (directory/'stdout.txt').open('wb') as stdout, (directory/'stderr.txt').open('wb') as stderr:
            proc=subprocess.run([sys.executable,'-B','-u',str(code),*params],shell=False,cwd=p,env=env,stdin=subprocess.DEVNULL,
                                stdout=stdout,stderr=stderr,timeout=timeout,check=False)
        returncode=proc.returncode
        if proc.returncode!=0:status='failed';reason=f'进程返回 {returncode}，见 stderr.txt'
        elif not result.is_file() or result.stat().st_size==0:status='missing_output';reason='未写非空的指定结果文件'
        elif sha(code)!=entry_hash or changes(p,locked):status='input_drift';reason='运行期间脚本或输入发生变化'
        else:
            inside(directory,output_name)
            if result.suffix.lower()=='.json':
                def reject(s):raise ValueError('非有限数字 '+s)
                res=json.loads(result.read_text(encoding='utf-8-sig'),parse_constant=reject)
                require(res is not None and res not in ({},[],'') ,'结果 JSON 为空')
                json.dumps(res,allow_nan=False)
            outputs=evidence(p,[result.relative_to(p).as_posix(),(directory/'entry.py').relative_to(p).as_posix()])
            status='ok'
    except subprocess.TimeoutExpired:status='timeout';reason=f'达到 {timeout:.2f} 秒，已停止直接启动的进程'
    except KeyboardInterrupt:status='interrupted';reason='收到中断'
    except (OSError,ValueError,RuntimeError) as exc:reason=str(exc)[:500]
    elapsed=round(time.monotonic()-start,4)
    end=dict(id=ident,phase=phase,plan=args.plan,status=status,reason=reason,returncode=returncode,
             seconds=elapsed,outputs=outputs,finished=now(),**recheck)
    if phase=='check' and status=='ok':
        focus=recheck.get('focus_id',(current_focus(rows) or {}).get('id'))
        end['agreement']=quality.reconcile(p,rows,descriptor,result,focus)
        if end['agreement']['status']=='mismatch':
            reason='确认与复算数值不符，请检查统计口径、单位或实现，不能结题。'
            end['reason']=reason
    write_json(directory/'run.json',{**descriptor,**end})
    add(p,cfg,rows,dict(type='run',**end))
    return {'run':ident,'result':str(result)if status=='ok'else None,'status':status,'reason':reason,
            'seconds':elapsed,'record':str(directory/'run.json'),'verified':False,
            **({'agreement':end['agreement']} if 'agreement' in end else {}),**recheck}

def interrupt(p,cfg,rows,ident,reason):
    state=limits(cfg,rows)
    require(ident in state['pending'],'该执行并非未完成状态')
    start=next(e for e in rows if e['type']=='run_start' and e['id']==ident)
    # Without a reliable end time, reserve the full timeout. Never reclassify it as success.
    original={k:start[k] for k in ('focus_id','recheck_of','confirmation') if k in start}
    add(p,cfg,rows,dict(type='run',id=ident,phase=start['phase'],plan=start.get('plan'),status='interrupted',**original,
                       seconds=start['timeout'],reason=text(reason),outputs={},finished=now()))
    return dict(interrupted=ident,reserved_seconds=start['timeout'])
