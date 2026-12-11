"""Controlled build experiments: fixed code, bounded config, local artifacts only."""
from __future__ import annotations
import contextlib
import hashlib
import importlib.metadata as md
import json
import os
import shlex
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import zipfile

ROOT=Path(__file__).resolve().parents[1]
CASE_LIST=[
 ('metadata-static','Static metadata and a regular wheel','Inspect how project fields become METADATA and entry points.'),
 ('dynamic-version','Backend-computed version','Read an allowed source attribute and compare generated Version metadata.'),
 ('backend-path','An in-tree backend boundary','Observe actual hook arguments, return values and build-context identity.'),
 ('remapped-package-dir','Map a package name to another directory','Compare logical import name and physical source path in the wheel.'),
 ('include-exclude','Filter discovered packages','Observe package-name patterns and subpackage selection in an actual wheel.'),
 ('namespace-package','Package implicit namespaces','Build directories without __init__.py and inspect installed origin/path.'),
 ('package-data','Include a runtime resource','Read a selected non-code file from a fresh installed wheel.'),
 ('exclude-data','Exclude an expected resource','Build succeeds but resource access fails in a clean target environment.'),
 ('readme-missing','A missing metadata input','Observe the actual backend warning/error rather than inventing a result.'),
 ('wrong-root','Wrong discovery root','Find the first failing phase or inspect a metadata-only artifact if built.'),
 ('backend-missing','Unavailable backend module','Separate backend import failure from runtime import failure.'),
 ('requirement-impossible','Unsatisfied build requirement','Default isolation cannot obtain the declared backend from the offline catalog.'),
 ('python-incompatible','Unsupported target interpreter','Compare build metadata production with installer rejection.'),
 ('static-dynamic-conflict','Conflicting metadata ownership','Declare version both statically and dynamically and observe schema rejection.'),
 ('strict-editable','Strict editable file exposure','Compare existing-source edits and newly created module visibility.'),
 ('hook-editable','Editable import-hook strategy','Use a remapped layout and inspect backend-generated finder files.'),
 ('native-extension','Compile a native Python module','Inspect platform-tagged wheel and run the extension in a clean target.'),
 ('uninstall','Installation ownership and removal','Compare actual before/after paths and retained user-created files.'),
 ('dev-extra','Select a published extra','Install a controlled original dev dependency and inspect conditional metadata.'),
 ('build-hook-transcript','Hook negotiation across frontends','Capture backend requirements/metadata/wheel/sdist hooks and their inputs.'),
 ('local-install','Install directly from a local project','Capture pip install <project>, including backend preparation and target installation.'),
 ('local-dev-install','Install a local project with its dev extra','Capture pip install <project>[dev] and conditional dependency selection.'),
 ('flat-src','Flat layout versus src layout','Compare accidental checkout visibility with installation away from source.'),
 ('entry-points','Metadata consumers and plugin loading','Inspect console/GUI/plugin entry-point groups, wrapper bytes and a safe plugin call.'),
 ('dynamic-build-dependency','Hook-reported build requirement','Observe a second provisioning pass that affects the backend but not runtime requirements.'),
]
CASES={x[0]:dict(id=x[0],title=x[1],question=x[2],evidence='Measured execution when run; saved runs retain original tool versions') for x in CASE_LIST}


def isolated_environment(base: Path) -> dict[str, str]:
    """All phase writes/configuration live in this run, including pip and compiler caches.

    Do not copy os.environ: pip target/prefix/config settings can redirect even a
    venv's install. The executable is absolute; child tools use the OS tool path.
    """
    home, temporary = base / 'home', base / 'tmp'
    home.mkdir(exist_ok=True)
    temporary.mkdir(exist_ok=True)
    return {'PATH': os.defpath, 'HOME': str(home), 'TMPDIR': str(temporary),
            'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8', 'PYTHONNOUSERSITE': '1',
            'PIP_CONFIG_FILE': os.devnull, 'PIP_DISABLE_PIP_VERSION_CHECK': '1',
            'PIP_NO_INDEX': '1', 'PIP_NO_CACHE_DIR': '1',
            'PIP_FIND_LINKS': str(ROOT / 'artifacts')}


