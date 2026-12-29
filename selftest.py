"""Local self-test for a staged or installed copy. All output stays in the supplied test directory."""
import csv, json, os, subprocess, sys, shutil, zipfile, math
from pathlib import Path

ROOT, OUT = [Path(a).resolve() for a in sys.argv[1:3]]
OUT.mkdir(parents=True,exist_ok=True)
CNS,FIG,CORE=[ROOT/s for s in ('cns-figure-skill','figgenie-paper-diagram','astra-research')]
CLI=CORE/'scripts'/'research.py'
STEPS=[]
os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',MPLBACKEND='Agg',
                  MPLCONFIGDIR=str(OUT/'mpl'),FIGGENIE_CACHE=str(OUT/'fg'))
for key in ('ASTRA_RESEARCH_HOME','ASTRA_TOOLKIT','PYTHONHOME','PYTHONPATH'):
    os.environ.pop(key,None)


def expect(ok,what):
    if not ok:
        raise RuntimeError(what)
    STEPS.append(what)
    print('  OK',what,flush=True)


def run(file,*args,wd=OUT):
    r=subprocess.run([sys.executable,'-B',str(file),*map(str,args)],cwd=wd,
                     stdin=subprocess.DEVNULL,capture_output=True,encoding='utf8',errors='replace',timeout=110)
    if r.returncode:
        raise RuntimeError(f"{file.name}: {r.stdout[-640:]} {r.stderr[-960:]}")
    return r.stdout


def cli(*args):
    return json.loads(run(CLI,*args))


def read(file):
    return json.loads(file.read_text(encoding='utf-8-sig'))


def plot():
    sys.path.insert(0,str(CNS/'scripts'))
    import matplotlib.pyplot as plt
    import cns_figure_kit as k
    import pymupdf as fitz
    import cns_fig1_kit as cover
    from PIL import Image
    expect(Path(cover._find_headless_browser()).is_file(),'CNS browser')
    data=OUT/'source.csv'
    data.write_text('x,squared\n'+''.join(f'{i},{i*i}\n' for i in range(7)),encoding='ascii')
    with data.open(encoding='ascii') as f:
        rows=list(csv.DictReader(f))
    x=[int(i['x']) for i in rows]
    y=[int(i['squared']) for i in rows]
    pal=k.ensure_project_palette(OUT,default_preset='auto',discipline='ai-comp',seed=19)
    f=k.make_mm_figure(90,58,journal='conference')
    ax=f.add_axes([.17,.21,.78,.70])
    ax.spines[['top','right']].set_visible(False)
    ax.set(xlabel='Input',ylabel='Squared value',xlim=(-.25,6.25),ylim=(-2,39))
    ax.set_xticks(x);ax.set_yticks([0,9,18,27,36])
    ax.grid(axis='y',lw=.4,color='#d5e0e0')
    ax.set_axisbelow(True)
    line,=ax.plot(x,y,lw=1.45,color='#0b635d',marker='o',ms=4,mfc='white')
    sig=k.plotted_data_signature(f)
    k.export_and_audit(f,OUT/'numeric',dpi=200,expected_data_sig=sig)
    expect(list(line.get_ydata())==y and sig==k.plotted_data_signature(f),'CNS numeric data signature')
    plt.close(f)
    expect((OUT/'numeric.svg').stat().st_size>1000 and Image.open(OUT/'numeric.png').width>500,'CNS SVG and PNG')
    with fitz.open(OUT/'numeric.pdf') as pdf:
        page=pdf[0]
        names=[str(row) for row in page.get_fonts()]
        expect(len(pdf)==1 and 'Squared' in page.get_text() and abs(page.rect.width*25.4/72-90)<.15
               and any('nimbus' in n.lower() for n in names),'CNS vector PDF, 90 mm, Nimbus Sans')
    return dict(rows=len(rows),source='integer squares, no scientific results',signature=sig,palette=pal.get('name'))


