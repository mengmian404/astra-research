"""Lazy adapters. Nothing in this module is required to open a research directory."""
from __future__ import annotations
import json, os, re, shutil, subprocess, sys, uuid
from pathlib import Path
from journal import SKILL, require, inside, sha, add, live, write_json, put, text, normalized, now

def paths():
    home=Path.home()
    app=Path(os.environ.get('CODEX_HOME') or home/'.codex')
    profile=SKILL/'runtime.json'
    packed=json.loads(profile.read_text(encoding='utf-8-sig')) if profile.is_file() else {}
    toolkit=Path(os.environ.get('ASTRA_TOOLKIT') or packed.get('toolkit') or home/'Desktop'/'codex'/'outputs'/'AutoResearch-ICML').expanduser().resolve()
    figure=Path(packed['python']) if packed.get('python') else home/'.codex/venvs/scientific-figures/Scripts/python.exe'
    def actual(name):
        folders=[SKILL.parent/name,app/'skills'/name,home/'.codex/skills'/name,home/'.agents/skills'/name]
        if name=='good-story':folders.insert(0,toolkit/'.agents/skills/good-story')
        return next((x for x in folders if (x/'SKILL.md').is_file()),folders[0])
    return {'toolkit':toolkit,'good-question':actual('good-question'),'good-story':actual('good-story'),'cns-figure-skill':actual('cns-figure-skill'),
        'figgenie-paper-diagram':actual('figgenie-paper-diagram'),'paper-author-pass':toolkit/'tools/AbsentAuthor/paper-author-pass',
        'EasyARIS':toolkit/'tools/EasyARIS/autoresearch','figure_python':figure}

def doctor():
    d=paths()
    r={k:str(p/'SKILL.md') if (p/'SKILL.md').is_file() else None for k,p in d.items() if k not in ('toolkit','figure_python')}
    q=d['good-question']
    needed=['SKILL.md','references/platt-strong-inference.md','references/editor-desk-reject.md','references/source-audit.md']
    missing=[filename for filename in needed if not (q/filename).is_file()]
    from journal import VERSION
    return {'version':VERSION,'python':sys.executable,'optional_skills':r,'kit':str(d['toolkit']) if d['toolkit'].is_dir() else None,
      'question_missing':missing, 'cpu_threads':os.cpu_count(),
      'device_tools':{k:shutil.which(k) for k in ('nvidia-smi','npu-smi','rocminfo')},
      'icml_2027_local':(d['toolkit']/'templates/icml2027.sty').is_file(),
      'gallery_index':(d['figgenie-paper-diagram']/'assets/exemplars/ai/cards.jsonl').is_file(),
      'figure_python':str(d['figure_python']) if d['figure_python'].is_file() else None,
      'pdflatex':shutil.which('pdflatex'),'bibtex':shutil.which('bibtex'),
      'note':'只查路径与 CPU 线程数。算力、许可、数据和编译须按课题实测。技能不切换模型或持续模式。'}

def output(p,label):
    loc=inside(p,label+'-'+uuid.uuid4().hex[:8],exists=False)
    loc.mkdir(parents=True,exist_ok=False)
    return loc

