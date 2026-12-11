"""Loopback-only educational inspector. Never executes editor-provided code/backends."""
from __future__ import annotations
import argparse
import ast
import dis
import importlib.metadata as metadata
import importlib.util
import io
import json
import platform
import sys
import sysconfig
import tempfile
import tomllib
import threading
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time
from functools import lru_cache
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,unquote

ROOT = Path(__file__).resolve().parent
MAX_BODY = 65536
JOBS={}
JOB_LOCK=threading.Lock()
EXPERIMENT_POOL=ThreadPoolExecutor(max_workers=1,thread_name_prefix='fixed-lab')

def slugify(value):
    return re.sub('[^a-z0-9]+','-',value.replace('`','').lower()).strip('-')

def depth_documents():
    names=[('execution','deep_execution.md','Native execution and CPython','A'),('imports','deep_imports_env.md','Imports and virtual environments','B · C'),('packaging','deep_packaging.md','Packaging, configuration and installation','D · E · F'),('dependencies','deep_dependencies.md','Dependencies and reproducibility','G'),('integration','deep_integration.md','One package across every boundary','H')]
    result=[]
    for ident,filename,title,parts in names:
        path=ROOT/'content'/filename
        if not path.exists():continue
        lines=path.read_text().splitlines();fenced=False;levels=[]
        for line in lines:
            if line.startswith('```'):fenced=not fenced
            elif not fenced and (match:=re.match(r'^(#{2,3}) ',line)):levels.append(len(match[1]))
        level=min(levels,default=2);fenced=False;sections=[];intro=[];used=set()
        for line in lines:
            if line.startswith('```'):fenced=not fenced
            match=None if fenced else re.match(r'^#{'+str(level)+r'} (.+)$',line)
            if match:
                heading=match.group(1);slug=slugify(heading);base=slug;n=1
                while slug in used:n+=1;slug=base+'-'+str(n)
                used.add(slug);sections.append({'id':slug,'title':heading,'body':''})
            elif sections:sections[-1]['body']+=line+'\n'
            elif not line.startswith('# '):intro.append(line)
        result.append({'id':ident,'title':title,'parts':parts,'source':str(path.relative_to(ROOT)),'intro':'\n'.join(intro),'sections':sections})
    return result

EXPERIMENT_FILES=[('execution','Exact CPython execution and memory','evidence/execution-deep.json'),('imports','Import machinery and venv probes','evidence/imports-deep.json'),('dependencies','Actual pip and uv resolution','evidence/dependencies-deep.json'),('data-tools','Package-data matrix and configuration consumers','evidence/packaging-matrix.json'),('index-cache','Actual Simple index requests and cache state','evidence/index-cache.json'),('native-tags','Actual native wheel target rejection','evidence/native-tags.json'),('specimen-types','Strict type-check of the original specimen','evidence/specimen-types.json'),('cpython-build','Exact CPython build provenance','evidence/cpython-build.json'),('workbench-verification','Packaging case acceptance checks','evidence/workbench/verification.json'),('lifecycle','Original build/install lifecycle','evidence/lifecycle.json'),('build-frontend','Actual PyPA build frontend','evidence/build-frontend.json'),('native','C native compile and disassembly','evidence/native.json'),('native-trace','Release/debug CPython 3.12.3: strace, GDB, allocator and GIL','evidence/native-trace.json'),('native-trials','Repeated native trials and GIL futex attribution','evidence/native-trials.json'),('ubuntu-env','Ubuntu python3.12: PEP 668, ensurepip, dist-packages, activate quoting','evidence/ubuntu-env.json'),('import-machinery','Ubuntu python3.12 import state: meta_path, finder cache, startup modules, .pth rules','evidence/import-machinery.json'),('backend-internals','setuptools 84.2.1 hooks: egg-info to dist-info and editable strategy selection','evidence/backend-internals.json'),('lifecycle-python312','Ubuntu python3.12 + pip 24.0: build, isolated pip wheel, venv install, editable install','evidence/lifecycle-python312/lifecycle.json'),('wheel-provenance','Lab wheels compared byte for byte with PyPI','evidence/wheel-provenance.json'),('hook-exchange','pip 24.0 and 26.2.2: build environment, hook subprocess, input.json and output.json','evidence/hook-exchange.json'),('resolver-trace','pip 24.0 and 26.2.2 resolver: rounds, preferences, conflicts and backjumps','evidence/resolver-trace.json'),('wheel-reproducibility','Repeated wheel builds: what changes the SHA-256 and what SOURCE_DATE_EPOCH fixes','evidence/wheel-reproducibility.json'),('gap-probes','Probes for import paths, shell exec, memory maps, sdist fallback, pip config, lock files and venv limits','evidence/gap-probes.json'),('field-owners','Which schema setuptools 84.2.1 checks each pyproject.toml field against','evidence/field-owners.json')]