def native_toolchain() -> dict[str, str]:
    """Resolve host tools once without inheriting compiler flags or relative PATH entries.

    Trusted installed compilers can live in /usr/local or Homebrew. Child PATH
    contains only their directories and the OS defaults, not the full host PATH.
    """
    search = os.pathsep.join(p for p in os.environ.get('PATH', os.defpath).split(os.pathsep)
                             if p and Path(p).is_absolute())
    cc = shutil.which('gcc', path=search) or 'gcc'
    cxx = shutil.which('g++', path=search) or 'g++'
    directories = [str(Path(p).parent) for p in (cc, cxx) if Path(p).is_absolute()]
    path = os.pathsep.join(dict.fromkeys([*directories, *os.defpath.split(os.pathsep)]))
    return {'CC': shlex.quote(cc), 'CXX': shlex.quote(cxx),
            'LDSHARED': shlex.join([cc, '-shared']), 'PATH': path}

# All Python code below belongs to original fixed specimens. Editor text never supplies code.
BACKEND='''from setuptools import build_meta as _impl
from pathlib import Path
import json,sys,os,importlib.metadata as md

def _invoke(name,*args,**kwargs):
    before={"hook":name,"args":args,"kwargs":kwargs,"cwd":os.getcwd(),"python":sys.version,"executable":sys.executable,"prefix":sys.prefix,"path":sys.path,"setuptools":md.version("setuptools")}
    try:
        result=getattr(_impl,name)(*args,**kwargs)
        before["returned"]=result
        return result
    except BaseException as e:
        before["raised"]={"type":type(e).__name__,"message":str(e)}
        raise
    finally:
        with open(Path(__file__).resolve().parent.parent/".lab-hooks.jsonl","a") as f: f.write(json.dumps(before,default=str)+"\\n")

def get_requires_for_build_wheel(config_settings=None):return _invoke("get_requires_for_build_wheel",config_settings)
def get_requires_for_build_sdist(config_settings=None):return _invoke("get_requires_for_build_sdist",config_settings)
def prepare_metadata_for_build_wheel(metadata_directory,config_settings=None):return _invoke("prepare_metadata_for_build_wheel",metadata_directory,config_settings)
def build_wheel(wheel_directory,config_settings=None,metadata_directory=None):return _invoke("build_wheel",wheel_directory,config_settings,metadata_directory)
def build_sdist(sdist_directory,config_settings=None):return _invoke("build_sdist",sdist_directory,config_settings)
def get_requires_for_build_editable(config_settings=None):return _invoke("get_requires_for_build_editable",config_settings)
def prepare_metadata_for_build_editable(metadata_directory,config_settings=None):return _invoke("prepare_metadata_for_build_editable",metadata_directory,config_settings)
def build_editable(wheel_directory,config_settings=None,metadata_directory=None):return _invoke("build_editable",wheel_directory,config_settings,metadata_directory)
'''
NATIVE='''#define PY_SSIZE_T_CLEAN
#include <Python.h>
static PyObject *add_one(PyObject *self,PyObject *value){
 PyObject *one=PyLong_FromLong(1); if(!one)return NULL;
 PyObject *result=PyNumber_Add(value,one); Py_DECREF(one);return result;
}
static PyMethodDef methods[]={{"add_one",add_one,METH_O,"Add one using the numeric protocol."},{NULL,NULL,0,NULL}};
static struct PyModuleDef module={PyModuleDef_HEAD_INIT,"_native",NULL,-1,methods};
PyMODINIT_FUNC PyInit__native(void){return PyModule_Create(&module);}
'''

