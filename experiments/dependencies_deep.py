"""Offline real pip/uv investigations with original synthetic distribution wheels.

No fixture is downloaded from an index. No global package installation occurs.
This is an experiment driver, not an implementation of pip's resolver.
"""
from __future__ import annotations
import argparse
import base64
import csv
import hashlib
import importlib.metadata as md
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import venv
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / 'artifacts/dependency-lab'
EVIDENCE = ROOT / 'evidence/dependencies-deep.json'
CATALOG = [
 {'name':'fde-app','version':'3.0.0','requires_python':'>=99','requires_dist':['fde-codec>=4']},
 {'name':'fde-app','version':'2.0.0','requires_python':'>=3.10','requires_dist':['fde-codec>=3,<4']},
 {'name':'fde-app','version':'1.5.0','requires_python':'>=3.10','requires_dist':['fde-codec>=2,<3']},
 {'name':'fde-db','version':'2.0.0','requires_python':'>=3.10','requires_dist':['fde-codec>=2,<3']},
 {'name':'fde-db','version':'1.0.0','requires_python':'>=3.10','requires_dist':['fde-codec>=1,<4']},
 *[{'name':'fde-codec','version':v,'requires_python':'>=3.10','requires_dist':[]} for v in ['3.2.0','2.5.1','2.5.0','2.4.0rc1','2.3.0','1.9.0']],
 {'name':'fde-cycle-a','version':'1.0.0','requires_python':'>=3.10','requires_dist':['fde-cycle-b==1.0.0']},
 {'name':'fde-cycle-b','version':'1.0.0','requires_python':'>=3.10','requires_dist':['fde-cycle-a==1.0.0']},
 {'name':'fde-feature','version':'1.0.0','requires_python':'>=3.10','requires_dist':['fde-codec>=2,<3','fde-accelerator>=1; extra == "fast"'],'provides_extra':['fast']},
 {'name':'fde-accelerator','version':'1.0.0','requires_python':'>=3.10','requires_dist':[]},
 {'name':'fde-target','version':'1.0.0','requires_python':'>=3.10','requires_dist':['fde-linux-helper==1.0.0; sys_platform == "linux"','fde-win-helper==1.0.0; sys_platform == "win32"','fde-codec<3; python_version < "3.13"','fde-codec>=3; python_version >= "3.13"']},
 {'name':'fde-linux-helper','version':'1.0.0','requires_python':'>=3.10','requires_dist':[]},
 {'name':'fde-win-helper','version':'1.0.0','requires_python':'>=3.10','requires_dist':[]},
 {'name':'fde-impossible-python','version':'1.0.0','requires_python':'>=99','requires_dist':[]},
]

def make_wheel(candidate: dict, destination: Path) -> dict:
    """Write a real minimal pure-Python wheel with a correct RECORD manifest."""
    normalized=candidate['name'].replace('-','_');version=candidate['version']
    info=f'{normalized}-{version}.dist-info'
    metadata=['Metadata-Version: 2.3',f'Name: {candidate["name"]}',f'Version: {version}','Summary: Original synthetic fixture for dependency investigation',f'Requires-Python: {candidate["requires_python"]}']
    metadata += [f'Provides-Extra: {x}' for x in candidate.get('provides_extra',[])]
    metadata += [f'Requires-Dist: {x}' for x in candidate.get('requires_dist',[])]
    content={f'{normalized}/__init__.py':f'"""Original synthetic fixture; no external package code."""\n__version__ = {version!r}\n'.encode(),
             f'{info}/METADATA':('\n'.join(metadata)+'\n\nOriginal generated teaching fixture.\n').encode(),
             f'{info}/WHEEL':b'Wheel-Version: 1.0\nGenerator: fde-original-fixture-1\nRoot-Is-Purelib: true\nTag: py3-none-any\n'}
    record=io.StringIO();writer=csv.writer(record,lineterminator='\n')
    for name,body in content.items():
        digest=base64.urlsafe_b64encode(hashlib.sha256(body).digest()).rstrip(b'=').decode()
        writer.writerow([name,'sha256='+digest,len(body)])
    writer.writerow([f'{info}/RECORD','','']);content[f'{info}/RECORD']=record.getvalue().encode()
    path=destination/f'{normalized}-{version}-py3-none-any.whl'
    # Fixed timestamps make the teaching fixture deterministic across invocations.
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name,body in content.items():
            item=zipfile.ZipInfo(name,(2026,1,1,0,0,0));item.compress_type=zipfile.ZIP_DEFLATED;z.writestr(item,body)
    return {**candidate,'filename':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'wheel_tags':['py3-none-any'],'kind':'Original synthetic teaching fixture'}