def diagram():
    import pymupdf as fitz
    from PIL import Image
    scripts=FIG/'scripts'
    eq=json.loads(run(scripts/'tex_measure.py','--json','--size','7',r'x^{2}+\alpha'))
    expect(eq and eq[0]['w']>0 and eq[0]['asc']>0,'FigGenie TeX and MathJax')
    svg=OUT/'pipeline.svg'
    svg.write_text("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 264 78" width="264pt" height="78pt" font-family="Arimo, Arial, sans-serif" font-size="8">
<rect x="0" y="0" width="264" height="78" fill="#ffffff"/>
<g id="n:input" data-kind="node"><rect x="8" y="22" width="62" height="34" rx="5" fill="#e4efee" stroke="#256a65" stroke-width="0.65"/>
<text x="39" y="42" text-anchor="middle" fill="#173539">Inputs</text></g>
<g id="e:one"><path d="M70 39 H95" stroke="#315963" fill="none" stroke-width="0.75"/><path d="M96 39 L91 36 L91 42 Z" fill="#315963"/></g>
<g id="n:work" data-kind="node"><rect x="98" y="22" width="68" height="34" rx="5" fill="#215851" stroke="#215851" stroke-width="0.7"/>
<text x="132" y="42" text-anchor="middle" fill="#ffffff">Transform</text></g>
<g id="e:two"><path d="M166 39 H191" stroke="#315963" fill="none" stroke-width="0.75"/><path d="M192 39 L187 36 L187 42 Z" fill="#315963"/></g>
<g id="n:out" data-kind="node"><rect x="194" y="22" width="62" height="34" rx="5" fill="#f9ecd4" stroke="#ac7229" stroke-width="0.65"/>
<text x="225" y="42" text-anchor="middle" fill="#553818">Outputs</text></g>
</svg>""",encoding='utf8')
    for script,ext in [('render','png'),('export_pdf','pdf'),('svg2pptx','pptx')]:
        run(scripts/(script+'.py'),svg,'-o',OUT/('pipeline.'+ext))
    im=Image.open(OUT/'pipeline.png').convert('RGB')
    expect(im.width>250 and min(c[0] for c in im.getextrema())<100,'FigGenie Chromium diagram')
    with fitz.open(OUT/'pipeline.pdf') as doc:
        expect(len(doc)==1 and abs(doc[0].rect.width-264)<1.5 and len(doc[0].get_drawings())>=3,'FigGenie vector PDF')
    with zipfile.ZipFile(OUT/'pipeline.pptx') as z:
        parts=z.read('ppt/slides/slide1.xml')
        expect(b'Transform' in parts and parts.count(b'<p:sp>')>=3,'FigGenie editable PPTX')
    return dict(width_px=im.width,equation_width_pt=round(eq[0]['w'],3))



def discovery_trial():
    """A deterministic local development fixture, never imported into users' work."""
    st=cli('start','--topic','Astra installation test only: counting unique integers','--mode','discover','--seconds',86400)
    expect(st['discovery']['until_reserve'] and st['budget']['limit']['reviews']==291
           and st['clock']['reserve_seconds']==28800,'Default continuous search and scaled review allowance')
    p=Path(st['project'])
    def act(verb,*args):
        return cli(verb,'--project',p,*args)
    def write(n,v):
        (p/n).write_text(v if isinstance(v,str) else json.dumps(v,ensure_ascii=False),encoding='utf8')
        return n
    write('data/values.csv','2,2,3,3,5,5\n')
    script="""import json,sys,os
from pathlib import Path
values=list(map(int,Path('data/values.csv').read_text('utf8').strip().split(',')))
n=len(values) if sys.argv[1]=='length' else len(set(values))
result=dict(count=n,error=abs(n-3))
if sys.argv[1]=='length':
    result['astra_signal']=dict(observation='Repeated values counted twice',alternative='Multiplicity or parsing',test='Repeat with a permutation')
Path(os.environ['ASTRA_RESULT']).write_text(json.dumps(result),encoding='utf8')
"""
    write('src/count.py',script)
    def card(title,**kw):
        return dict(question=title,decision='Choose counting rule',gap='Check multiplicity',why='Cheap deterministic fixture',
                    prediction='Exactly three',rival='All six',probe='Count on duplicates',reject_if='Positive error',
                    risk='Depends on order',control='Shuffle the rows',**kw)
    def test(key):
        return dict(script='src/count.py',inputs=['data/values.csv'],args=[key],metric='error',op='<=',threshold=0,timeout=20)
    data=dict(lens='nearest',basis='Installation fixture only',files=['data/values.csv'],
              options=[card('Read only a single row?',drop='The input contains multiple distinct values')])
    first=act('ideas','--file',write('first.json',data))
    expect(first['discovery']['action']=='generate' and first['discovery']['lens']=='transfer','New batch after all candidates rejected')
    data.update(lens='transfer',from_domain='Indexing',assumption='Identical integers denote the same record',
                options=[card('Count all records?',test=test('length')),card('Merge by exact identity?',test=test('set')),
                         card('Count transitions in sorted order?')])
    second=act('ideas','--file',write('second.json',data))
    auto=act('screen','--allow','I002','I003')
    expect([x['outcome'] for x in auto['trials']]==['drop','pass'] and auto['discovery']['active']=='I003'
           and auto['discovery']['queued']==['I004'],'Two real pilot executions, pivot and retained alternative')
    replay=cli('start','--topic',st['topic'])
    mem=act('recall')
    expect(not replay['created'] and replay['budget']['used']['runs']==2 and len(mem['signals'])==1
           and not act('check')['integrity_issues'],'Resume, anomaly and history integrity')
    def verdict(name,key):
        payload=dict(idea='I003',outcome=name,run=key,reason='Check integer identity on a separate fixture',
                     objection='The small test is not a general result',response='Keep the claim limited to this input')
        return act('judge','--file',write(name+'.json',payload))
    verdict('deepen',auto['trials'][-1]['run'])
    act('run','--phase','baseline','--script','src/count.py','--input','data/values.csv','--','length')
    write('data/independent.csv','11,17,11,13,19\n')
    evaluator=write('src/locked.py',"""import os,json
from pathlib import Path
items=Path('data/independent.csv').read_text().strip().split(',')
Path(os.environ['ASTRA_RESULT']).write_text(json.dumps(dict(count=len(set(items)),items=items)))
""")
    plan=dict(question='Count distinct integers on the new fixture?',baseline='Record count',metric='Count error',
              split='Independent values',holdout='Unseen fixture',stop='One deterministic pass',
              evaluator=evaluator,inputs=['data/independent.csv'],
              design=dict(decision='Exact count',effect='One value',unit='Fixed fixture',precision='Exhaustive',
                          repeats='Deterministic',interval='Full count',cost='One pass',isolation='Other values'))
    act('freeze','--plan',write('plan.json',plan))
    raw=act('run','--phase','confirm','--script',evaluator,'--plan','P001')
    raw_path='runs/'+raw['run']+'/result.json'
    review=write('src/review.py',"""import os,json,sys
from pathlib import Path
from collections import Counter
data=json.loads(Path(sys.argv[1]).read_text())
n=len(Counter(data['items']))
if n!=data['count'] or n!=4: raise ValueError('Mismatched counts')
Path(os.environ['ASTRA_RESULT']).write_text(json.dumps(dict(n=n)))
""")
    check=act('run','--phase','check','--script',review,'--input',raw_path,'--',raw_path)
    expect(check['agreement']['status']=='match' and check['agreement']['confirm']==raw['run'],'Independent recount matches confirmation')
    proof=write('review.md','Verified a single integer list using a separate counting method. Installation test only.')
    act('record','--file',p/write('evidence.json',[
        dict(type='review',text='Restricted to the local fixture',role='self',files=[proof]),
        dict(type='claim',text='Four distinct integers in this input',level='observed',files=[raw_path,'runs/'+check['run']+'/result.json'],
             basis='Verified independent count',boundary='Installation fixture only'),
        dict(type='ai',text='AI-assisted software check. No research inference.')]))
    prior=act('status')
    outcome=verdict('finish',check['run'])
    final=act('check')
    expect(outcome['continued'] and outcome['activated']=='I004' and final['discovery']['finished']==['I003']
           and final['discovery']['action']=='pilot','Completed branch preserved and next candidate automatically activated')
    expect(not final['integrity_issues'] and final['budget']==prior['budget'] and final['clock']['deadline']==st['clock']['deadline']
           and final['current_results']['successful_commands']==0,'No extra execution, budget reset or evidence leakage')
    return dict(batches=2,pilots=2,pivots=1,hypotheses=len(mem['matches']),finished=1,activated='I004',
                review_limit=st['budget']['limit']['reviews'],scope='Synthetic software test only')


def paired_trial():
    """Test the development-only branch, a mixed result and a read-only lookup."""
    st=cli('start','--topic','Astra installation only: paired development scores','--mode','discover')
    p=Path(st['project'])
    def act(verb,*args):
        return cli(verb,'--project',p,*args)
    def write(file,data):
        (p/file).write_text(data if isinstance(data,str) else json.dumps(data),encoding='utf8')
        return file
    cells=[dict(condition=g,unit=u,baseline=.60,candidate=b) for g,b in [('clear',.72),('haze',.56)] for u in ('x','y')]
    write('data/toy.json',dict(astra_pairs=cells))
    write('src/toy.py',"import shutil,os\nshutil.copyfile('data/toy.json',os.environ['ASTRA_RESULT'])\n")
    test=dict(script='src/toy.py',inputs=['data/toy.json'],metric='gain',op='>=',threshold=.02,
              paired=dict(conditions=['clear','haze'],units=['x','y'],bounds=[0,1]))
    opt=dict(question='Deploy across conditions?',decision='Choose policy',gap='Variation by condition',
             why='Check reversals',prediction='All conditions improve',rival='Only clear improves',
             probe='Matched pairs',reject_if='Below threshold',risk='Mix of groups',control='Evaluate separately',test=test)
    batch=write('batch.json',dict(basis='Synthetic data',files=['data/toy.json'],lens='counterexample',options=[opt]))
    act('ideas','--file',batch)
    r=act('screen','--allow','I001')['trials'][0]
    expect(r['outcome']=='park' and r['paired']['reversed'] and r['paired']['passed']==['clear']
           and math.isclose(r['measurement'],.04),'Mixed pilot parked even when the overall mean passes')
    before=(p/'events.jsonl').read_bytes()
    found=act('recall','--query','haze','--limit',1)['matches']
    trace=act('recall','--idea','I001','--limit',2)['events']
    expect(found[0]['matched_run']=='R001' and trace[0]['conditions']['reversed'] and trace[1]['id']=='R001',
           'Local decision and original run recovered')
    expect(before==(p/'events.jsonl').read_bytes() and not act('check')['integrity_issues'],'Read-only history preserved')


def main():
    os.chdir(OUT)
    d=cli('doctor')
    paths=d['optional_skills']
    expect(all(paths.values()) and d['icml_2027_local'] and d['gallery_index'] and not d['question_missing'],'Six helper routes and ICML template')
    for k in ('cns-figure-skill','figgenie-paper-diagram','good-question','good-story'):
        if Path(paths[k])!=(ROOT/k/'SKILL.md'):raise ValueError('Mismatched route: '+k)
    launch=cli('start','--topic','Offline self-test for memory use in small-batch inference')
    p=Path(launch['project'])
    expect(launch['created'] and p.parent==OUT/'research','Single direction')
    manuscript=cli('start','--topic','Offline empty manuscript workflow','--mode','fixed','--paper-workflow')
    expect(manuscript['paper_workflow'] and manuscript['brief']['required'] and not manuscript['brief']['current']
           and manuscript['submission']=='HOLD' and 'planning' in manuscript,'Manuscript safeguards and author hold')
    expect(manuscript['checks_version']==1 and manuscript['direction']['action']=='cards'
           and (CORE/'references/checkpoints.md').is_file(),'Staged checks available before development')
    q=Path(manuscript['project'])
    source_file=q/'source.txt'
    source_file.write_text('Synthetic test only',encoding='utf8')
    def call(op,data):
        f=q/'test.json'
        f.write_text(json.dumps(data),encoding='utf8')
        return cli(op,'--project',q,'--file',str(f) if op=='record' else f.name)
    call('record',dict(type='source',title='Offline test',depth='primary',file='source.txt',locator='line one',finding='Test only'))
    d=call('direction',dict(stage='cards',source='S001',candidate=dict(question='Count unique inputs',method='Sort',test='Keys repeat'),
          neighbor=dict(question='Count repeated inputs',method='Set',test='Keys collide')))['direction']
    first,second=[read(q/x) for x in d['files']]
    expect(first['A']==second['B'] and first['B']==second['A'] and d['action']=='blind','Anonymous reversed idea cards')
    d=call('direction',dict(stage='blind',cards=d['cards'],first='A',reverse='B',role='self',reason='Test only',probe='Empty case'))['direction']
    v=call('direction',dict(stage='value',cards=d['cards'],after=None,positive='same',negative='same',uncertain='same',
            next='change question',alternative='try subcase',remaining='test only',decision='continue'))
    expect(v['direction']['action']=='redirect' and v['submission']=='HOLD','Uninformative continuation redirected')
    data=plot()
    fig=diagram()
    (p/'method-en.txt').write_text('Autoregressive text decoding with distributed memory management of key value caches and mixed batch scheduling for language model inference.',encoding='utf8')
    gallery=cli('gallery','--project',p,'--brief','method-en.txt')
    picked=read(Path(gallery['sources']))['results']
    expect(gallery['candidates']==9 and len(picked)==9 and Path(gallery['sheet']).stat().st_size>5000 and all(x['url'] for x in picked),'Nine AI references and source links')
    system=json.loads(run(FIG/'scripts/find_exemplars.py','--domain','machine learning inference','--content','GPU cache scheduling','--json'))
    expect(bool(system),'Systems reference search')
    cli('paper','--project',p)
    shutil.copyfile(OUT/'numeric.pdf',p/'paper/numeric.pdf')
    prep=cli('preflight','--project',p,'--tex','paper/main.tex','--pdf','paper/numeric.pdf')
    follow=cli('audit','--project',p)
    expect(prep['postdraft']['action']=='verify' and prep['postdraft']['blockers'] and len(prep['postdraft']['tasks'])==9
           and follow['resumed'] and not follow['postdraft']['author_approved'] and follow['submission']=='HOLD',
           'Unfinished paper routed to post-draft audit with no sign-off')
    points=read(p/prep['postdraft']['inventory'])['points']
    owners={'method':'challenge','question':'claims','citation':'claims','notation':'reader','figure':'reader','limitation':'revision'}
    owners.update(abstract='reader',math='reader',skim='reader',synthesis='revision',rivals='novelty')
    mapped={x['kind']:x['owner'] for x in points.values()}
    expect(all(mapped.get(k)==v for k,v in owners.items()) and not follow['postdraft']['author_approved'],
           'Existing and new checks share one review packet')
    expect(prep['postdraft']['skim_limit_seconds']==180 and (p/prep['postdraft']['skim']).is_file()
           and 'logic' in prep['postdraft']['point_counts'] and read(p/prep['postdraft']['packet'])['scan']==prep['postdraft']['scan'],
           'Anonymous timed assignment, argument coverage and author hold')
    expect(len(prep['executed'])==3 and not prep['skipped'] and prep['submission']=='HOLD','Three manuscript checks')
    state=cli('check','--project',p)
    expect(not state['integrity_issues'] and state['submission']=='HOLD','Project integrity')
    discovery=discovery_trial()
    paired_trial()
    record={'discovery':discovery,'passed':STEPS,'numeric':data,'diagram':fig,'reference_ids':[v['id'] for v in picked],
            'scope':'Local installation test only. No study or manuscript submission.'}
    (OUT/'verified.json').write_text(json.dumps(record,indent=2,ensure_ascii=False),encoding='utf8')


if __name__=='__main__':
    main()
