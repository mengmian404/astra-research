"""Project-local data and history for Astra Research. Standard library only."""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
import uuid
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

VERSION = '3.6.0'
SCHEMA = 'astra-research/1'
KIND = ('auto', 'empirical', 'theory', 'survey')
LOG = 'events.jsonl'
DOC = '研究记录.md'
PROJECT = 'project.json'
SKILL = Path(__file__).resolve().parents[1]
DEFAULTS = dict(seconds=7200, runs=15, rounds=5, reviews=3)
PLACEHOLDER = re.compile(r'^(?:[.\-?…_]+|待填(?:写)?|未知|待定|未填|todo|tbd|fixme|placeholder|n/?a|null|none|--)$', re.I)
def require(test, msg):
    if not test: raise ValueError(msg)
def now():
    return dt.datetime.now().astimezone().isoformat(timespec='seconds')
def text(v, name='text', limit=8192):
    require(isinstance(v,str) and 0 < len(v.strip()) <= limit and not re.search(r'[\x00-\x08\x0b-\x1f\x7f]',v.replace('\r','')) and not PLACEHOLDER.fullmatch(v.strip()), f'缺少有效内容或文本过长 · {name}')
    return v.strip()
def normalized(t):
    return ' '.join(unicodedata.normalize('NFKC',t).split()).casefold()
def dump(x):
    return json.dumps(x, ensure_ascii=False, allow_nan=False, sort_keys=True)
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def obj_hash(x):
    return hashlib.sha256(dump(x).encode('utf8')).hexdigest()
def load(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))
def input_obj(file):
    if str(file)=='-':return json.loads(sys.stdin.buffer.read().decode('utf-8-sig'))
    return load(Path(file))
def put(path, content):
    tmp=path.with_name('.'+path.name+'.'+uuid.uuid4().hex[:8]+'.tmp')
    with tmp.open('x',encoding='utf-8',newline='\n') as f:
        f.write(content)
        f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