EXPERIMENT_FILES.append(('remediation', 'Independent-review regressions: containment, edited metadata, native loader and imports', 'evidence/remediation/experiments.json'))

def resolve_observation(spec):
    """Read one value from a recorded evidence file; the walk stores only a pointer, never a copy."""
    loaded=json.loads((ROOT/spec['file']).read_text());records=loaded['records'] if isinstance(loaded,dict) else loaded
    record=records[spec['record']] if isinstance(spec['record'],int) else next(r for r in records if r['id']==spec['record'])
    value=record
    for key in spec['pointer']:
        if isinstance(key,dict):value=next(item for item in value if all(item.get(k)==v for k,v in key.items()))
        else:value=value[key]
    provenance='Measured execution, ASSISTANT_RUN' if spec['file'] in ASSISTANT_RUN_FILES else 'Captured historical evidence'
    experiment=next((ident for ident,_,relative in EXPERIMENT_FILES if relative==spec['file']),None)
    return {**spec,'value':value,'exit_code':record.get('exit_code'),'experiment':experiment,'provenance':provenance+' ('+spec['file']+')'}

def execution_traces():
    """Schematic operation traces; steps that name recorded evidence get the recorded values attached."""
    traces=json.loads((ROOT/'content/traces.json').read_text())
    return {name:[{**step,'observed':[resolve_observation(o) for o in step['observed']]} if step.get('observed') else step for step in steps] for name,steps in traces.items()}

def source_walks():
    result=[]
    for module,filename in [('execution','execution_walks.json'),('imports','import_walks.json'),('packaging','packaging_walks.json')]:
        path=ROOT/'content'/filename
        if not path.exists():continue
        records=json.loads(path.read_text());records=records if isinstance(records,list) else records.get('walks',[])
        for record in records:
            steps=[]
            for step in record['steps']:
                normalized={**step}
                if 'outputs_or_state' in step:normalized.setdefault('outputs',step['outputs_or_state'])
                if 'failure_boundary' in step:normalized.setdefault('state',{'failure_boundary':step['failure_boundary']})
                if 'observed' in step:normalized['observed']=[resolve_observation(o) for o in step['observed']]
                steps.append(normalized)
            result.append({**record,'steps':steps,'module':module})
    dependency_path=ROOT/'content/dependency_examples.json'
    if dependency_path.exists():
        dependency=json.loads(dependency_path.read_text())
        for index,walk in enumerate(dependency.get('source_walkthroughs',[])):
            # Locate actual step substrings in the retained installed source, not invented line numbers.
            location=next((s for s in dependency.get('source_locations',[]) if s.get('path')==walk.get('path')),None)
            if not location:continue
            source=ROOT/location.get('snapshot',location.get('local_file',location.get('local_path','')))
            if not source.is_file():
                matches=list((ROOT/'artifacts/dependency-lab/source').rglob(Path(walk['path']).name))
                source=matches[0] if matches else source
            if not source.is_file():continue
            lines=source.read_text().splitlines();steps=[]
            for step in walk['steps']:
                start=max(0,location.get('start',1)-1)
                found=next((n for n in range(start,len(lines)) if step['symbol'] in lines[n]),None)
                if found is None:continue
                steps.append({**step,'line':found+1,'path':walk['path'],'excerpt':'\n'.join(lines[max(0,found-2):found+23])})
            result.append({**walk,'id':'dependencies-source-'+str(index+1),'module':'dependencies','source_file':str(source.relative_to(ROOT)),'steps':steps,'evidence':'Installed-source inspection; explanatory call flow, not a fabricated execution trace'})
    return result

