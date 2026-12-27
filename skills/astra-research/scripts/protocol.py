"""Research choices and wall time. No background process, scheduler or network access."""
from __future__ import annotations
import datetime as dt
import math
from journal import (text, normalized, require, evidence, inside, load, live, limits, add,
                     write_json)

DESIGN = {
    'decision': '选择规则、风险口径和阈值',
    'effect': '最小有意义差异，含方向和单位',
    'unit': '独立采样单位或有限总体',
    'precision': '样本精度能排除多大的差异，依据是什么',
    'repeats': '重复次数、随机种子或确定性依据',
    'interval': '区间计算方法或精确全量枚举的理由',
    'cost': '同条件基线、成本口径和上限',
    'isolation': '开发与确认隔离、分组及去重检查'
}
FIELDS = ('question', 'decision', 'gap', 'prediction', 'rival', 'probe', 'reject_if')


def epoch(value):
    try:
        stamp = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (TypeError, AttributeError, ValueError):
        raise ValueError('起点须为带时区的 ISO 8601 时间，例如 2026-12-27T10:30:00+08:00') from None
    require(stamp.utcoffset() is not None, '开始时间缺少时区')
    return stamp.timestamp()


def stamp(t):
    try:
        return dt.datetime.fromtimestamp(t, dt.timezone.utc).astimezone().isoformat(timespec='seconds')
    except (OverflowError, OSError, ValueError):
        raise ValueError('时间超出系统支持的范围') from None


def window(started, seconds=None, reserve=None):
    """Only an explicit time limit is a hard calendar deadline."""
    origin = epoch(started)
    require(origin <= dt.datetime.now().timestamp(), '任务开始时间不能在未来')
    if seconds is None:
        require(reserve is None, '设置预留时间时同时给出 --wall-seconds 或 --seconds')
        return dict(started_at=stamp(origin), wall_seconds=None, reserve_seconds=None)
    require(isinstance(seconds, int) and seconds > 0, '任务总时限须为正整数秒')
    if reserve is None:
        reserve = seconds // 3
    require(0 <= reserve <= seconds, '预留时长须在零和总时长之间')
    stamp(origin + seconds)
    return dict(started_at=stamp(origin), wall_seconds=seconds, reserve_seconds=reserve)


def current_window(cfg, rows):
    return next((r['window'] for r in reversed(rows) if r['type']=='limits' and 'window' in r),
                cfg.get('window', {'started_at': cfg['created'], 'wall_seconds': None, 'reserve_seconds': None}))


def clock(cfg, rows):
    w = current_window(cfg, rows)
    origin = epoch(w['started_at'])
    last = max(origin, epoch(rows[-1]['time']))
    observed = dt.datetime.now().timestamp()
    elapsed = max(last, observed) - origin
    info = dict(**w, elapsed_seconds=round(elapsed, 3), stage='unlimited',
                deadline=None, explore_until=None, remaining_seconds=None, explore_seconds_left=None)
    if w['wall_seconds'] is not None:
        finish = origin + w['wall_seconds']
        left = w['wall_seconds'] - elapsed
        search = left - w['reserve_seconds']
        info.update(deadline=stamp(finish), explore_until=stamp(finish-w['reserve_seconds']),
                    remaining_seconds=math.floor(max(0, left)*1000)/1000,
                    explore_seconds_left=math.floor(max(0, search)*1000)/1000,
                    stage='expired' if left <= 0 else ('delivery' if search <= 0 else 'open'))
        if observed + 2 < last:
            info['stage'] = 'clock_error'
    return info


def allowed_seconds(cfg, rows, phase):
    w = clock(cfg, rows)
    if w['stage']=='unlimited':
        return math.inf
    require(w['stage']!='clock_error', '系统时间早于已有记录，请核实本机时钟')
    require(w['remaining_seconds'] > 0.05, '任务总时限已到。保留现有记录和缺口，不启动新实验')
    if phase in ('baseline','explore','focus'):
        require(w['explore_seconds_left'] > 0.05, '已进入预留时段，停止换题和探索，按计划确认、复算或交付')
        return w['explore_seconds_left']
    return w['remaining_seconds']


