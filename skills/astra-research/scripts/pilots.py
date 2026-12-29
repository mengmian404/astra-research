"""Predeclared, balanced development comparisons. No external evaluator or significance test."""
from __future__ import annotations
import json
import math
import operator
from fractions import Fraction
from journal import require, text, normalized

OPS={'>=':operator.ge,'<=':operator.le,'>':operator.gt,'<':operator.lt}

def scalar(v,label):
    require(type(v) in (int,float) and math.isfinite(v),label+' 必须是有限数字')
    # Subtract the displayed decimal values before comparing a boundary such as .62-.60 >= .02.
    return Fraction(str(v))

def labels(v,key):
    require(isinstance(v,list) and v,'paired.'+key+' 需要非空标签数组')
    for x in v:
        require(text(x,key,80)==x and x.isprintable(),'标签不能有首尾空白或控制字符')
    require(len(set(map(normalized,v)))==len(v),'重复的配对标签 · '+key)
    return v

def verify(spec):
    if 'paired' not in spec:return
    plan=spec['paired']
    require(isinstance(plan,dict) and {'units','conditions'}<=set(plan)<={'units','conditions','bounds','budget'},
            'paired 声明 conditions、units，可选 bounds 和 budget')
    groups=labels(plan['conditions'],'conditions')
    units=labels(plan['units'],'units')
    require(len(groups)<=64 and len(groups)*len(units)<=8192,'配对小试至多 64 个条件、8192 对。更大或不平衡设计用独立脚本核算')
    require(spec['metric'] not in ('astra_pairs','astra_signal'),'metric 不可使用保留字段')
    if 'bounds' in plan:
        x=plan['bounds']
        require(isinstance(x,list) and len(x)==2 and scalar(x[0],'下界')<scalar(x[1],'上界'),
                'bounds 给出每个方法的数值范围 [下界,上界]')
    if 'budget' in plan:
        require(scalar(plan['budget'],'budget')>0,'每臂固定预算应为正数')

def read_result(file):
    def unique(pairs):
        result={}
        for key,value in pairs:
            require(key not in result,'配对小试 JSON 键重复 · '+key[:80])
            result[key]=value
        return result
    return json.loads(file.read_text(encoding='utf-8-sig'),object_pairs_hook=unique)

def evaluate(spec,data):
    """Compare candidate minus baseline within every planned condition, equally weighting units."""
    verify(spec)
    plan=spec['paired']
    groups,units=plan['conditions'],plan['units']
    required={(g,u) for g in groups for u in units}
    rows=data.get('astra_pairs') if isinstance(data,dict) else None
    require(isinstance(rows,list) and len(rows)==len(required),'astra_pairs 必须完整覆盖预定条件和单元，每格恰好一次')
    fields={'condition','unit','baseline','candidate'}
    if 'budget' in plan:fields.update(('baseline_cost','candidate_cost'))
    values={g:{} for g in groups}
    threshold=scalar(spec['threshold'],'threshold')
    for row in rows:
        require(isinstance(row,dict) and set(row)==fields,'配对行必须含 condition、unit、baseline、candidate。仅登记 budget 时另填 baseline_cost 和 candidate_cost')
        g,u=row['condition'],row['unit']
        require(isinstance(g,str) and isinstance(u,str) and (g,u) in required,'重复或计划外的配对单元')
        required.remove((g,u))
        a,b=scalar(row['baseline'],'baseline'),scalar(row['candidate'],'candidate')
        if 'bounds' in plan:
            lo,hi=plan['bounds']
            require(all(scalar(lo,'bounds')<=v<=scalar(hi,'bounds') for v in (a,b)),g+'/'+u+' 方法值越界，检查单位和分母')
        if 'budget' in plan:
            cap=scalar(plan['budget'],'budget')
            require(all(scalar(row[k],k)==cap for k in ('baseline_cost','candidate_cost')),g+'/'+u+' 两臂未按固定预算比较')
        values[g][u]=b-a
    means={g:sum(ds.values())/len(ds) for g,ds in values.items()}
    total=sum(means.values())/len(means)
    def report(x):
        y=float(x)
        require(math.isfinite(y) and (y!=0 or x==0),'效应超出可报告范围，请先统一量纲')
        return y
    metric=spec['metric']
    if metric in data:
        actual=scalar(data[metric],metric)
        require(math.isclose(report(actual),report(total),rel_tol=1e-10,abs_tol=1e-12),
                '自报总均值与配对明细不符，不可据此筛选')
    hit=[g for g in groups if OPS[spec['op']](means[g],threshold)]
    outcome='pass' if hit==groups else 'park' if hit else 'drop'
    # Diagnostic only. Deleting a unit is not a permitted model selection strategy.
    influence={}
    count=len(units)
    if count>1:
        for g in groups:
            total_g=means[g]*count
            flips=[u for u in units if OPS[spec['op']]((total_g-values[g][u])/(count-1),threshold)!=(g in hit)]
            if flips:influence[g]=dict(count=len(flips),examples=flips[:3])
    details=dict(metric=metric,delta='candidate-baseline',units_per_condition=len(units),
                 sensitive=influence if count>1 else None,
                 mean=report(total),by_condition={g:report(means[g]) for g in groups},
                 passed=hit,reversed=min(means.values())<0<max(means.values()),
                 fixed_cost=plan.get('budget'),evidence='recomputed_development_summary')
    return outcome,details

def decision(spec,data):
    outcome,summary=evaluate(spec,data)
    values=summary['by_condition']
    rule=f"{spec['op']} {spec['threshold']}"
    n=len(summary['passed'])
    extent='，条件间方向相反' if summary['reversed'] else ''
    report='，'.join(f'{g} {v:.8g}' for g,v in list(values.items())[:5])
    if len(values)>5:report+=' 等，详见 paired'
    reason=f"{summary['metric']} 候选减基线，逐条件 {rule}，{n}/{len(values)} 达标{extent}。{report}。仅作开发筛选。"
    if summary['sensitive']:
        reason+=f" {len(summary['sensitive'])} 个条件删去单个单元即可改变判断。保留全部数据，优先核对或独立复测。"
    signal=None
    if outcome=='park':
        good=summary['passed'][0]
        bad=next(g for g in values if g not in summary['passed'])
        signal=dict(observation=f'{good} 达标，{bad} 未达标。保留条件差异，未证明机制。',
                    alternative='条件构成、基线差异或测量误差也可能造成分歧。',
                    test='先核单位、成本与样本配对，再用新开发单元只改变一个条件，重测两组相对同条件基线的差。')
    return outcome,summary,reason,signal