def experiment_index():
    paths=EXPERIMENT_FILES
    result=[]
    for ident,title,relative in paths:
        path=ROOT/relative
        if path.exists():result.append({'id':ident,'title':title,'path':relative,'data':json.loads(path.read_text())})
    return result

def start_experiment(case,text=None):
    from workbench.runner import build_case,CASES,validate_override
    if case not in CASES:raise ValueError('Unknown fixed experiment')
    if text is not None:
        if case!='metadata-static':raise ValueError('Edited configuration is supported in metadata-static only')
        validate_override(text)
    with JOB_LOCK:
        if any(v['status'] in ('queued','running') for v in JOBS.values()):raise ValueError('An experiment is already running; inspect it before starting another')
        if len(JOBS)>=25:
            oldest=next(iter(JOBS));del JOBS[oldest]
        ident=uuid.uuid4().hex;JOBS[ident]={'id':ident,'case':case,'status':'queued'}
    def execute():
        with JOB_LOCK:JOBS[ident]['status']='running'
        try:
            result=build_case(case,text)
            with JOB_LOCK:JOBS[ident].update(status='finished',result=result)
        except Exception as error:
            with JOB_LOCK:JOBS[ident].update(status='failed',error=type(error).__name__+': '+str(error))
    EXPERIMENT_POOL.submit(execute)
    return {'id':ident,'case':case,'status':'queued'}

def json_default(value):
    if isinstance(value, (date, datetime, time)): return value.isoformat()
    raise TypeError(type(value).__name__)

def chapters():
    groups=[]
    fenced=False
    for line in (ROOT/'content/chapters.md').read_text().splitlines():
        if line.startswith('```'):
            fenced=not fenced
            if groups and groups[-1]['articles']:groups[-1]['articles'][-1]['body']+=line+'\n'
        elif not fenced and line.startswith('# '):
            key, slug, title=line[2:].split(' | ', 2)
            groups.append(dict(id=slug, letter=key, title=title, articles=[]))
        elif not fenced and line.startswith('## '):
            slug,title=line[3:].split(' | ',1)
            groups[-1]['articles'].append(dict(id=slug,title=title,body=''))
        elif groups and groups[-1]['articles']:
            groups[-1]['articles'][-1]['body']+=line+'\n'
    return groups

def inspect_runtime():
    # Fixed code is compiled; no user text is executed.
    code='def increment(x):\n    return x + 1\n'
    compiled=compile(code,'<fixed-lab-specimen>','exec')
    function_code=next(c for c in compiled.co_consts if isinstance(c,type(compiled)))
    output=io.StringIO();dis.dis(function_code,file=output,show_caches=True)
    versions={}
    for package in ('pip','setuptools','wheel','packaging','build'):
        try:versions[package]=metadata.version(package)
        except metadata.PackageNotFoundError:versions[package]='not installed'
    maps=Path('/proc/self/maps')
    return dict(evidence='Measured execution', python=sys.version,implementation=platform.python_implementation(),
                platform=platform.platform(),executable=sys.executable,prefix=sys.prefix,base_prefix=sys.base_prefix,
                paths=sys.path,scheme=sysconfig.get_paths(),versions=versions,source=code,
                ast=ast.dump(ast.parse(code),indent=2),bytecode=output.getvalue(),
                maps=maps.read_text() if maps.exists() else 'Unavailable on this OS',
                limitation='This is the app server process, not your course venv. CPython source baseline: 3.12.3.')