def collect_source_records():
    """Retain exact inspected implementation files and short function excerpts."""
    specs=[
      ('pip','_internal/resolution/resolvelib/resolver.py','def resolve('),
      ('pip','_internal/resolution/resolvelib/provider.py','def get_preference('),
      ('pip','_internal/resolution/resolvelib/provider.py','def find_matches('),
      ('pip','_internal/resolution/resolvelib/candidates.py','class ExtrasCandidate'),
      ('pip','_internal/index/package_finder.py','def _sort_key('),
      ('packaging','version.py','class Version'),
      ('packaging','specifiers.py','def contains('),
      ('packaging','markers.py','def evaluate('),
      ('packaging','requirements.py','class Requirement'),
    ]
    records=[]
    for package,relative,symbol in specs:
        version=md.version(package)
        source=Path(importlib.util.find_spec(package).origin).parent/relative
        body=source.read_bytes();lines=body.decode().splitlines()
        start=next(i for i,line in enumerate(lines) if symbol in line)
        snapshot=ARTIFACTS/'source'/f'{package}-{version}'/package/relative
        snapshot.parent.mkdir(parents=True,exist_ok=True);snapshot.write_bytes(body)
        records.append(dict(project=package,version=version,path=package+'/'+relative,symbol=symbol,start=start+1,excerpt='\n'.join(lines[max(0,start-3):start+37]),sha256=hashlib.sha256(body).hexdigest(),snapshot=str(snapshot.relative_to(ROOT)),evidence='Source-code inspection of installed distribution'))
    for package in ['pip','packaging']:
        dist=md.distribution(package)
        for f in dist.files or []:
            if '.dist-info/licenses/' in str(f) and Path(f).name.lower().startswith(('license','copying')):
                source=Path(dist.locate_file(f))
                if source.is_file():
                    dest=ARTIFACTS/'source'/f'{package}-{dist.version}'/'licenses'/str(f).split('.dist-info/licenses/',1)[1]
                    dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(source.read_bytes())
    return records