def fixed_project(base:Path,case:str):
    project=base/'project';shutil.copytree(ROOT/'specimen',project,ignore=shutil.ignore_patterns('build','*.egg-info','dist','__pycache__'))
    init=project/'src/trace_probe/__init__.py';init.write_text('__version__ = "0.4.2"\n'+init.read_text())
    text=(project/'pyproject.toml').read_text()
    if case=='dynamic-version':
        text=text.replace('version = "0.1.0"','dynamic = ["version"]')+'\n[tool.setuptools.dynamic]\nversion = {attr = "trace_probe.__version__"}\n'
    elif case in ('backend-path','build-hook-transcript','dynamic-build-dependency'):
        b=project/'_backend';b.mkdir();(b/'lab_backend.py').write_text(BACKEND)
        (project/'MANIFEST.in').write_text('include _backend/*.py\n')
        if case=='dynamic-build-dependency':
            body=BACKEND.replace('result=getattr(_impl,name)(*args,**kwargs)','result=getattr(_impl,name)(*args,**kwargs)\n        if name=="get_requires_for_build_wheel":result=list(result)+["lab-dev-sentinel==1.0"]')
            body=body.replace('"setuptools":md.version("setuptools")','"setuptools":md.version("setuptools"),"build_sentinel_version":next((d.version for d in md.distributions() if d.metadata["Name"]=="lab-dev-sentinel"),None)')
            (b/'lab_backend.py').write_text(body)
        text=text.replace('build-backend = "setuptools.build_meta"','build-backend = "lab_backend"\nbackend-path = ["_backend"]')
    elif case in ('remapped-package-dir','hook-editable'):
        shutil.move(project/'src/trace_probe',project/'implementation');shutil.rmtree(project/'src')
        at=text.index('[tool.setuptools.packages.find]');end=text.index('[tool.setuptools.package-data]',at)
        text=text[:at]+'[tool.setuptools]\npackages = ["trace_probe"]\npackage-dir = {trace_probe = "implementation"}\n\n'+text[end:]
    elif case=='include-exclude':
        for name in ('kept','hidden'):
            p=project/'src/trace_probe'/name;p.mkdir();(p/'__init__.py').write_text(f'IDENTITY = "{name}"\n')
        text=text.replace('namespaces = false','namespaces = false\ninclude = ["trace_probe*"]\nexclude = ["trace_probe.hidden*"]')
    elif case=='namespace-package':
        p=project/'src/acme/metrics';p.mkdir(parents=True);(p/'counter.py').write_text('VALUE = 17\n')
        text=text.replace('namespaces = false','namespaces = true')
    elif case=='exclude-data':text+='\n[tool.setuptools.exclude-package-data]\ntrace_probe = ["message.txt"]\n'
    elif case=='readme-missing':text=text.replace('readme = "README.md"','readme = "MISSING.md"')
    elif case=='wrong-root':text=text.replace('where = ["src"]','where = ["lib"]')
    elif case=='backend-missing':text=text.replace('setuptools.build_meta','missing_backend_lab')
    elif case=='requirement-impossible':text=text.replace('setuptools>=77','setuptools==0.0.0')
    elif case=='python-incompatible':text=text.replace('requires-python = ">=3.12"','requires-python = ">=99"')
    elif case=='static-dynamic-conflict':text=text.replace('version = "0.1.0"','version = "0.1.0"\ndynamic = ["version"]')
    elif case=='native-extension':
        (project/'native.c').write_text(NATIVE)
        (project/'setup.py').write_text('from setuptools import setup, Extension\nsetup(ext_modules=[Extension("trace_probe._native", ["native.c"])])\n')
    elif case in ('dev-extra','local-dev-install'):text=text.replace('dev = ["pytest>=8", "mypy>=1.10"]','dev = ["lab-dev-sentinel==1.0"]')
    elif case=='entry-points':text+='\n[project.gui-scripts]\ntrace-probe-gui = "trace_probe.cli:main"\n\n[project.entry-points."lab.inspectors"]\nsample = "trace_probe:message"\n'
    (project/'pyproject.toml').write_text(text)
    return project