def analyze_toml(text,tree='src-layout',build_wheel=False):
    if not isinstance(text,str):raise ValueError('text must be a TOML string')
    if not isinstance(build_wheel,bool):raise ValueError('build must be true or false')
    try:data=tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        return dict(ok=False,parse_error=str(e),stages={'parse':'failed','checks':'not-run','discovery':'not-run','build':'not-run'},evidence='Measured execution: Python tomllib')
    warnings=[];errors=[]
    build=data.get('build-system');project=data.get('project',{})
    if not isinstance(project,dict):raise ValueError('project must be a table')
    if build is None:warnings.append('No build-system: tool-only files are valid. pip would fall back to setuptools.build_meta:__legacy__; this inspector does not simulate that fallback, so setuptools discovery is skipped.')
    elif not isinstance(build,dict):errors.append('build-system must be a table')
    else:
        req=build.get('requires')
        if not isinstance(req,list) or not all(isinstance(s,str) for s in req):errors.append('build-system.requires must be an array of requirement strings')
        if 'build-backend' in build and not isinstance(build['build-backend'],str):errors.append('build-backend must be a string')
        if build.get('build-backend')!='setuptools.build_meta':warnings.append('Backend is not the specimen backend; no backend is loaded and setuptools discovery is skipped.')
        paths=build.get('backend-path',[])
        if not isinstance(paths,list) or not all(isinstance(p,str) for p in paths):errors.append('backend-path must be a list of paths')
        elif any(Path(p).is_absolute() or '..' in Path(p).parts for p in paths):errors.append('backend-path must stay within the source tree')
    for field in ('dependencies','dynamic'):
        if field in project and (not isinstance(project[field],list) or not all(isinstance(x,str) for x in project[field])):errors.append(field+' must be an array of strings')
    dynamic=project.get('dynamic',[])
    if isinstance(dynamic,list):
        for field in dynamic:
            if isinstance(field,str) and field in project:errors.append(field+' is both static and dynamic')
    for field in ('name','version','description','requires-python'):
        if field in project and not isinstance(project[field],str):errors.append(field+' must be a string')
    extras=project.get('optional-dependencies',{})
    if not isinstance(extras,dict) or not all(isinstance(v,list) and all(isinstance(s,str) for s in v) for v in extras.values()):errors.append('optional-dependencies must map extras to requirement arrays')
    readme=project.get('readme')
    if isinstance(readme,str) and readme!='README.md':warnings.append('The fixed specimen has README.md; this readme path is not checked or opened.')
    # Validate standard requirement grammar when packaging is available, without resolution.
    try:
        from packaging.requirements import Requirement
        from packaging.specifiers import SpecifierSet
        for req in (project.get('dependencies',[]) if isinstance(project.get('dependencies',[]),list) else []):
            if isinstance(req,str):
                try:Requirement(req)
                except Exception as e:errors.append('Invalid requirement: '+str(e))
        if isinstance(project.get('requires-python'),str):
            try:
                spec=SpecifierSet(project['requires-python'])
                if not spec.contains(platform.python_version()):warnings.append('requires-python excludes the app server interpreter.')
            except Exception as e:errors.append('Invalid requires-python: '+str(e))
    except ImportError:warnings.append('packaging not installed; requirement grammar not validated.')
    checks_failed=bool(errors)
    found=[];discovery='not run';setuptools_result=None
    if isinstance(build,dict) and build.get('build-backend')=='setuptools.build_meta':
        tool=data.get('tool',{})
        if not isinstance(tool,dict):raise ValueError('tool must be a table')
        settings=tool.get('setuptools',{})
        if not isinstance(settings,dict):raise ValueError('tool.setuptools must be a table')
        packages=settings.get('packages')
        if isinstance(packages,dict):
            finder=packages.get('find',{})
            if not isinstance(finder,dict):raise ValueError('packages.find must be a table')
            for key in ('where','include','exclude'):
                value=finder.get(key,[])
                if not isinstance(value,list) or not all(isinstance(x,str) for x in value):raise ValueError(key+' must be an array of strings')
            if any(p not in ('src','.','lib') for p in finder.get('where',['.'])):raise ValueError('Preview roots are restricted to src, . and lib in the fixed specimen')
            if 'namespaces' in finder and not isinstance(finder['namespaces'],bool):raise ValueError('namespaces must be a boolean')
        elif packages is None and 'py-modules' not in settings:
            warnings.append('No [tool.setuptools.packages] and no py-modules: setuptools runs automatic discovery (src-layout or flat-layout rules), not find_namespace_packages on the project root.')
        from workbench import discovery as real_discovery
        setuptools_result=real_discovery.run(data,tree,build=build_wheel)
        warnings.extend(setuptools_result.get('notes',[]))
        if setuptools_result.get('discovery'):
            found=setuptools_result['discovery']['packages'];discovery=setuptools_result['evidence']
            if not found and not setuptools_result['discovery']['py_modules']:
                if setuptools_result.get('wheel'):warnings.append('The built wheel contains no discovered packages or modules; inspect its actual entries.')
                else:warnings.append('Discovery found no packages or modules. This alone does not establish whether a wheel can be built.')
        elif setuptools_result.get('discovery_error'):
            e=setuptools_result['discovery_error'];errors.append('setuptools '+e['type']+': '+e['message'].split('\n')[0]);discovery=setuptools_result.get('evidence',discovery)
        else:discovery='Unavailable: '+str(setuptools_result.get('reason') or setuptools_result.get('child_error','setuptools did not report'))
        if setuptools_result.get('build_error'):
            e=setuptools_result['build_error'];errors.append('Wheel build '+e['type']+': '+e['message'])
    stages={'parse':'passed','checks':'failed' if checks_failed else 'passed',
            'discovery':('failed' if setuptools_result.get('discovery_error') else 'passed' if setuptools_result.get('discovery') else 'unavailable') if setuptools_result else 'not-run',
            'build':('failed' if setuptools_result.get('build_error') else 'passed' if setuptools_result.get('wheel') else 'unavailable') if build_wheel and setuptools_result else 'not-run'}
    return dict(ok=not errors,parsed=data,errors=errors,warnings=warnings,packages=sorted(set(found)),discovery=discovery,setuptools=setuptools_result,
                stages=stages,
                metadata_preview={k:project.get(k) for k in ['name','version','requires-python','dependencies','optional-dependencies','scripts']},
                evidence='Measured TOML parsing; bounded schema checks; metadata is an illustrative mapping, not generated METADATA',
                limitation='Discovery and the optional wheel build run real setuptools 84.2.1 on a fixed tree in a temporary directory; configuration that would import project code (tool.setuptools.dynamic, cmdclass) is not passed on. No installation, dependency resolution or network access. Not a complete pyproject schema validator.')