class Recorder:
    def __init__(self, python: str):
        self.python=python;self.records=[];self.observations=[];self.checks=[]
    def save(self):
        EVIDENCE.parent.mkdir(exist_ok=True)
        EVIDENCE.write_text(json.dumps({'schema':'fde-dependency-experiments-v2','evidence':'Measured execution','driver_python':sys.version,'target_python_command':self.python,'records':self.records,'observations':self.observations,'assertions':self.checks,'limitations':['Synthetic original pure-Python wheels, not PyPI package downloads.','Each target install uses a disposable venv; temporary file URLs in retained reports are historical.','uv resolution behavior is observed for the recorded version and fixture catalog, not benchmarked.','Platform-specific compile results are resolution-only; no foreign-platform binary is executed.']},indent=2))
    def run(self,label,args,cwd,expected=0,env=None):
        context={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME','VIRTUAL_ENV')}
        context.update(PIP_CONFIG_FILE=os.devnull,PIP_DISABLE_PIP_VERSION_CHECK='1',PIP_NO_INPUT='1',PIP_CACHE_DIR=str(Path(cwd)/'pip-cache'),UV_PYTHON_DOWNLOADS='never',UV_NO_PROGRESS='1',UV_CACHE_DIR=str(Path(cwd)/'uv-cache'))
        if env:context.update(env)
        started=time.monotonic()
        p=subprocess.run([str(a) for a in args],cwd=cwd,env=context,capture_output=True,text=True,timeout=120)
        self.records.append({'case':label,'argv':list(map(str,args)),'cwd':str(cwd),'stdout':p.stdout,'stderr':p.stderr,'exit_code':p.returncode,'expected':expected,'elapsed_seconds':round(time.monotonic()-started,6),'evidence':'Measured execution'})
        self.save()
        valid=(p.returncode==expected) if isinstance(expected,int) else (p.returncode!=0 if expected=='nonzero' else True)
        if not valid:raise RuntimeError(f'{label}: unexpected status {p.returncode}\n{p.stdout}\n{p.stderr}')
        return p
    def check(self,label,value,details=None):
        self.checks.append({'check':label,'passed':bool(value),'details':details});self.save()
        if not value:raise AssertionError(label)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--python',default=sys.executable,help='Target interpreter for clean environments');parser.add_argument('--frontend-python',default=sys.executable,help='Interpreter with pip available');args=parser.parse_args()
    ARTIFACTS.mkdir(parents=True,exist_ok=True)
    wheelhouse=ARTIFACTS/'wheelhouse';wheelhouse.mkdir(exist_ok=True)
    catalog=[make_wheel(c,wheelhouse) for c in CATALOG]
    (ARTIFACTS/'catalog.json').write_text(json.dumps(catalog,indent=2))
    examples={'schema':'fde-pep440-catalog-v1','label':'Original synthetic teaching fixture catalog','candidates':catalog,
      'examples':[
       {'id':'backtrack','title':'Newest app conflicts with required database','requirements':['fde-app>=1','fde-db>=2'],'constraints':[],'environment':{'python_version':'3.12','python_full_version':'3.12.3','sys_platform':'linux','implementation_name':'cpython'},'expected':{'fde-app':'1.5.0','fde-db':'2.0.0','fde-codec':'2.5.1'}},
       {'id':'conflict','title':'Explicit incompatible roots','requirements':['fde-app==2.0.0','fde-db>=2'],'constraints':[],'environment':{'python_version':'3.12','python_full_version':'3.12.3','sys_platform':'linux'},'expected':None},
       {'id':'cycle','title':'A consistent dependency cycle','requirements':['fde-cycle-a==1.0.0'],'constraints':[],'environment':{'python_version':'3.12','python_full_version':'3.12.3','sys_platform':'linux'},'expected':{'fde-cycle-a':'1.0.0','fde-cycle-b':'1.0.0'}},
       {'id':'extra','title':'The fast extra activates an edge','requirements':['fde-feature[fast]==1.0.0'],'constraints':[],'environment':{'python_version':'3.12','python_full_version':'3.12.3','sys_platform':'linux'},'expected':{'fde-feature':'1.0.0','fde-codec':'2.5.1','fde-accelerator':'1.0.0'}},
       {'id':'marker312','title':'Linux CPython 3.12 target','requirements':['fde-target==1.0.0'],'constraints':[],'environment':{'python_version':'3.12','python_full_version':'3.12.3','sys_platform':'linux'},'expected':{'fde-target':'1.0.0','fde-linux-helper':'1.0.0','fde-codec':'2.5.1'}},
       {'id':'marker313win','title':'Windows CPython 3.13 target','requirements':['fde-target==1.0.0'],'constraints':[],'environment':{'python_version':'3.13','python_full_version':'3.13.0','sys_platform':'win32'},'expected':{'fde-target':'1.0.0','fde-win-helper':'1.0.0','fde-codec':'3.2.0'}},
       {'id':'constraint','title':'A constraints file narrows an indirect dependency','requirements':['fde-app>=1','fde-db>=2'],'constraints':['fde-codec<2.5'],'environment':{'python_version':'3.12','python_full_version':'3.12.3','sys_platform':'linux'},'expected':{'fde-app':'1.5.0','fde-db':'2.0.0','fde-codec':'2.3.0'}}
      ],
      'source_locations':collect_source_records(),
      'source_walkthroughs':[
       {'title':'Pip root requirements become a resolver candidate mapping','project':'pip','version':md.version('pip'),'path':'pip/_internal/resolution/resolvelib/resolver.py','callable':'Resolver.resolve','steps':[
         {'symbol':'self.factory.collect_root_requirements','explanation':'Collect active user requirements, constraints and request order before creating the provider.'},
         {'symbol':'PipProvider','explanation':'Construct the pip-specific protocol adapter using factory, constraints, dependency policy and upgrade strategy.'},
         {'symbol':'RLResolver','explanation':'Create the general resolvelib resolver with the provider and reporter; candidate semantics stay in the pip adapter.'},
         {'symbol':'resolver.resolve','explanation':'Search over collected requirements with a bounded maximum round count; catch impossible/depth errors and translate them.'},
         {'symbol':'result.mapping.values','explanation':'Convert selected candidates into installation requirements, handling base candidates before extra-qualified representations.'}
       ]},
       {'title':'Pip chooses which requirement identity to resolve next','project':'pip','version':md.version('pip'),'path':'pip/_internal/resolution/resolvelib/provider.py','callable':'PipProvider.get_preference','steps':[
         {'symbol':'information[identifier]','explanation':'Read the requirements currently contributing information to one candidate identity.'},
         {'symbol':'operators','explanation':'Collect version operators to recognize pinned, upper-bounded and otherwise constrained requirements.'},
         {'symbol':'requested_order','explanation':'Look up user request position as one preference component; it is not the entire resolution order.'},
         {'symbol':'conflict_promoted','explanation':'Previously relevant conflicts can promote an identity for earlier reconsideration.'},
         {'symbol':'return','explanation':'Return a preference tuple ordered by conflict promotion, directness, pinnedness, upper bound, request order, constrainedness and identifier in this installed version.'}
       ]},
       {'title':'An extra remains tied to exactly one base candidate','project':'pip','version':md.version('pip'),'path':'pip/_internal/resolution/resolvelib/candidates.py','callable':'ExtrasCandidate.iter_dependencies','steps':[
         {'symbol':'self.base','explanation':'The extra-qualified candidate wraps an already identified base candidate rather than selecting independent code.'},
         {'symbol':'factory.make_requirement_from_candidate','explanation':'Yield a requirement on that exact base, preventing different extras from choosing incompatible base versions.'},
         {'symbol':'iter_provided_extras','explanation':'Compare requested extras with the extras actually advertised by this distribution; report unsupported names.'},
         {'symbol':'self.base.dist.iter_dependencies','explanation':'Evaluate dependencies with the valid selected extra set and create resolver requirements for active edges.'},
         {'symbol':'get_install_requirement','explanation':'Return None for the wrapper itself; the base candidate supplies the installation requirement, avoiding duplicate installation.'}
       ]}
      ],
      'model_limits':['Finite in-memory candidate catalog; no index/download/metadata build execution.','Use packaging.Requirement, Version and SpecifierSet rather than lexical/integer version comparison.','Prerelease filtering policy must be explicit; matching a specifier and candidate preference are distinct.','Candidate eligibility requires Requires-Python and active marker/extra edges.']}
    (ROOT/'content/dependency_examples.json').write_text(json.dumps(examples,indent=2))
    recorder=Recorder(args.python)
    with tempfile.TemporaryDirectory(prefix='fde-dependencies-') as d:
        tmp=Path(d)
        recorder.run('target-runtime',[args.python,'-c','import sys,platform;print(sys.version);print(sys.executable);print(platform.platform())'],tmp)
        recorder.run('pip-version',[args.frontend_python,'-m','pip','--version'],tmp)
        uv=shutil.which('uv')
        if uv:recorder.run('uv-version',[uv,'--version'],tmp)
        target=tmp/'target';recorder.run('create-clean-target',[args.python,'-m','venv',target],tmp)
        python=target/'bin/python'
        # Use the selected frontend to target the clean interpreter, keeping its exact pip version explicit.
        # --python means this experiment can use a separately built CPython lacking ensurepip/pip.
        pip=[args.frontend_python,'-m','pip','--python',python]
        common=['--no-index','--find-links',wheelhouse,'--only-binary',':all:','--ignore-installed']
        def install_case(label,reqs,expected=0,extra=()):
            report=tmp/f'{label}-report.json'
            p=recorder.run(label,[*pip,'install',*common,'--dry-run','--report',report,*extra,*reqs],tmp,expected)
            if report.exists():
                payload=json.loads(report.read_text());(ARTIFACTS/f'{label}-report.json').write_text(json.dumps(payload,indent=2))
                chosen={item['metadata']['name']:item['metadata']['version'] for item in payload['install']}
                recorder.observations.append({'case':label,'selected':chosen,'report':'artifacts/dependency-lab/'+report.name});recorder.save();return p,chosen
            return p,None
        p,chosen=install_case('backtracking',['fde-app>=1','fde-db>=2'])
        recorder.check('backtracking result uses older compatible app',chosen=={'fde-app':'1.5.0','fde-db':'2.0.0','fde-codec':'2.5.1'},chosen)
        p,_=install_case('conflicting-roots',['fde-app==2.0.0','fde-db>=2'],'nonzero')
        recorder.check('conflict diagnostic mentions resolution',any(x in (p.stdout+p.stderr).lower() for x in ['resolutionimpossible','conflict','cannot install']))
        _,chosen=install_case('consistent-cycle',['fde-cycle-a==1.0.0'])
        recorder.check('consistent cycle resolves finitely',chosen=={'fde-cycle-a':'1.0.0','fde-cycle-b':'1.0.0'},chosen)
        _,base=install_case('extra-off',['fde-feature==1.0.0'])
        _,fast=install_case('extra-on',['fde-feature[fast]==1.0.0'])
        recorder.check('extra adds accelerator without removing base dependency','fde-accelerator' not in base and 'fde-accelerator' in fast and fast.get('fde-codec')=='2.5.1',{'base':base,'fast':fast})
        _,chosen=install_case('target-markers',['fde-target==1.0.0'])
        version=tuple(map(int,recorder.records[0]['stdout'].split()[0].split('.')[:2]))
        expected_codec='2.5.1' if version<(3,13) else '3.2.0'
        recorder.check('actual target marker selection',chosen.get('fde-codec')==expected_codec and 'fde-linux-helper' in chosen and 'fde-win-helper' not in chosen,chosen)
        constraints=tmp/'constraints.txt';constraints.write_text('fde-codec<2.5\nfde-not-requested==8.0\n')
        _,chosen=install_case('constraints',['fde-app>=1','fde-db>=2'],extra=['--constraint',constraints])
        recorder.check('constraint restricts candidate but does not request installation',chosen.get('fde-codec')=='2.3.0' and 'fde-not-requested' not in chosen,chosen)
        _,pre=install_case('prerelease-explicit',['fde-codec==2.4.0rc1'])
        recorder.check('explicit prerelease request selects prerelease',pre.get('fde-codec')=='2.4.0rc1',pre)
        _,pre=install_case('prerelease-policy-opt-in',['fde-codec<2.5'],extra=['--pre'])
        recorder.check('prerelease policy opt-in changes eligible candidates',pre.get('fde-codec')=='2.4.0rc1',pre)
        grammar_code = """import json,importlib.metadata as m
from packaging.version import Version
from packaging.specifiers import SpecifierSet
from packaging.markers import Marker
from packaging.requirements import Requirement
versions=['1.0.dev1','1.0a1','1.0b1','1.0rc1','1.0','1.0+local.1','1.0.post1','1!0.1','2.0']
queries=[('~=2.5',['2.5','2.5.1','2.9','3.0']),('~=2.5.0',['2.5','2.5.1','2.6']),('==1.0',['1.0','1.0+gpu.1','1.0.post1']),('==1.0.*',['1.0','1.0.5','1.1']),('<2.5',['2.4.0rc1','2.4','2.5rc1'])]
r={'packaging':m.version('packaging'),'ordered':sorted(versions,key=Version),'specifier_cases':[{'specifier':s,'contains_default':{v:SpecifierSet(s).contains(v) for v in vs},'contains_pre_opt_in':{v:SpecifierSet(s).contains(v,prereleases=True) for v in vs}} for s,vs in queries],'parsed_requirement':str(Requirement('FDE_Feature[fast]>=1; python_version < \"3.13\"')),'markers':{v:Marker('python_version < \"3.13\"').evaluate({'python_version':v}) for v in ['3.12','3.13']}}
print(json.dumps(r,indent=2))
"""
        grammar=recorder.run('real-pep440-and-requirement-grammar',[args.frontend_python,'-c',grammar_code],tmp)
        (ARTIFACTS/'grammar.json').write_text(grammar.stdout)
        groups=tmp/'group-project';groups.mkdir()
        (groups/'pyproject.toml').write_text('[project]\nname="fde-local-workflow"\nversion="1.0.0"\nrequires-python=">=3.10"\n[dependency-groups]\ndev=["fde-feature[fast]==1.0.0"]\n')
        group_report=tmp/'dependency-group-report.json'
        recorder.run('pip-local-dependency-group',[*pip,'install',*common,'--dry-run','--report',group_report,'--group',str(groups/'pyproject.toml')+':dev'],tmp)
        group_payload=json.loads(group_report.read_text());group_selected={x['metadata']['name']:x['metadata']['version'] for x in group_payload['install']}
        recorder.check('local dependency group provisions members without project install','fde-feature' in group_selected and 'fde-accelerator' in group_selected and 'fde-local-workflow' not in group_selected,group_selected)
        (ARTIFACTS/'dependency-group-report.json').write_text(json.dumps(group_payload,indent=2))
        install_case('requires-python-rejection',['fde-impossible-python==1.0.0'],'nonzero')
        install_case('missing-offline-wheel',['fde-package-not-in-wheelhouse==1.0'],'nonzero')
        # Install a complete hash-pinned closure into the temporary target.
        selected=[next(c for c in catalog if c['name']==n and c['version']==v) for n,v in {'fde-app':'1.5.0','fde-db':'2.0.0','fde-codec':'2.5.1'}.items()]
        requirements=ARTIFACTS/'requirements-hashed.txt'
        requirements.write_text('\n'.join(f'{c["name"]}=={c["version"]} --hash=sha256:{c["sha256"]}' for c in selected)+'\n')
        recorder.run('hash-checked-clean-install',[*pip,'install','--no-index','--find-links',wheelhouse,'--require-hashes','-r',requirements],tmp)
        recorder.run('installed-check',[*pip,'check'],tmp)
        recorder.run('installed-identities',[python,'-c','import importlib.metadata as m; print({n:m.version(n) for n in ["fde-app","fde-db","fde-codec"]})'],tmp)
        recorder.run('freeze-captures-resolved-not-intent',[*pip,'freeze'],tmp)
        badhouse=tmp/'tampered';badhouse.mkdir()
        codec=next(c for c in selected if c['name']=='fde-codec')
        bad=badhouse/codec['filename'];shutil.copyfile(wheelhouse/codec['filename'],bad)
        # A valid ZIP modification changes artifact bytes while preserving a parseable wheel.
        with zipfile.ZipFile(bad,'a') as z:z.writestr('UNREQUESTED.txt','deliberate artifact tampering')
        onehash=tmp/'codec-hashed.txt';onehash.write_text(f'fde-codec==2.5.1 --hash=sha256:{codec["sha256"]}\n')
        p=recorder.run('tampered-artifact-rejected',[*pip,'install','--dry-run','--ignore-installed','--no-index','--find-links',badhouse,'--require-hashes','-r',onehash],tmp,'nonzero')
        recorder.check('tamper rejection is a hash mismatch','hash' in (p.stdout+p.stderr).lower())
        # Compare explicitly isolated cache contents; local wheel use need not populate HTTP/build caches.
        recorder.run('pip-cache-info-after-local-wheel-use',[*pip,'cache','info'],tmp)
        recorder.run('pip-cache-list-after-local-wheel-use',[*pip,'cache','list'],tmp)
        # Record supported lock interface and an actual current-target pylock, not a guessed CLI.
        recorder.run('pip-lock-current-target',[*pip,'lock','--no-index','--find-links',wheelhouse,'-o',ARTIFACTS/'pylock.pip.toml','fde-app>=1','fde-db>=2'],tmp)
        lock=(ARTIFACTS/'pylock.pip.toml').read_text();recorder.check('pip emitted pylock with selected app','1.5.0' in lock and 'lock-version' in lock)
        roots=ARTIFACTS/'requirements.in';roots.write_text('fde-app>=1\nfde-db>=2\n')
        if uv:
            for label,extra,out in [
                ('uv-compile-hashed',['--generate-hashes'],ARTIFACTS/'requirements.uv.txt'),
                ('uv-compile-pylock',['--format','pylock.toml'],ARTIFACTS/'pylock.uv.toml'),
            ]:
                recorder.run(label,[uv,'pip','compile','--offline','--no-index','--find-links',wheelhouse,'--python',python,*extra,'-o',out,roots],tmp)
            uvlocked=(ARTIFACTS/'requirements.uv.txt').read_text();recorder.check('uv resolution agrees on controlled catalog','fde-app==1.5.0' in uvlocked and 'fde-codec==2.5.1' in uvlocked)
            # Cross-target compilation changes marker evaluation without executing foreign binaries.
            target_roots=ARTIFACTS/'target.in';target_roots.write_text('fde-target==1.0.0\n')
            recorder.run('uv-compile-target313-windows',[uv,'pip','compile','--offline','--no-index','--find-links',wheelhouse,'--python-version','3.13','--python-platform','x86_64-pc-windows-msvc','--no-annotate','-o',ARTIFACTS/'target313-windows.txt',target_roots],tmp)
            cross=(ARTIFACTS/'target313-windows.txt').read_text();recorder.check('cross target changes conditional edges','fde-win-helper==1.0.0' in cross and 'fde-codec==3.2.0' in cross and 'fde-linux-helper==' not in cross)
            project=ARTIFACTS/'uv-project';project.mkdir(exist_ok=True)
            (project/'pyproject.toml').write_text('[project]\nname="fde-resolution-project"\nversion="1.0.0"\nrequires-python=">=3.12,<3.13"\ndependencies=["fde-app>=1", "fde-db>=2"]\n[tool.uv]\npackage=false\n')
            recorder.run('uv-project-lock',[uv,'lock','--offline','--no-index','--find-links',wheelhouse,'--python',python],project)
            recorder.check('uv project lock records selected app',(project/'uv.lock').exists() and '1.5.0' in (project/'uv.lock').read_text())
            uvtarget=tmp/'uv-target';recorder.run('uv-create-clean-target',[uv,'venv','--python',python,uvtarget],tmp)
            recorder.run('uv-hash-checked-sync',[uv,'pip','sync','--offline','--no-index','--find-links',wheelhouse,'--python',uvtarget/'bin/python','--require-hashes',ARTIFACTS/'requirements.uv.txt'],tmp)
            recorder.run('uv-installed-check',[uv,'pip','check','--python',uvtarget/'bin/python'],tmp)
        recorder.observations.append({'case':'tool-boundary','note':'Pip dry-run/report is actual resolver execution without target installation. Hash/uv sync cases perform actual installation into disposable target venvs. Elapsed durations are diagnostic records, not comparative benchmarks.'})
        recorder.save()
    print(json.dumps({'records':len(recorder.records),'assertions':len(recorder.checks),'all_assertions_passed':all(c['passed'] for c in recorder.checks),'expected_nonzero_cases':[r['case'] for r in recorder.records if r['expected']=='nonzero'],'evidence':str(EVIDENCE)},indent=2))
if __name__=='__main__':main()