def write_json(path,o):
    put(path,json.dumps(o,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
def say(x):
    print(json.dumps(x, ensure_ascii=False,indent=2,allow_nan=False),flush=True)
def directory(p):
    body=Path(p).expanduser().resolve()
    require(not body.is_relative_to(SKILL),'研究结果须放在技能目录之外')
    return body
def inside(base,relative,*,exists=True):
    src=Path(relative)
    require(not src.is_absolute() and not src.drive and not src.root and src.parts and '..' not in src.parts and ':' not in str(src),'请给项目内相对路径')
    dest=base.joinpath(src)
    for node in [dest,*dest.parents]:
        if node==base:break
        require(not node.is_symlink() and not getattr(node,'is_junction',lambda:False)(),f'拒绝链接路径 · {relative}')
    target=dest.resolve()
    require(target!=base and target.is_relative_to(base),'文件越出研究目录')
    if exists:require(target.is_file() and target.stat().st_size>0,f'证据文件不存在或为空 · {relative}')
    return target
def evidence(base, paths):
    require(isinstance(paths,list),'files 应是路径数组')
    result={}
    for name in paths:
        p=inside(base,text(name,'file'))
        rel=p.relative_to(base).as_posix()
        require(rel not in {PROJECT,LOG,DOC,'question.txt','.astra.lock'} and not rel.startswith('.astra'),f'不能用项目管理文件作证据 · {name}')
        result[rel]=sha(p)
    return result
def changes(p,record):
    found=[]
    for fn,value in record.items():
        try:
            # Empty package markers can be imported dependencies. Never relax evidence() at intake.
            source=inside(p,fn,exists=False)
            if not source.is_file() or sha(source)!=value:found.append(fn)
        except (ValueError,OSError):found.append(fn)
    return found

@contextmanager
def lock(folder,timeout=4):
    """Process lock released by the OS, including after a crash."""
    f=inside(folder,'.astra.lock',exists=False)
    with f.open('a+b') as fh:
        if not f.stat().st_size:fh.write(b'0');fh.flush()
        start=time.monotonic()
        while True:
            try:
                fh.seek(0)
                if os.name=='nt':
                    import msvcrt
                    msvcrt.locking(fh.fileno(),msvcrt.LK_NBLCK,1)
                else:
                    import fcntl
                    fcntl.flock(fh.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic()-start>=timeout:raise ValueError('同一项目另有写入或实验正在执行。可用 status 只读查看。')
                time.sleep(.12)
        try:yield
        finally:
            fh.seek(0)
            if os.name=='nt':msvcrt.locking(fh.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(fh.fileno(),fcntl.LOCK_UN)

def read_project(p):
    cfg=load(inside(p,PROJECT))
    require(cfg.get('schema')==SCHEMA,'指定目录不是 Astra Research 项目')
    rows=[]
    raw=inside(p,LOG).read_bytes()
    require(raw.endswith(b'\n'),'日志尾部不完整，请先恢复最后一条完整记录')
    for i,line in enumerate(raw.decode('utf8').split('\n')[:-1],1):
        item=json.loads(line)
        key=item.pop('digest',None)
        expected=rows[-1]['digest'] if rows else obj_hash(cfg)
        require(item.get('seq')==i and item.get('previous')==expected and obj_hash(item)==key,f'配置或日志发生未记录的改动 · 第 {i} 条')
        item['digest']=key
        rows.append(item)
    require(rows and rows[0]['type']=='start','缺少启动记录')
    return cfg,rows

def add(p,cfg,rows,*items):
    buf=[]
    from protocol import current_focus
    current=(current_focus(rows) or {}).get('id')
    for row in items:
        if row['type']=='focus':current=row['id']
        if current and not row.get('recheck_of'):row={**row,'focus_id':current}
        event={**row,'seq':len(rows)+1,'time':now(),'previous':rows[-1]['digest'] if rows else obj_hash(cfg)}
        event['digest']=obj_hash(event)
        if row['type']=='verdict' and (row['outcome'] in ('drop','park') or row.get('resume_search')):current=None
        buf.append(dump(event)+'\n')
        rows.append(event)
    with inside(p,LOG,exists=False).open('ab') as f:
        f.write(''.join(buf).encode('utf8'));f.flush();os.fsync(f.fileno())

def continuous(cfg,rows):
    # No implicit change to the commitments made when a pre-3.0.1 project started.
    return next((r['until_reserve'] for r in reversed(rows)
                 if r['type']=='limits' and 'until_reserve' in r),cfg.get('until_reserve',False))

def workspace(base,topic,venue,kind,budget,force=False,*,started_at=None,wall_seconds=None,reserve_seconds=None,
              mode=None,until_reserve=None,paper_workflow=False):
    from protocol import window,current_window
    title=text(topic,'研究方向',4000)
    venue=text(venue,'会议',160)
    require(kind in KIND,'未知课题类型')
    base=directory(base)
    require(not (base/PROJECT).is_file(),'目标根目录已经是一个课题，请改用其上级目录或 status')
    key=obj_hash([normalized(title),normalized(venue)])[:14]
    stem=''.join(c if c.isalnum() or c in '-_' else '-' for c in normalized(title))
    stem=re.sub('-+','-',stem).strip('-')[:20] or 'topic'
    base.mkdir(exist_ok=True,parents=True)
    with lock(base):
        path=inside(base,'ar-'+stem+'-'+key,exists=False)
        if path.exists() and force:path=inside(base,path.name+'-'+uuid.uuid4().hex[:6],exists=False)
        if path.exists():
            cfg,rows=read_project(path)
            require(cfg['key']==key and normalized(cfg['topic'])==normalized(title) and normalized(cfg['venue'])==normalized(venue),'目录与课题不符，未改动')
            if kind!='auto':require(cfg['kind']==kind,'已有课题类型不同，请先核对或显式使用 --new')
            if mode:require(mode==cfg.get('mode','fixed') or (mode=='discover' and any(e['type']=='batch' for e in rows)),'已有项目不通过 start 切换模式。可按原设置继续，旧项目使用 ideas --adopt 明确接入发现循环')
            require(all(limits(cfg,rows)['limit'].get(k)==v for k,v in budget.items()),'已有预算不同，使用 limits 记录调整')
            require(until_reserve is None or continuous(cfg,rows)==until_reserve,
                    '已有接续设置不同，先核实原授权，需要变更时用 limits 记录原因')
            active=current_window(cfg,rows)
            require(wall_seconds is None or wall_seconds==active['wall_seconds'],'已有总时限不同，不能通过 start 重置时钟。授权调整请用 limits')
            require(reserve_seconds is None or reserve_seconds==active['reserve_seconds'],'已有预留时间不同，授权调整请用 limits')
            return path,cfg,rows,False
        timebox=window(started_at if started_at is not None else now(),
                       wall_seconds if wall_seconds is not None else budget.get('seconds'),reserve_seconds)
        mode=mode or ('fixed' if kind in ('theory','survey') else 'discover')
        require(mode=='discover' or until_reserve is None,'固定题不使用发现模式的接续选项')
        keep_going=mode=='discover' and until_reserve is not False
        require(mode=='discover' or 'batches' not in budget,'固定课题无需设置候选批数')
        chosen_limits={**DEFAULTS,**budget}
        if mode=='discover':
            from discovery import sized_budget
            chosen_limits=sized_budget(timebox,budget,keep_going)
        cfg=dict(schema=SCHEMA,version=VERSION,protocol=3,mode=mode,created=now(),key=key,topic=title,venue=venue,kind=kind,budget=chosen_limits,window=timebox)
        if paper_workflow:cfg.update(paper_workflow=True,checks_version=1)
        if mode=='discover':cfg['until_reserve']=keep_going
        temp=inside(base,'.init-'+uuid.uuid4().hex[:12],exists=False)
        temp.mkdir()
        write_json(temp/PROJECT,cfg)
        put(temp/'question.txt',title+'\n')
        for folder in ('src','data','runs'): (temp/folder).mkdir()
        rows=[]
        day=dt.date.today()
        add(temp,cfg,rows,dict(type='start',message='已建项目，尚未检索、做实验或审稿。',next='找最接近的原始研究，写出能推翻假设的最小对照。',recent=[str(day-dt.timedelta(days=13)),str(day)]))
        render(temp,cfg,rows)
        temp.rename(path)
        return path,cfg,rows,True

def limits(cfg,rows):
    configured=next((e['budget'] for e in reversed(rows)if e['type']=='limits'),cfg['budget'])
    starts={e['id']:e for e in rows if e['type'] in ('run_start','package_start')}
    ends={e['id']:e for e in rows if e['type'] in ('run','package_end')}
    spent=sum(e['seconds'] for e in ends.values())
    pending=sorted(set(starts)-set(ends))
    used=dict(runs=len(starts),seconds=round(spent,3),rounds=sum(e['phase']=='explore' for e in starts.values()),reviews=sum(e['type'] in ('review','draft_review') for e in rows))
    if 'batches' in configured or any(e['type']=='batch' for e in rows):
        used['batches']=sum(e['type']=='batch' for e in rows)
        configured={'batches':max(6,configured['rounds']),**configured}
    return dict(limit=configured,used=used,pending=pending)

def validate_http(value):
    value=text(value,'原文 URL',2048)
    u=urlsplit(value)
    require(u.scheme in ('https','http') and u.hostname and not u.username and not u.password and not re.search(r'[\s<>]',value),'请输入公开的原文链接，不包含登录凭据')
    return value

def records(p,cfg,rows,batch):
    if isinstance(batch,dict):batch=[batch]
    require(isinstance(batch,list) and batch and all(isinstance(r,dict)for r in batch),'需给一条记录或非空记录数组')
    known={x['id']:x for x in rows if 'id' in x}
    out=[]
    prefixes={'source':'S','claim':'C','decision':'D','review':'V','gap':'G','ai':'A','note':'N','resolve':'X'}
    existing_resolved={r['target'] for r in rows if r['type']=='resolve'}
    for item in batch:
        kind=item.get('type')
        require(kind in prefixes,'记录类型可用 '+', '.join(prefixes))
        nextid=prefixes[kind]+'%03d'%(1+sum(r['type']==kind for r in rows+out))
        ident=text(item.get('id',nextid),'记录编号',40)
        require(re.fullmatch(prefixes[kind]+r'[0-9]{3,}',ident) and ident not in known,f'编号重复或格式不符 · {ident}')
        e=dict(type=kind,id=ident)
        common={'id','type','next'}
        allowed={'source':{'title','url','file','locator','depth','finding'},'claim':{'text','basis','boundary','sources','files','level'},'review':{'text','role','files'},'resolve':{'target','text','files'}}.get(kind,{'text','files'})
        require(set(item)<=allowed|common,'未知字段 · '+', '.join(sorted(set(item)-allowed-common)))
        if 'next' in item:e['next']=text(item['next'],'next')
        if kind=='source':
            for k in ['title','locator','depth','finding']:e[k]=text(item.get(k),k)
            require('url' in item or 'file' in item,'请提供原文 URL 或项目内来源文件 file')
            if 'url' in item:e['url']=validate_http(item['url'])
            if 'file' in item:e['files']=evidence(p,[item['file']])
            require(e['depth'] in ('full','abstract','metadata','primary'),'depth 可用 full, primary, abstract, metadata')
            require(not any(z.get('url')==e.get('url') and z.get('files')==e.get('files') and z.get('locator')==e['locator'] and z.get('finding')==e['finding'] and z.get('depth')==e['depth'] for z in rows+out),'重复来源记录')
        else:
            e['text']=text(item.get('text'),'text')
            if 'files' in item:e['files']=evidence(p,item['files'])
        if kind=='claim':
            for k in ('basis','boundary','level'):e[k]=text(item.get(k),k)
            require(e['level'] in ('hypothesis','exploratory','observed','theory','literature'),'未知证据级别')
            ids=item.get('sources',[])
            require(isinstance(ids,list) and all(z in known and known[z]['type']=='source' for z in ids),'主张引用了未登记的来源')
            e['sources']=ids
            if e['level']=='literature':require(any(known[i]['depth'] in ('full','primary') and i not in existing_resolved for i in ids),'文献主张需要能定位的原文，仅读摘要请记为假设')
            elif e['level']!='hypothesis':require(e.get('files'),'请给出本地原始数据、结果或证明文件')
        if kind=='review':
            e['role']=item.get('role')
            require(e['role'] in ('self','external','isolated'),'区分自查、隔离复核和外部反馈')
            require(e.get('files'),'请保留实际审查意见的文件')
            budget=limits(cfg,rows+out)
            require(budget['used']['reviews']<budget['limit']['reviews'],'达到审修轮数上限')
        if kind=='resolve':
            t=item.get('target')
            require(t in known and known[t]['type'] in ('gap','claim','source','review') and t not in existing_resolved,'只能关闭未结缺口或撤回旧版主张、原文记录、审阅意见')
            e['target']=t
            existing_resolved.add(t)
        known[ident]=e;out.append(e)
    return out



def live(rows):
    gone={e['target']for e in rows if e['type']=='resolve'}
    return [e for e in rows if e.get('id') not in gone]

def summary(p,cfg,rows,deep=False,*,include_draft=True):
    from protocol import describe_focus,clock
    focus=describe_focus(rows)
    timing=clock(cfg,rows)
    active=live(rows)
    branch=[e for e in active if e.get('focus_id')==(focus or {}).get('id')]
    here=lambda kind:[e for e in branch if e['type']==kind]
    cat=lambda kind:[e for e in active if e['type']==kind]
    completed=[e for e in cat('run') if e['status']=='ok']
    current_ok=[e for e in here('run') if e['status']=='ok']
    sources=cat('source')
    full={e['id'] for e in sources if e['depth'] in ('full','primary')}
    local_count=sum('files' in r for r in sources)
    urls=sum('url' in r for r in sources)
    reviewed=cat('review')
    rounds=cat('draft_review')
    questions=cat('gap')
    facts=[e for e in cat('claim') if e['level']!='hypothesis']
    hist=limits(cfg,rows)
    todo=[];issues=[]
    if hist['pending']:todo.append('核对未结束的执行 '+', '.join(hist['pending'])+'，不要自动重跑')
    if not full:todo.append('还缺读到原文或原始资料的来源记录')
    if not urls:todo.append('没有登记外部文献链接。仅做离线分析时保留查新限制')
    between=not focus and any(e['type']=='batch' for e in rows)
    if not between and not any(e['level']!='hypothesis' for e in here('claim')):todo.append('当前问题还没有带依据的研究主张')
    if not between and (cfg['kind']=='empirical' or (cfg['kind']=='auto' and here('run_start'))):
        if not current_ok:todo.append('未记录成功的本地执行，另有运行环境时补上原始记录')
        if not any(e['phase']=='baseline' for e in current_ok):todo.append('未记录可比基线')
        if not any(e['phase']=='confirm' for e in current_ok):todo.append('当前问题未登记确认运行，数据隔离仍需核实')
        if not any(e['phase']=='check' for e in current_ok):todo.append('未记录复算，脚本成功也需人工核验两份结果')
        if any(e['type']=='freeze' and not e.get('design_recorded') for e in branch):
            todo.append('早期计划未完整登记效应、采样单位和精度，不能据此声称统计把握充分')
    if focus:
        f=here('focus')[-1]
        if set(f['sources'])-{r['id'] for r in sources}:todo.append('选题依据包含已撤回来源，请重新核对最近邻')
    for e in facts:
        if e['level']=='literature' and not (set(e['sources'])&full):issues.append(e['id']+' 已失去原文支撑')
        if set(e['sources'])-{r['id'] for r in sources}:issues.append(e['id']+' 引用了已撤回来源')
    if not cat('ai'):todo.append('尚未记录本次 AI 用途与核验情况')
    if not between and not here('review') and (not rounds or any(e['type']=='batch' for e in rows)):
        todo.append('当前问题尚无书面自查或实审记录')
    if timing['stage']=='delivery':todo.insert(0,'已进入预留时段，停止探索，优先确认、独立复算和交付。')
    if timing['stage']=='expired':todo.insert(0,'总时限已到，停止执行，交付已有证据和缺口。')
    if timing['stage']=='clock_error':todo.insert(0,'本机时间异常，先核对时钟。')
    if cfg['kind'] in ('empirical','auto') and hist['limit']['runs']-hist['used']['runs']<=2 and here('run_start') and not any(e['phase']=='check' for e in current_ok):
        todo.append('本地执行剩余不超过两次，优先留给确认和复算。')
    if deep:
        try:
            if inside(p,'question.txt').read_text(encoding='utf-8-sig').strip()!=cfg['topic']:
                issues.append('question.txt 有未登记改动。保留原问题，改方向请另建项目')
        except (ValueError,OSError):issues.append('问题文件不可读')
        for e in active:
            for k in ('files','outputs','locked','inputs'):
                for f in changes(p,e.get(k,{})):
                    issues.append(f"{e.get('id','?')} {k} 变更或缺失 · {f}")
    nextstep=next((e['next'] for e in reversed(rows[1:]) if e.get('next') and e in active),None)
    if len(rows)==1:nextstep=rows[0]['next']
    if timing['stage'] in ('delivery','expired','clock_error'):nextstep=todo[0]
    if issues:nextstep='先核对发生变化的材料，暂停使用相关结论。'
    if hist['pending']:nextstep='先核实仍在进行或中断的执行，不要直接重启。'
    if not nextstep:nextstep=(questions[-1]['text'] if questions else (todo[0] if todo else '逐条对照原文、原始数据和最终稿，列出尚待作者核实的事项'))
    recent=[str(dt.date.today()-dt.timedelta(days=13)),str(dt.date.today())]
    from discovery import guidance
    route=guidance(cfg,rows)
    if route and not hist['pending'] and not issues:
        override=rows[-1].get('next') if rows[-1]['type'] in ('note','gap','decision','ai','review','claim') else None
        if override and route['action'] not in ('report','repair','done','clock'):
            route['checkpoint']=override
            nextstep=override
        else:
            nextstep=route['instruction']
    if route and issues:
        route.update(action='repair',instruction=nextstep)
    draft=None
    if include_draft:
        from postdraft import progress
        draft=progress(p,cfg,rows,timing,hist,issues,deep)
        if draft and not (hist['pending'] or issues) and (not route or route['action'] in ('done','report')):
            nextstep=draft['instruction']
    from quality import planning,last_agreement
    from handoff import brief_state
    brief=brief_state(rows,cfg)
    co=next((e for e in reversed(current_ok) if e['phase']=='confirm'),None)
    rec=last_agreement(branch,co) if co else None
    eligible=not (hist['pending'] or issues) and timing['stage'] not in ('expired','clock_error')
    if co and (not rec or rec['status'] not in ('match','legacy')):
        todo.append(co['id']+' 缺独立且一致的复算，核查输入、代码、单位与预定误差')
        if eligible and not route:nextstep=todo[-1]
    elif brief['required'] and eligible and (not route or route['action'] in ('done','report')):
        ready=bool(facts and (route or rec or any(e['level'] in ('literature','theory') for e in facts)))
        if ready and not brief['current']:
            nextstep='写稿前按 references/quality.md 复核研究增量与主表，执行 brief。'
        elif brief['current'] and brief['decision']=='park':
            nextstep='贡献审查暂缓写稿，先处理记录的缺口或交付已有证据。'
        elif brief['current'] and not draft:
            nextstep='依贡献审查限定的范围写稿，编译后立即启动 preflight 和 audit。'
    from direction import state as direction_state
    decision=direction_state(cfg,rows)
    if decision and eligible and not co and not draft and not brief['current'] and not route:
        if decision['action']!='ready' and full:
            nextstep=decision['instruction']
    return dict(project=str(p),direction=decision,checks_version=cfg.get('checks_version'),discovery=route,postdraft=draft,
                topic=cfg['topic'],venue=cfg['venue'],kind=cfg['kind'],recent_window_inclusive=recent,
                planning=planning(cfg,rows,timing,hist),brief=brief,reconciliation=rec,paper_workflow=bool(cfg.get('paper_workflow')),
                counts=dict(sources=len(sources),source_files=local_count,source_urls=urls,full_or_primary=len(full),claims_with_basis=len(facts),successful_commands=len(completed),
                unsuccessful_commands=len(cat('run'))-len(completed),review_records=len(reviewed)+len(rounds),
                research_reviews=len(reviewed),draft_reviews=len(rounds),events=len(rows)),
                review_records_by_role={r:sum(e['role']==r for e in reviewed+rounds)for r in ('self','isolated','external')},
                budget=hist,clock=timing,focus=focus,protocol=cfg.get('protocol',1),
                current_question=(focus or {}).get('question',cfg['topic']),
                current_results=dict(successful_commands=len(current_ok),claims_with_basis=sum(e['level']!='hypothesis' for e in here('claim')),
                                     review_records=len(here('review')),plans=[e['id'] for e in here('freeze')]),
                open_gaps=[{'id':e['id'],'text':e['text']} for e in questions],missing=todo,integrity_issues=issues,
                deep_file_check=deep,next=nextstep,submission='HOLD',log=LOG,record=DOC)
def render(p,cfg,rows):
    import html
    def safe(s):
        s=' '.join(str(s).split())
        s=re.sub(r'([\\\[\]`*_#|])',r'\\\1',s)
        return html.escape(s,quote=False)
    state=summary(p,cfg,rows)
    b=state['budget']
    lines=['# '+safe(cfg['topic']),'',f"{safe(cfg['venue'])}　·　内部研究记录　·　尚未提交",
           '',f"更新于 {rows[-1]['time']}。这里按事件生成进度摘要。手写分析请另存文件。",'',
           '## 下一步','',safe(state['next']),'','## 已有材料','']
    w=state['clock']
    if state['focus']:
        f=state['focus']
        lines[5:5]=['## 当前问题','',safe(f['id']+' · '+f['question']),'',safe(f['reason']),'']
    if state['discovery']:
        from discovery import lines_for_record
        lines[5:5]=lines_for_record(state['discovery'],rows,safe)
    if state['postdraft']:
        d=state['postdraft']
        lines+=['## 成稿核查','',safe(d['instruction']),'',
                f"研究审查 {state['counts']['research_reviews']} 条，成稿核查 {state['counts']['draft_reviews']} 轮。作者尚未签字。",'']
        if d.get('report'):lines+=[f"[查看本版核查记录]({d['report']})",'']
    if state['brief']['current']:
        lines+=['[写稿前的贡献与证据审查]('+state['brief']['report']+')','']
    if state['planning']['suggestions']:
        lines+=['## 预算与选题建议','',*['- '+safe(x) for x in state['planning']['suggestions']],'']
    for entry in rows:
        if entry['type']=='rebuttal':
            lines+=['[审稿意见处理记录]('+entry['report']+')','']
    if w['deadline']:
        lines.extend([f"任务起点 {w['started_at']}。探索截至 {w['explore_until']}，总时限至 {w['deadline']}。以 status 的实时时钟为准。",''])
    c=state['counts']
    lines+=[f"登记来源 {c['sources']} 项，其中原文或一手资料 {c['full_or_primary']} 项。含依据的主张 {c['claims_with_basis']} 条。执行成功 {c['successful_commands']} 次，未成功 {c['unsuccessful_commands']} 次。",
    '', '记录数只说明材料是否存在。核实内容时请回看原始文件，并用 check 查看文件变化。','',
    '运行预算　'+'　·　'.join(f"{title} {b['used'][key]}/{b['limit'][key]}" for key,title in [('seconds','执行秒数'),('runs','执行'),('rounds','探索'),('reviews','审修')]),'',
    '## 待核实','']
    issues=[e['id']+' '+e['text'] for e in state['open_gaps']]+state['missing']+state['integrity_issues']
    lines+=[f'- {safe(x)}' for x in issues or ['没有登记中的缺口。研究质量、独立性和作者确认仍需逐项复核。']]
    lines+=['','## 记录','']
    for r in rows:
        tag=r['type']
        if tag=='run_start':
            if r['id'] not in b['pending']:continue
            msg='执行尚无结束记录 · '+r['phase']
        elif tag=='cards':msg='匿名对照 · '+r['source']+' · '+('已生成换序卡片' if r['comparable'] else r['counterexample'])
        elif tag=='blind':msg='锁定初判 · '+r['role']+' · '+r['reason']+' · '+r['probe']
        elif tag=='value':msg='研究价值 · '+r['decision']+' · '+r['remaining']+' · '+r['next']
        elif tag=='source':msg=f"{r['title']} ({r['depth']}) · {r['locator']} · {r['finding']}"
        elif tag=='claim':msg=f"{r['level']} · {r['text']}"
        elif tag=='run':msg=f"{r['phase']} · {r['status']} · {r['seconds']} s · {r.get('reason','')}"
        elif tag=='focus':msg=r['question'].strip()+' 选择依据为 '+r['reason']+' · '+r['path']+'/choice.json'
        elif tag=='freeze':msg='已存档计划 · '+r['question']
        elif tag in ('review','draft_review'):msg=r['role']+' · '+r['text']
        elif tag=='resolve':msg='关闭或撤回 '+r['target']+' · '+r['text']
        else:msg=r.get('text',r.get('message',''))
        if tag=='run' and r.get('recheck_of'):
            msg+=f" · 回查 {r['recheck_of']} / {r['plan']} / {r['confirmation']}"
        lines.append(f"- **{r.get('id',tag)}**　{tag}　{safe(msg)}")
        if tag=='claim':
            lines.append('    - 依据　'+safe(r['basis']))
            lines.append('    - 范围　'+safe(r['boundary']))
            if r['sources']:lines.append('    - 来源　'+safe(' / '.join(r['sources'])))
        if tag=='source' and r.get('url'):lines.append('    '+safe(r['url']))
        for fn in r.get('files',{}):lines.append('    - '+safe(fn))
        if tag=='run':lines.append('    - runs/'+r['id']+'/run.json')
    path=inside(p,DOC,exists=False)
    prefix='<!-- astra-generated '
    body='\n'.join(lines)+'\n'
    if path.exists():
        head,_,current=path.read_text(encoding='utf-8-sig').partition('\n')
        if head!=prefix+obj_hash(current)+' -->':
            alternative=inside(p,'研究记录-更新-'+str(len(rows))+'.md',exists=False)
            if alternative.exists():return
            path=alternative
    put(path,prefix+obj_hash(body)+' -->\n'+body)
    return path