ASSISTANT_RUN_FILES={'evidence/ubuntu-env.json','evidence/import-machinery.json','evidence/backend-internals.json','evidence/lifecycle-python312/lifecycle.json','evidence/wheel-provenance.json','evidence/hook-exchange.json','evidence/resolver-trace.json','evidence/wheel-reproducibility.json','evidence/gap-probes.json','evidence/field-owners.json'}
def _tail(text,width=240):
    """First 3 and last 6 lines: the error header and the final message both stay visible."""
    rows=[l[:width] for l in (text or '').rstrip().splitlines()]
    if len(rows)>10:rows=rows[:3]+[f'… {len(rows)-9} lines omitted …']+rows[-6:]
    return '\n'.join(rows)
def measured_runs(links):
    """Resolve `measured` links ({file, record}) to the recorded command, exit status, output tail and provenance."""
    runs=[]
    for link in links:
        path=ROOT/link['file']
        try:d=json.loads(path.read_text())
        except (OSError,ValueError):runs.append({'file':link['file'],'error':'evidence file missing'});continue
        if link['file'].startswith('evidence/workbench/'):
            cmds=d.get('commands',[]);rec=next((c for c in cmds if c.get('phase')==link['record']),None) if link.get('record') else (cmds[-1] if cmds else None)
            versions=d.get('versions') or {}
            provenance=f"Captured historical evidence, inherited (Python {str(versions.get('python','?')).split()[0]}, pip {versions.get('pip','?')}, setuptools {versions.get('setuptools','?')})"
        else:
            rec=next((r for r in d.get('records',[]) if r.get('id')==link['record']),None)
            provenance=(f"Measured execution, ASSISTANT_RUN on Ubuntu python3.12 ({d.get('captured_utc','?')})" if link['file'] in ASSISTANT_RUN_FILES
                        else f"Captured historical evidence, inherited (interpreter {d.get('interpreter') or 'recorded in the file'})")
        if rec is None:runs.append({'file':link['file'],'record':link.get('record'),'error':'record not found'});continue
        cmd=rec.get('command');cmd=' '.join(map(str,cmd)) if isinstance(cmd,list) else str(cmd)
        runs.append({'file':link['file'],'record':link.get('record') or rec.get('phase'),'command':cmd[:400],'exit_code':rec.get('exit_code'),
                     'stdout_tail':_tail(rec.get('stdout') or rec.get('stdout_tail')),'stderr_tail':_tail(rec.get('stderr') or rec.get('stderr_tail')),'provenance':provenance})
    return runs
