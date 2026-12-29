"""Pin observed dependencies at freeze, then verify the actual confirmation path."""
from pathlib import Path
import sys
from journal import changes, evidence, inside, load, obj_hash, require, sha, write_json

ENTRY=Path(__file__).with_name('trace_entry.py').resolve()


def command(folder,mode,allowed,code,params):
    file=folder/'trace.json'
    write_json(file,dict(mode=mode,allowed=list(allowed)))
    return [sys.executable,'-I','-B','-u',str(ENTRY),str(file),str(code),*params]


def collect(p,folder):
    path=folder/'observed.json'
    require(path.is_file(),'没有运行时读取记录，不能确认实际执行路径')
    data=load(path)
    files={};regular=[]
    for name in data['reads']:
        if Path(name).name=='__init__.py':
            file=inside(p,name,exists=False)
            require(file.is_file(),'导入模块缺失')
            files[name]=sha(file)
        else:
            regular.append(name)
    data['digests']={**files,**evidence(p,regular)}
    return data


def prepare(p,rows,plan,audit,data_map,dependencies):
    cr=next(r for r in rows if r['type']=='run' and r['id']==audit['controls']['run'])
    trace=cr.get('trace',{})
    observed=trace.get('digests',{})
    require(observed and not trace['denied'] and not changes(p,observed),
            '自检入口、导入模块或配置变化。核实后重做同版本自检')
    require(not set(observed.values())&set(data_map.values()),'自检曾打开确认输入，必须换用未使用的数据')
    before=set(dependencies)
    dependencies.update(observed)
    runtime=plan.get('runtime',{})
    require(isinstance(runtime,dict) and all(isinstance(k,str) and k and
            type(v) in (str,int,float,bool) for k,v in runtime.items()),'runtime 仅登记有效开关、权重版本或缓存标识')
    return dict(auto_locked=sorted(set(dependencies)-before),resolved_keys=sorted(runtime),
                expected=obj_hash(runtime),scope='Python-visible project files')


def check(trace,locked,policy,result):
    require(not trace['denied'],'出现未登记读取或改写，按记录复核')
    require(all(locked.get(k)==v for k,v in trace['digests'].items()),'实际读取的模块或输入与计划不符')
    keys=policy['resolved_keys']
    actual=result.get('runtime',{}) if isinstance(result,dict) else {}
    require(isinstance(actual,dict) and set(actual)==set(keys) and obj_hash(actual)==policy['expected'],
            '生效开关、权重或缓存标识与冻结版本不符，撤回本次结果')
    trace.update(resolved='matched' if keys else 'not_instrumented',
                 visibility='partial' if trace['outside_files'] else 'project_reads')
