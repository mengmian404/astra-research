"""Attach review locations to the existing checks. No TeX execution or inferred verdicts."""
from __future__ import annotations

import re
import perspectives
from pathlib import Path

from journal import inside, load, normalized, require, text

FORMAT = 2
TOPICS = {
    'method': ('challenge', '方法选择与竞争解释'),
    'notation': ('reader', '内部编号与符号首处定义'),
    'figure': ('reader', '图表术语、数据流、单位和信息量'),
    'limitation': ('revision', '重复限定与真实边界'),
    'question': ('claims', '研究问题、实际分析与结论'),
    'citation': ('claims', '本句推断与原文支持范围'),
    'change': ('revision', '修改后复核'),
    **perspectives.TOPICS,
}
CITE = re.compile(r'\\([a-zA-Z]*cite[a-zA-Z]*)\*?\s*(?:\[[^\]]*\]\s*)*\{([^{}]+)\}')
FLOAT = re.compile(r'\\begin\{(figure\*?|table\*?|longtable|tabular\*?|tikzpicture|wrapfigure|wraptable|subfigure)\}'
                   r'[\s\S]*?\\end\{\1\}|\\(?:includegraphics|caption|addlegendentry)\*?(?:\[[^\]]*\])?\{[^{}]+\}')
LABEL = re.compile(r'(?<![a-zA-Z0-9\\])([A-Z]{1,3})\s*_?\{?(\d{1,3})\}?(?![a-zA-Z0-9])')
CAVEAT = re.compile(r'\b(?:limit(?:ed|ations?)?|cannot|may not|only|just|caution|generaliz\w*|generalis\w*|'
                    r'not (?:imply|establish|demonstrate|generalize)|restricted|confined|specific to)\b'
                    r'|仅|限于|局限|不代表|不适用|尚未|不能|不可|未必|无法|不宜|仍需|外推',re.I)
STRONG = re.compile(r'\b(?:caus\w+|prove[sd]?|guarantee[sd]?|universally|always|eliminate[sd]?|establish\w*)\b'
                    r'|证明|导致|因果|必然|均能|彻底|普遍',re.I)
BOUNDARY = re.compile(r'[。！？!?]|\.(?=\s|$)|\n\s*\n|\\(?:sub)*section\*?\{[^{}]*\}')
NEGATED = re.compile(r'\b(?:cannot|can[’\x27]t|not|never|no evidence (?:of|that)|fails? to)\b'
                     r'|(?:不(?:能|足以|代表|可|说明|意味着)|无法|并非|尚未|未能|不能据此|没有证据)[^，。；]{0,6}$',re.I)


def site(fn,s,i):
    return f"{fn}:{s.count(chr(10),0,i)+1}"


def snippet(s,n=260):
    return ' '.join(s.split())[:n]


def find_caveats(fn,s,groups):
    section=fn
    for m in re.finditer(r'\\(?:sub)*section\*?\{[^{}]*\}|[^。！？.!?\\]+|\\[a-zA-Z]+',s):
        sentence=m[0].strip()
        if re.match(r'\\(?:sub)*section',sentence):
            section=fn+' '+sentence
            continue
        if not CAVEAT.search(sentence):
            continue
        sig=re.sub(r'[\W_]+','',normalized(sentence))
        if len(sig)<10:
            continue
        loc=site(fn,s,m.start()+len(m[0])-len(m[0].lstrip()))
        groups.setdefault(sig,{}).setdefault(section,(loc,snippet(sentence)))


def citation_sites(docs):
    for fn,s in docs.items():
        for m in CITE.finditer(s):
            # Keep review priority local to the cited sentence. Every use still needs a verdict.
            left=BOUNDARY.split(s[max(0,m.start()-240):m.start()])[-1]
            right=BOUNDARY.split(s[m.end():m.end()+180],maxsplit=1)[0]
            clause=left+' '+right
            strong=any(not NEGATED.search(clause[max(0,hit.start()-35):hit.start()]) for hit in STRONG.finditer(clause))
            context=snippet(left[-145:]+m[0]+right[:95])
            for key in dict.fromkeys(part.strip() for part in m[2].split(',')):
                if key and key!='*':
                    yield dict(where=site(fn,s,m.start()),context=context,key=key,strong=strong)