def failures_with_evidence():
    """Attach the measured command, exit status and output tail named by each failure's `measured` links."""
    failures=json.loads((ROOT/'content/failures.json').read_text())
    for f in failures:
        runs=measured_runs(f.get('measured',[]))
        if runs:f['measured_runs']=runs
    return failures
def field_labs_with_evidence():
    """Field investigations with any `measured` links resolved, as for failures."""
    labs=json.loads((ROOT/'content/field_labs.json').read_text())
    for lab in labs:
        runs=measured_runs(lab.get('measured',[]))
        if runs:lab['measured_runs']=runs
    return labs


def current_evidence_summary():
    """Inventory is computed now; execution results always retain their own provenance."""
    docs, walks = depth_documents(), source_walks()
    verification = ROOT / 'evidence/review-followup/verification.json'
    if not verification.exists():
        verification = ROOT / 'evidence/remediation/verification.json'
    return {
        'meaning': 'Current file inventory, not a fresh experiment or test run',
        'deep_material': {'modules': len(docs), 'sections': sum(len(d['sections']) for d in docs),
                          'walks': len(walks), 'walk_steps': sum(len(w['steps']) for w in walks),
                          'source_locations': len(json.loads((ROOT / 'content/sources.json').read_text()))},
        'native_evidence': {'trace': 'evidence/native-trace.json', 'trials': 'evidence/native-trials.json',
                            'scope': 'Recorded release/debug measurements exist; current tool availability is not inferred.'},
        'recorded_verification': json.loads(verification.read_text()) if verification.exists() else None,
    }