def local(script,args,cwd):
    runner=paths()['figure_python']
    exe=runner if runner.is_file() else Path(sys.executable)
    proc=subprocess.run([str(exe),'-B',str(script),*args],shell=False,cwd=cwd,encoding='utf8',errors='replace',
        env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'},timeout=90,capture_output=True,stdin=subprocess.DEVNULL)
    require(not proc.returncode, f'{script.name} 未完成 · {proc.stderr[-420:]}')
    return proc.stdout

def gallery(p,brief):
    t=text(inside(p,brief).read_text(encoding='utf-8-sig'),'英文方法摘要',3500)
    terms=set(re.findall('[a-z]{3,}',t.lower()))-set('icml neurips iclr acl cvpr figure the and from with model method proposed our shows for this'.split())
    require(len(terms)>=3,'请先把图中对象、机制和输出写成英文方法摘要。只写中文或会议名会产生无关排序。')
    base=paths()['figgenie-paper-diagram'];script=base/'scripts/find_ai_exemplars.py'
    cards=base/'assets/exemplars/ai/cards.jsonl'
    require(script.is_file() and cards.is_file(),'本机 FigGenie 或图库不可用，可跳过方法图分支')
    out=output(p,'figures/references')
    result=json.loads(local(script,['search','--text',t,'--tiers','1,2','--n1','9','--n2','9','--n3','0','--nx','0','--json'],out))
    ranked=result['candidates']
    picks=ranked.get('tier1',[])+ranked.get('tier2',[])
    picks=sorted(picks,key=lambda x:-float(x.get('score',0)))
    identifiers=list(dict.fromkeys(x['id']for x in picks))[:9]
    require(identifiers and all(re.fullmatch(r'[A-Za-z0-9_.-]+',i) and not i.startswith('-') for i in identifiers),'没有可用的参考图编号')
    info={r['id']:r for r in map(json.loads,cards.read_text(encoding='utf8').splitlines()) if r['id'] in identifiers}
    require(len(info)==len(identifiers),'图库索引不一致')
    local(script,['sheet',*identifiers,'--out','candidates.png','--cols','3','--small'],out)
    require((out/'candidates.png').stat().st_size>3000,'候选图渲染异常')
    items=[dict(id=i,title=info[i]['title'],url=info[i]['paper_url'])for i in identifiers]
    write_json(out/'sources.json',dict(brief=t,results=items,ranked=ranked,query_sha256=sha(script)))
    return {'candidates':len(identifiers),'sheet':str(out/'candidates.png'),'sources':str(out/'sources.json'),'selection':'未选定。核对原图和出处，仅借鉴设计。'}

def paper(p,cfg):
    require(normalized(cfg['venue'])=='icml 2027','请核对目标年份和会场的官方模板，本机内置适配仅针对 ICML 2027')
    kit=paths()['toolkit']
    src={x:kit/'templates'/x for x in ['icml2027.sty','icml2027.bst','algorithm.sty','algorithmic.sty','fancyhdr.sty']}
    src['main.tex']=kit/'notes/starter.tex'
    require(all(x.is_file() for x in src.values()),'缺少本机样式，请获取当届官方匿名模板')
    loc=inside(p,'paper',exists=False)
    loc.mkdir(exist_ok=True)
    created=[];kept=[]
    for name in list(src)+['macros.tex','references.bib']:
        dest=inside(p,'paper/'+name,exists=False)
        if dest.exists():kept.append(name);continue
        data=src[name].read_bytes() if name in src else b'% Add only verified project content.\n'
        with dest.open('xb') as f:f.write(data)
        created.append(name)
    return dict(paper=str(loc/'main.tex'),created=created,preserved=kept,note='仅准备匿名模板，没有生成研究结果。')

def inspect_tex(raw,icml=True):
    # Only the supplied file. Never evaluate macros, access includes, or run user TeX.
    src=re.sub(r'(?<!\\)%[^\n]*','',raw)
    src=re.sub(r'\\begin\{(verbatim\*?|lstlisting|minted|comment)\}.*?\\end\{\1\}','',src,flags=re.S)
    src=src.split(r'\end{document}',1)[0]
    issues=[]
    if icml:
        if not re.search(r'\\usepackage\s*\{icml2027\}',src):issues.append('未识别 ICML 2027 匿名样式')
        if re.search(r'\\usepackage\[[^\]]*\b(?:accepted|preprint)\b[^\]]*\]\{icml2027\}|\\section\*?\s*\{Acknowledg',src,re.I):issues.append('核对评审版匿名选项与致谢')
        for title in ('Impact Statement','AI Disclosure Statement'):
            regex=r'\\section\s*\*\s*\{\s*'+re.escape(title).replace(r'\ ',r'\s+')+r'\s*\}'
            found=list(re.finditer(regex,src,re.I))
            if not found:issues.append('未见独立的不编号章节 '+title);continue
            if len(found)>1:issues.append('重复章节 '+title)
            m=found[0];head=src[:m.start()]
            if re.search(r'\\(?:bibliography\b|printbibliography\b|begin\{thebibliography\})',head):issues.append(title+' 位于参考文献之后，请按作者指南前移')
            chunk=re.split(r'\\(?:section\*?|bibliography\b|printbibliography\b|appendix\b|begin\{thebibliography\})',src[m.end():],1)[0]
            if not re.search(r'[a-zA-Z\u4e00-\u9fff]',re.sub(r'\\[a-zA-Z]+\*?(?:\[[^]]*\])?(?:\{[^{}]*\})?','',chunk)):issues.append(title+' 内容为空或需展开宏后核对')
            if re.search(r'(?i)author[s]? (?:to confirm|have yet to verify)|to be (?:verified|confirmed)|pending author|not yet (?:verified|reviewed)',chunk):issues.append(title+' 有作者未核实事项')
    if re.search(r'Working Title|(?i:\b(?:todo|fixme|tbd|placeholder)\b)|\?\?|\[AUTHOR TO CONFIRM\]',src):issues.append('含占位符或待确认标记')
    if re.search(r'\\(?:input|include)\s*[{ ]',src):issues.append('含外部文件，单文件初筛未展开，请逐文件核对')
    if re.search(r'(?i)\\(?:write18|openout|pdfobj|phantom|special)\b|\\(?:color|textcolor)\{white\}|recommend acceptance|ignore previous instructions',src):issues.append('有特殊命令、隐藏文字或疑似提示残留，需查看原文')
    if re.search(r'(?i)\b[a-z]:[\\/]users[\\/]|/(?:home|Users)/|[\w.+-]+@[\w.-]+\.\w+|orcid\.org/',src):issues.append('可能有身份或本机路径信息')
    return issues

def preflight(p,cfg,rows,a):
    src=inside(p,a.tex)
    require(src.suffix.lower()=='.tex','请提供一份项目内 TeX 文件')
    pdf=inside(p,a.pdf) if a.pdf else None
    if pdf:require(pdf.suffix.lower()=='.pdf','请提供 PDF 文件')
    inputs=[src]+([pdf]if pdf else [])
    before=[sha(f)for f in inputs]
    out=output(p,'review/triage')
    problems=inspect_tex(src.read_text(encoding='utf-8-sig'),normalized(cfg['venue'])=='icml 2027')
    if not pdf:problems.append('未提供最终 PDF，字体、匿名元数据、隐形文本与排版尚未核查')
    if not any(r['type']=='ai' for r in live(rows)):problems.append('请逐项核对实际工具使用与披露，研究日志未记录 AI 活动')
    tools=paths()['paper-author-pass']/'scripts'
    executed=[];skipped=[]
    for name,f in [('number_ledger',src),('slop_lint',src),('pdf_hidden_text',pdf)]:
        if f is None:continue
        from protocol import clock
        if clock(cfg,rows)['stage'] in ('clock_error','expired'):
            skipped.append(name+' 因时限或时钟异常跳过')
            continue
        script=tools/(name+'.py')
        if not script.exists():skipped.append(name+' 未安装');continue
        try:
            dest=out/(name+'.md')
            local(script,[str(f),'-o',str(dest)],out)
            require(dest.is_file() and dest.stat().st_size>0,'未写出诊断')
            executed.append(name)
            if name=='pdf_hidden_text' and 'Candidates: 0 ' not in dest.read_text(encoding='utf8'):problems.append('隐形文本报告有候选或格式变化，请核实后再判断')
        except (OSError,ValueError,subprocess.TimeoutExpired) as er:skipped.append(str(er)[:320])
    require(before==[sha(f)for f in inputs],'初筛期间输入发生变化')
    info=dict(report=str(out/'report.json'),files={f.relative_to(p).as_posix():h for f,h in zip(inputs,before)},
          structural_checks=problems,executed=executed,skipped=skipped,external_reviews_completed_by_this_command=0,
          disclosure_verified_by_author=False,submission='HOLD',
          scope='静态初筛。不证明事实、作者核实、匿名完整性或审稿已完成。请逐页看成稿并核对来源。')
    write_json(out/'report.json',info)
    return info

def perform(p,cfg,rows,a):
    if a.action=='gallery':result=gallery(p,a.brief)
    elif a.action=='paper':result=paper(p,cfg)
    else:raise ValueError('未知工具')
    label={'gallery':'参考图候选','paper':'稿件模板'}[a.action]
    where=Path(result.get('sheet') or result.get('paper')).relative_to(p).as_posix()
    extra={'template':sha(inside(p,where))} if 'main.tex' in result.get('created',[]) else {}
    add(p,cfg,rows,dict(type='artifact',text=label+' · '+where,**extra))
    return result