def validate_design(cfg, plan):
    if cfg.get('protocol', 1) < 2 and 'design' not in plan:
        return False
    d = plan.get('design')
    require(isinstance(d,dict), '确认计划缺少 design 对象，需填写 '+', '.join(DESIGN))
    for k, meaning in DESIGN.items():
        text(d.get(k), 'design.'+k+' · '+meaning)
    return True


def current_focus(rows):
    for r in reversed(rows):
        if r['type']=='focus':return r
        if r['type']=='verdict' and (r['outcome'] in ('drop','park') or r.get('resume_search')):break
        if r['type']=='resume_queue' or (r['type']=='batch' and r.get('adopted')):break
    return None


def describe_focus(rows):
    f = current_focus(rows)
    if not f:
        return None
    return {k:f[k] for k in ('id','question','reason','path','selected')} | {
            'choice':f['options'][f['selected']-1], 'count':len(f['options'])}


def focus(p,cfg,rows,file):
    """One ledger for all candidate questions. The full decision survives a pivot."""
    require(not limits(cfg,rows)['pending'], '先核实未结运行')
    allowed_seconds(cfg,rows,'focus')
    require(not any(r['type']=='batch' for r in rows),'已进入发现循环。请用 judge 记录去留，让队列接替，避免跳过失败记录')
    obj = load(inside(p,file))
    return choose(p,cfg,rows,obj)


def choose(p,cfg,rows,obj,idea_id=None):
    """Record one choice. Managed batches and manual v1/v2 selections share the same audit format."""
    require(isinstance(obj,dict), '选题文件须为 JSON 对象')
    require(set(obj) <= {'options','selected','reason','files','sources'},'选题文件存在未知字段')
    opts = obj.get('options')
    require(isinstance(opts,list) and opts, '缺少候选问题 options')
    n = obj.get('selected')
    require(type(n) is int and 1 <= n <= len(opts), 'selected 使用从 1 开始的候选编号')
    why = text(obj.get('reason'),'选题或换题依据 reason')
    unique = set()
    for idx, opt in enumerate(opts,1):
        require(isinstance(opt,dict) and set(opt) <= set(FIELDS)|{'drop'},'候选字段可用 '+', '.join(FIELDS)+', drop')
        for k in FIELDS:
            text(opt.get(k), f'候选 {idx} · {k}')
        if n != idx:
            text(opt.get('drop'),f'候选 {idx} · drop 未选原因')
        require(normalized(opt['prediction'])!=normalized(opt['rival']), '需给出可区分的竞争预测')
        key=normalized(opt['question'])
        require(key not in unique, '候选问题重复')
        unique.add(key)
    q = opts[n-1]['question']
    previous = current_focus(rows)
    if previous and normalized(previous['question'])==normalized(q):
        require(previous['selected']==n and previous['options']==opts and previous['reason']==why
                and previous['sources']==obj.get('sources',[]) and previous.get('files',{})==evidence(p,obj.get('files',[])),
                '同一问题补充材料请用 record，切换研究问题才使用 focus')
        return dict(focus=describe_focus(rows),created=False)
    sources = obj.get('sources',[])
    known = {e['id'] for e in live(rows) if e['type']=='source'}
    require(isinstance(sources,list) and all(s in known for s in sources),'选题引用了未登记或撤回的来源')
    files = evidence(p,obj.get('files',[]))
    ident = 'Q%03d'%(1+sum(r['type']=='focus' for r in rows))
    path = 'tracks/'+ident
    dest = inside(p,path,exists=False)
    decision=inside(p,path+'/choice.json',exists=False)
    if dest.exists():
        require(idea_id and decision.is_file() and load(decision)==obj,'存在未登记的同号课题目录，请核实内容后保留或移出')
    else:
        dest.mkdir(parents=True,exist_ok=False)
        write_json(decision,obj)
    for sub in ('src','data'):
        inside(p,path+'/'+sub,exists=False).mkdir(exist_ok=True)
    locked = evidence(p,[path+'/choice.json'])
    endmark = '' if q.rstrip().endswith(('。','？','！','.','?','!')) else '。'
    add(p,cfg,rows,dict(type='focus',id=ident,idea_id=idea_id,question=q,options=opts,reason=why,selected=n,
                        path=path,files=files,sources=sources,locked=locked,
                        text=q.rstrip()+endmark+' 选择依据为 '+why,
                        next='用开发资料对照两种预测，先做最有区分力的小试验。'))
    return dict(focus=describe_focus(rows),created=True)