def evidence_summary():
    return {'current': current_evidence_summary(),
            'historical': {'file': 'evidence/summary.json', 'baseline_commit': 'd14e9b4',
                           'meaning': 'Preserved import snapshot. Its counts and environment limits are historical.',
                           'data': json.loads((ROOT / 'evidence/summary.json').read_text())}}

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT/'web'),**kwargs)
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'")
        super().end_headers()
    def respond(self,value,status=200):
        body=json.dumps(value,default=json_default).encode();self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/api/depth':return self.respond(depth_documents())
        if path=='/api/field-labs':return self.respond(field_labs_with_evidence())
        if path=='/api/walks':return self.respond(source_walks())
        if path=='/api/experiments':return self.respond(experiment_index())
        if path=='/api/dependency-examples':return self.respond(json.loads((ROOT/'content/dependency_examples.json').read_text()))
        if path=='/api/wheels':
            records=json.loads((ROOT/'evidence/wheels.json').read_text())
            native=ROOT/'evidence/workbench/native-extension.json'
            if native.exists():
                for artifact in json.loads(native.read_text()).get('artifacts',[]):
                    if artifact.get('kind')=='wheel':records.append({**artifact,'kind':'native','evidence':'Measured actual native-extension wheel; binary entries identified by hash'})
            return self.respond(records)
        if path=='/api/workbench':
            from workbench.runner import CASES
            cases=[]
            for key,value in CASES.items():
                recorded=ROOT/'evidence/workbench'/f'{key}.json'
                cases.append({**value,'recorded':json.loads(recorded.read_text()) if recorded.exists() else None})
            return self.respond(cases)
        if path.startswith('/api/jobs/'):
            with JOB_LOCK:
                job=JOBS.get(path.rsplit('/',1)[-1]);job=dict(job) if job else None
            return self.respond(job if job else {'error':'Unknown experiment run'},200 if job else 404)
        if path.startswith('/files/'):
            relative=unquote(path[len('/files/'):]).split('#',1)[0]
            allowed=('content/','sources/','evidence/','experiments/','workbench/','research/')
            target=(ROOT/relative).resolve()
            if not target.is_relative_to(ROOT):return self.respond({'error':'Unknown retained file'},404)
            relative=target.relative_to(ROOT).as_posix()
            if not target.is_file() or not (relative.startswith((*allowed,'artifacts/dependency-lab/source/')) or relative in ('README.md','COVERAGE.md','LIMITATIONS.md','DEPTH_PLAN.md')):return self.respond({'error':'Unknown retained file'},404)
            body=target.read_bytes();self.send_response(200);self.send_header('Content-Type','text/plain; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
        if path=='/api/chapters':return self.respond(chapters())
        if path=='/api/traces':return self.respond(execution_traces())
        if path=='/api/failures':return self.respond(failures_with_evidence())
        if path=='/api/runtime':return self.respond(inspect_runtime())
        if path=='/api/evidence':return self.respond(evidence_summary())
        if path=='/api/specimen':
            from workbench.discovery import TREES
            return self.respond({'toml':(ROOT/'specimen/pyproject.toml').read_text(),'trees':{k:{'title':v['title'],'files':sorted(v['files']),'question':v['question']} for k,v in TREES.items()}})
        files={'/api/sources':'content/sources.json','/api/fields':'content/fields.json','/api/failures':'content/failures.json','/api/references':'content/references.json','/api/wheels':'evidence/wheels.json','/api/evidence':'evidence/summary.json'}
        if path in files:
            p=ROOT/files[path]
            if not p.exists():return self.respond({'error':'Evidence not generated. Run python experiments/lifecycle.py and python experiments/capture.py.'},503)
            return self.respond(json.loads(p.read_text()))
        return super().do_GET()
    def do_POST(self):
        # Bind to loopback; require same-origin JSON to limit drive-by requests.
        route=urlsplit(self.path).path
        if route not in ('/api/toml','/api/resolve','/api/requirement','/api/workbench'):return self.respond({'error':'Unknown endpoint'},404)
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.respond({'error':'application/json required'},415)
        origin=self.headers.get('Origin')
        if origin and urlsplit(origin).netloc!=self.headers.get('Host'):return self.respond({'error':'Cross-origin request rejected'},403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=MAX_BODY:raise ValueError('Body must be 1–65536 bytes')
            payload=json.loads(self.rfile.read(size))
            if not isinstance(payload,dict):raise ValueError('JSON request must be an object')
            if route=='/api/toml':result=analyze_toml(payload.get('text'),payload.get('tree','src-layout'),payload.get('build',False))
            elif route=='/api/resolve':
                from workbench.resolution import solve
                result=solve(payload)
            elif route=='/api/requirement':
                from workbench.resolution import inspect_requirement
                result=inspect_requirement(payload.get('text'),payload.get('environment'))
            else:result=start_experiment(payload.get('case'),payload.get('text'))
            return self.respond(result,202 if route=='/api/workbench' else 200)
        except ImportError as e:return self.respond({'error':'Optional inspection dependency unavailable: '+str(e)},503)
        except (ValueError,TypeError,AttributeError,KeyError) as e:return self.respond({'error':str(e)},400)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--host',choices=['127.0.0.1','localhost'],default='127.0.0.1')
    parser.add_argument('--strictPort',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    print(f'Python Engineering Lab: http://127.0.0.1:{args.port}',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