def validate_override(text:str):
    """Allow real field experiments without selecting arbitrary executable hooks/inputs."""
    if not isinstance(text,str) or len(text.encode())>30000:raise ValueError('TOML text limit: 30000 bytes')
    data=tomllib.loads(text);build=data.get('build-system',{})
    if not isinstance(build,dict) or build.get('build-backend')!='setuptools.build_meta':raise ValueError('Editable builds use only the fixed setuptools.build_meta backend; in-tree backend is a separate fixed case.')
    if set(build)-{'requires','build-backend'}:raise ValueError('Backend paths and extra build-system keys use fixed cases only.')
    if build.get('requires')!=['setuptools>=77']:raise ValueError('Build requirements are fixed to setuptools>=77; failure variants have separate cases.')
    allowed_project={'name','version','description','readme','requires-python','dependencies','optional-dependencies','scripts','dynamic'}
    project=data.get('project',{})
    if not isinstance(project,dict) or set(project)-allowed_project:raise ValueError('Unsupported project metadata field for this fixed specimen')
    if project.get('readme','README.md') not in ('README.md','MISSING.md'):raise ValueError('readme must be README.md or MISSING.md in this specimen')
    if project.get('dependencies',[])!=['packaging>=24']:raise ValueError('Runtime dependency fixed to packaging>=24; requirement experiments use the dependency lab.')
    if project.get('optional-dependencies',{}) not in ({'dev':['pytest>=8','mypy>=1.10']},{'dev':['lab-dev-sentinel==1.0']},{}):raise ValueError('Only the fixed development extras are supported here')
    scripts=project.get('scripts',{})
    if not isinstance(scripts,dict) or set(scripts)-{'trace-probe'} or any(v!='trace_probe.cli:main' for v in scripts.values()):raise ValueError('Console target is fixed to trace_probe.cli:main')
    tool=data.get('tool',{})
    if not isinstance(tool,dict) or set(tool)-{'setuptools','pytest','mypy','ruff'}:raise ValueError('Unsupported tool table')
    st=tool.get('setuptools',{})
    if not isinstance(st,dict) or set(st)-{'packages','package-dir','package-data','exclude-package-data','include-package-data','dynamic'}:raise ValueError('Unsupported setuptools setting for bounded live build')
    if 'dynamic' in st and st['dynamic']!={'version':{'attr':'trace_probe.__version__'}}:raise ValueError('Dynamic metadata uses only the fixed __version__ attribute')
    pd=st.get('package-dir',{})
    if pd not in ({},{'':'src'},{'trace_probe':'src/trace_probe'}):raise ValueError('Unsupported mapping; use the fixed remapped-package-dir experiment for alternate layout')
    packages=st.get('packages',{})
    if isinstance(packages,list):
        if packages!=['trace_probe']:raise ValueError('Explicit list must name trace_probe')
    elif isinstance(packages,dict):
        if set(packages)-{'find'}:raise ValueError('Only package finder settings supported')
        find=packages.get('find',{})
        if not isinstance(find,dict) or set(find)-{'where','include','exclude','namespaces'}:raise ValueError('Unsupported finder setting')
        where=find.get('where',['.'])
        if not isinstance(where,list) or not all(p in ('src','.','lib') for p in where):raise ValueError('Discovery roots: src, . or lib only')
        for key in ('include','exclude'):
            value=find.get(key,[])
            if not isinstance(value,list) or not all(isinstance(p,str) and len(p)<100 and '/' not in p and '\\' not in p for p in value):raise ValueError('Use short package-name patterns')
    else:raise ValueError('Invalid packages configuration')
    for key in ('package-data','exclude-package-data'):
        value=st.get(key,{})
        if not isinstance(value,dict) or set(value)-{'trace_probe','*'}:raise ValueError('Data keys must be trace_probe or *')
        if any(not isinstance(patterns,list) or any(p not in ('*.txt','message.txt') for p in patterns) for patterns in value.values()):raise ValueError('Data patterns restricted to specimen text resource')
    return data