def review_points(p,cfg,rows,info,docs,uses):
    points={}
    def point(kind,where,context,**extra):
        key=kind+'-'+str(len(points)+1)
        points[key]=dict(owner=TOPICS[kind][0],kind=kind,where=where,context=context,**extra)

    # Preserve the initial question even when the manuscript and the brief drift together.
    brief=info['brief']
    approved=None
    if brief['current']:
        fn=Path(brief['report']).with_name('record.json').as_posix()
        try:
            decision=load(inside(p,fn))['data']
            approved=decision['question']
            info['closest']=decision['closest']
        except (OSError,KeyError,TypeError,ValueError):
            info['blockers'].append('无法读取本次写稿决定中的问题')
    info['questions']={}
    for branch in dict.fromkeys(info['selected']):
        key=branch or 'main'
        q=next((r['question'] for r in rows if r['type']=='focus' and r['id']==branch),cfg['topic'])
        frozen={r['id']:r['question'] for r in rows if r['type']=='freeze' and r.get('focus_id')==branch}
        ids=[k for k,v in info['claims'].items() if v.get('focus_id')==branch]
        info['questions'][key]=dict(original=q,frozen=frozen,brief=approved,claims=ids)
        point('method',key,q,branch=key)
        point('question',key,q,branch=key)

    symbols={}
    limits={}
    for use in uses:
        point('citation',**use)
    for fn,s in docs.items():
        # Ignore reference identifiers and file paths. Show the first site per file, including possible definitions.
        plain=re.sub(r'\\(?:label|(?:[a-zA-Z]*ref)|input|include|includegraphics|bibliography)\*?'
                     r'(?:\[[^\]]*\])?\{[^{}]*\}',lambda m:' '*len(m[0]),s)
        plain=CITE.sub(lambda m:' '*len(m[0]),plain)
        for m in LABEL.finditer(plain):
            symbol=m[1]+m[2]
            examples=symbols.setdefault(symbol,{})
            if fn not in examples:
                examples[fn]=(site(fn,s,m.start()),snippet(s[max(0,m.start()-52):m.end()+67]))
        for m in FLOAT.finditer(s):
            # Captions, legends, and table headers are more useful than the start of a long drawing.
            parts=re.findall(r'\\(?:caption|addlegendentry|label)\*?(?:\[[^\]]*\])?\{([^\n}]+)',m[0])
            labels=' '.join(parts+[line for line in m[0].splitlines() if '&' in line])
            point('figure',site(fn,s,m.start()),snippet(labels or m[0]))
        find_caveats(fn,s,limits)
    for symbol,examples in symbols.items():
        point('notation',' · '.join(v[0] for v in examples.values()),symbol+' · '+next(iter(examples.values()))[1],symbol=symbol)
    for group in limits.values():
        if len(group)>1:
            point('limitation',' · '.join(v[0] for v in group.values()),next(iter(group.values()))[1])
    for kind,description in (
        ('notation','核实读者首次遇到的缩写、符号、组号与项目内编号。'),
        ('figure','逐页读图、表、图例与正文，含图片内部文字。'),
        ('limitation','跨节看同义重复，保留影响解读的条件与必要披露。'),
        ('citation','核对手工引文、宏与相关工作。没有外部推断时写明核查范围。')):
        if not any(v['kind']==kind for v in points.values()):
            point(kind,'全文',description)
    for where,context in info['recheck'].items():
        point('change',where,context)
    info.update(points=points)
    perspectives.extend(point,info,docs,site,snippet)


def attach(checks,info):
    for key,p in info['points'].items():
        checks[p['owner']].setdefault('points',{})[key]=dict(decision='',location='',reason='',**perspectives.fields(p['kind'],info))
    return checks


def validate(step,blank,info,blockers):
    if 'points' not in blank:
        return
    notes=step['points']
    require(isinstance(notes,dict) and set(notes)==set(blank['points']),'须覆盖本版稿件的所有核查位置')
    for key,item in notes.items():
        require(isinstance(item,dict) and set(item)==set(blank['points'][key]),'缺少判断、位置或依据 · '+key)
        detail=info['points'][key]
        label=TOPICS[detail['kind']][1]+' · '+key+' · '+detail['where']
        require(item['decision'] in ('keep','revise','blocked'),'未作判断 · '+label)
        location=text(item['location'],label+' 位置')
        reason=text(item['reason'],label+' 依据')
        require(normalized(reason) not in ('pass','ok','keep','通过','已核查','无','无问题','不适用','n/a','已修改')
                and normalized(reason)!=normalized(location),'说明保留或修改的具体依据 · '+label)
        if item['decision']!='keep':
            blockers.append(label+' · '+item['decision']+' · '+reason)


def describe(info,owner,step,clean):
    for key,point in info['points'].items():
        if point['owner']!=owner:
            continue
        title=TOPICS[point['kind']][1]
        where=point['where']
        if 'key' in point:
            where+=' · '+point['key']+(' · 检查强断言' if point['strong'] else '')
        line='  - '+clean(key+' '+title+' · '+where)
        if step:
            if point['kind']=='change':
                line+='　'+clean(point['context'])
            note=step['points'][key]
            verdict={'keep':'保留','blocked':'尚未核实','revise':'需修改'}[note['decision']]
            line+='　'+clean(' · '.join([verdict,note['location'],note['reason']]))
        else:
            line+='　'+clean(point['context'])
        yield line
        if step:
            yield from perspectives.details(point['kind'],note,point,clean)