def build_case(case:str,text_override=None,retain_artifacts=False):
    if case not in CASES:raise ValueError('Unknown controlled experiment')
    if text_override is not None:
        if case!='metadata-static':raise ValueError('Editable config is supported only for metadata-static')
        validate_override(text_override)
    logs=[];result={'id':case,'title':CASES[case]['title'],'evidence':'Measured execution','versions':{},'commands':logs,'artifacts':[],'hooks':[],'observations':[],'limitations':['Fixed original specimen and local wheelhouse. This is not a general code execution sandbox. No public index or learner files are accessed.']}
    toolchain = native_toolchain() if case == 'native-extension' else {}
    def run(argv,cwd,phase):
        context=isolated_environment(base)
        context.update(toolchain)
        started=time.monotonic()
        p=subprocess.run(list(map(str,argv)),cwd=cwd,env=context,capture_output=True,text=True,timeout=90)
        logs.append({'phase':phase,'command':list(map(str,argv)),'cwd':str(cwd),'environment':context,'stdout':p.stdout,'stderr':p.stderr,'exit_code':p.returncode,'elapsed_seconds':round(time.monotonic()-started,4)})
        return p
    def entries(archive):
        with zipfile.ZipFile(archive) as z:
            files=[]
            for name in z.namelist():
                b=z.read(name);binary=b'\0' in b[:4000]
                files.append({'path':name,'size':len(b),'sha256':hashlib.sha256(b).hexdigest(),'text':None if binary or len(b)>100000 else b.decode(errors='replace'),'binary':binary})
            return files
    with tempfile.TemporaryDirectory(prefix='fde-workbench-') as temp:
        base=Path(temp);project=fixed_project(base,case)
        if text_override is not None:(project/'pyproject.toml').write_text(text_override)
        result['configuration']=(project/'pyproject.toml').read_text()
        # Current available interpreter builds artifacts; exact CPython execution probes are separate.
        result['versions']={'python':sys.version,**{n:md.version(n) for n in ('pip','setuptools','packaging')}}
        env=base/'target';python=env/'bin/python'
        created=run([sys.executable,'-I','-m','venv',env],base,'create disposable environment')
        if created.returncode:
            result['status']='environment-unavailable';return result
        bootstrap=run([python,'-m','pip','install','--no-index','--find-links',ROOT/'artifacts','pip==26.2.2','setuptools','packaging'],base,'provision target build tools')
        if bootstrap.returncode:
            result['status']='environment-unavailable';return result
        identity=run([python,'-c','import json,sys,importlib.metadata as m; print(json.dumps({"python":sys.version,"executable":sys.executable,"prefix":sys.prefix,"base_prefix":sys.base_prefix,"versions":{n:m.version(n) for n in ["pip","setuptools","packaging"]}}))'],base,'target interpreter and tool identity')
        result['target_identity']=json.loads(identity.stdout) if identity.returncode==0 else None
        if result['target_identity'] is None:
            result['status']='environment-unavailable';return result
        result['host_versions']=result.pop('versions')
        result['versions']={'python':result['target_identity']['python'],**result['target_identity']['versions']} if result['target_identity'] else {}
        before={str(p.relative_to(env)) for p in env.rglob('*') if p.is_file()}
        output=base/'wheels';output.mkdir()
        if case=='flat-src':
            flat=base/'flat-project';shutil.copytree(project,flat)
            shutil.move(flat/'src/trace_probe',flat/'trace_probe');shutil.rmtree(flat/'src')
            (flat/'pyproject.toml').write_text((flat/'pyproject.toml').read_text().replace('where = ["src"]','where = ["."]'))
            for label,directory in [('src checkout before install',project),('flat checkout before install',flat),('outside both checkouts before install',base)]:
                run([python,'-c','import trace_probe; print(trace_probe.__file__)'],directory,label)
        if case in ('strict-editable','hook-editable'):
            mode=['--config-settings','editable_mode=strict'] if case=='strict-editable' else []
            built=run([python,'-m','pip','install','--no-build-isolation','--no-deps','--editable',project,*mode],base,'build/install editable')
            if built.returncode==0:
                init=project/('implementation/__init__.py' if case=='hook-editable' else 'src/trace_probe/__init__.py')
                probe=init.parent/'added_later.py';probe.write_text('VALUE = 31\n')
                init.write_text(init.read_text()+'\nEDITED_EXISTING = 23\n')
                run([python,'-c','import trace_probe; print(trace_probe.__file__); print(trace_probe.EDITED_EXISTING); import trace_probe.added_later; print(trace_probe.added_later.VALUE)'],base,'existing source edit and new module visibility')
                for p in env.rglob('*'):
                    if p.is_file() and (p.name.endswith('.pth') or ('editable' in p.name and p.suffix=='.py')):
                        result['artifacts'].append({'kind':'installed editable mechanism','filename':str(p.relative_to(env)),'files':[{'path':str(p.relative_to(env)),'size':p.stat().st_size,'text':p.read_text(errors='replace'),'binary':False}]})
                result['auxiliary_tree']=[str(p.relative_to(project)) for p in (project/'build').rglob('*')] if (project/'build').exists() else []
        else:
            isolation=[] if case in ('requirement-impossible','backend-missing','backend-path','build-hook-transcript','dynamic-build-dependency') else ['--no-build-isolation']
            verbosity=['--verbose'] if case in ('readme-missing','native-extension') else []
            built=run([python,'-m','pip','wheel','--no-deps',*verbosity,*isolation,project,'--wheel-dir',output],base,'build wheel')
            for p in output.glob('*.whl'):
                result['artifacts'].append({'kind':'wheel','filename':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'files':entries(p)})
                if retain_artifacts:
                    saved=ROOT/'artifacts/workbench'/case/p.name;saved.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,saved)
                    result['artifacts'][-1]['retained_path']=str(saved.relative_to(ROOT))
            if built.returncode==0:
                wheels=list(output.glob('*.whl'))
                if wheels:
                    install_arg=('.' if case in ('local-install','local-dev-install') else str(wheels[0]))+('[dev]' if case in ('dev-extra','local-dev-install') else '')
                    install_options=['--no-build-isolation'] if case in ('local-install','local-dev-install') else []
                    installed=run([python,'-m','pip','install','--no-index','--find-links',ROOT/'artifacts',*install_options,install_arg],project if case in ('local-install','local-dev-install') else base,'install local project' if case in ('local-install','local-dev-install') else 'install regular wheel')
                    if installed.returncode==0:
                        distribution_name=tomllib.loads(result['configuration'])['project']['name']
                        installed_info=run([python,'-c','import json,sys,importlib.metadata as m; d=m.distribution(sys.argv[1]); print(json.dumps({n:d.read_text(n) for n in ["METADATA","WHEEL","RECORD","entry_points.txt","INSTALLER","direct_url.json","REQUESTED"]}))',distribution_name],base,'installed metadata and ownership records')
                        if installed_info.returncode==0:result['installed_metadata']=json.loads(installed_info.stdout)
                        wrapper=env/'bin/trace-probe'
                        if wrapper.exists():result['generated_wrapper']={'path':str(wrapper),'text':wrapper.read_text(errors='replace')}
                        probe='import sys,trace_probe,importlib.metadata as m; print(trace_probe.__file__); print(m.version(sys.argv[1])); print(trace_probe.message())'
                        if case=='native-extension':probe+='; from trace_probe import _native; print(_native.__file__); print(_native.add_one(41));\ntry:\n _native.add_one("text")\nexcept TypeError as e: print(type(e).__name__,str(e))'
                        if case=='namespace-package':probe+='; import acme.metrics.counter as c; print(c.VALUE); print(__import__("acme").__spec__)'
                        if case=='include-exclude':probe+='; import trace_probe.kept; import trace_probe.hidden'
                        if case in ('dev-extra','local-dev-install'):probe+='; import lab_dev_sentinel; print(lab_dev_sentinel.__version__)'
                        if case=='entry-points':probe+='; eps=m.entry_points(group="lab.inspectors"); print([(e.name,e.value) for e in eps]); print(next(e for e in eps if e.name=="sample").load()())'
                        if case=='dynamic-build-dependency':probe+='; import importlib.util as u; print("runtime sentinel spec:",u.find_spec("lab_dev_sentinel"))'
                        run([python,'-c',probe,distribution_name],base,'import/application probe')
                        if 'trace-probe' in tomllib.loads(result['configuration'])['project'].get('scripts',{}):
                            run([env/'bin/trace-probe','3.12','>=3.10,<4'],base,'generated console wrapper')
                        else:
                            result['observations'].append({'console_wrapper_declared':False,'console_wrapper_exists':wrapper.exists()})
                        if case=='native-extension':
                            wrong_name='import importlib.util,trace_probe._native as n; s=importlib.util.spec_from_file_location("trace_probe._wrong_name",n.__file__); importlib.util.module_from_spec(s)'
                            p=run([python,'-c',wrong_name],base,'native wrong initialization symbol (expected failure)')
                            result['observations'].append({'changed_variable':'ModuleSpec.name only; same installed native file',
                                                           'expected_exit':1,'actual_exit':p.returncode,
                                                           'missing_symbol_reported':'PyInit__wrong_name' in p.stderr})
                        if case=='uninstall':
                            site=next((env/'lib').glob('python*/site-packages'));retained=site/'trace_probe/user-created.txt';retained.write_text('not an installer-owned file\n')
                            run([python,'-m','pip','uninstall','--yes','trace-probe-lab'],base,'uninstall using records')
                            result['observations'].append({'untracked_file_retained':retained.exists(),'package_directory_remains':retained.parent.exists()})
                            run([python,'-c','import importlib.metadata as m; print(m.version("trace-probe-lab"))'],base,'metadata lookup after uninstall')
                            run([python,'-c','import trace_probe; print(trace_probe.__spec__); print(getattr(trace_probe,"__file__",None)); print(list(trace_probe.__path__))'],base,'remaining directory and implicit namespace after uninstall')
        if case=='build-hook-transcript' and built.returncode==0:
            extra_output=base/'extra-hooks';extra_output.mkdir()
            run([python,'-c',f'import sys;sys.path.insert(0,"_backend");import lab_backend as b;print(b.get_requires_for_build_editable());print(b.build_editable({str(extra_output)!r}));print(b.build_sdist({str(extra_output)!r}))'],project,'direct editable/sdist hooks')
            for p in extra_output.glob('*.whl'):result['artifacts'].append({'kind':'editable wheel','filename':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'files':entries(p)})
        hooks=project/'.lab-hooks.jsonl'
        if hooks.exists():result['hooks']=[json.loads(x) for x in hooks.read_text().splitlines()]
        after={str(p.relative_to(env)) for p in env.rglob('*') if p.is_file()}
        result['filesystem']={'added':sorted(after-before),'removed':sorted(before-after),'limitation':'Relative paths from one disposable target; target removed after evidence capture.'}
        result['status']='captured';result['phase_exit_codes']={x['phase']:x['exit_code'] for x in logs}
        result['interpretation']='Read the actual phase exits and output. Deliberate failures are evidence, not automatically defects in this experiment.'
    return result

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('case',choices=CASES);args=parser.parse_args()
    result=build_case(args.case,retain_artifacts=True);target=ROOT/'evidence/workbench'/f'{args.case}.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(result,indent=2));print(json.dumps({'id':args.case,'status':result['status'],'phase_exit_codes':result.get('phase_exit_codes'),'path':str(target)},indent=2))
