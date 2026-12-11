"""Build and install the specimen offline in disposable directories.

Nothing is written to the system interpreter, and inherited evidence is never overwritten: every
run writes a new directory (default evidence/lifecycle-<interpreter tag>/) holding lifecycle.json,
wheels.json, installed-files.json and summary.json, plus the built artifacts.

The backend comes from the lab's setuptools 84.2.1 wheel (artifacts/), put first on sys.path in an
isolated (-I) process, so a system setuptools such as Ubuntu's 68.1.2 is not used by the direct
hook calls. evidence/wheel-provenance.json compares that wheel with PyPI's.

    python3 experiments/lifecycle.py [--python /usr/bin/python3.12] [--output-dir evidence/lifecycle-ubuntu-py312]

The evidence/lifecycle.json, wheels.json, installed-files.json and summary.json files at the top of
evidence/ are an inherited capture from an earlier runtime and are left as they are.
"""
from __future__ import annotations
import argparse
import base64
import csv
import datetime as _dt
import hashlib
import importlib.metadata as md
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from workbench.discovery import _setuptools_dir  # noqa: E402
ARTIFACTS=ROOT/'artifacts'
log=[]
OUTPUT:Path|None=None
HOME:Path|None=None

def run(args,cwd,expected=0):
    env={k:v for k,v in os.environ.items() if not k.startswith('PYTHON') and not k.startswith('PIP_')}
    env.update(PIP_DISABLE_PIP_VERSION_CHECK='1',PIP_NO_CACHE_DIR='1',HOME=str(HOME))
    p=subprocess.run([str(s) for s in args],cwd=cwd,env=env,capture_output=True,text=True,timeout=300)
    lab=lambda text:text.replace(str(ROOT),'<lab>')  # the checkout location is not part of the observation
    record={'command':[lab(str(s)) for s in args],'cwd':lab(str(cwd)),'stdout':lab(p.stdout),'stderr':lab(p.stderr),'exit_code':p.returncode,'expected_exit':expected,'evidence':'Measured execution'}
    log.append(record)
    (OUTPUT/'lifecycle.json').write_text(json.dumps(log,indent=2))
    if expected is not None and p.returncode!=expected:raise RuntimeError(json.dumps(record,indent=2))
    return p

def fixture(name):
    """Return the lab's wheel for name; rebuild one from an installed distribution only if it is missing.

    A rebuild needs a RECORD file. Debian packages (for example Ubuntu's python3-setuptools) install an
    .egg-info or a .dist-info without RECORD, so Distribution.files is None and no rebuild is possible.
    """
    existing=sorted(ARTIFACTS.glob(f'{name.replace("-","_")}-*-py3-none-any.whl'))
    if existing:return existing[-1]
    d=md.distribution(name)
    if not d.files:raise RuntimeError(f'{name} {d.version} has no RECORD (Debian or egg-info install); cannot rebuild a wheel from it. Put a wheel in artifacts/.')
    files={}
    for f in d.files:
        text=str(f)
        if '..' in f.parts or '__pycache__' in f.parts or text.endswith(('.pyc','/RECORD','/INSTALLER','/REQUESTED','/direct_url.json')):continue
        path=Path(d.locate_file(f))
        if path.is_file():files[text]=path.read_bytes()
    distinfo=next((p.split('/')[0] for p in files if p.endswith('.dist-info/METADATA')),None)
    if distinfo is None:raise RuntimeError(f'{name} has no .dist-info/METADATA among its RECORD entries')
    record=io.StringIO();writer=csv.writer(record,lineterminator='\n')
    for path,body in files.items():
        h=base64.urlsafe_b64encode(hashlib.sha256(body).digest()).rstrip(b'=').decode()
        writer.writerow([path,'sha256='+h,len(body)])
    writer.writerow([distinfo+'/RECORD','','']);files[distinfo+'/RECORD']=record.getvalue().encode()
    target=OUTPUT/f'{name.replace("-","_")}-{d.version}-py3-none-any.whl'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for p,b in files.items():z.writestr(p,b)
    return target

def wheel_data(path,kind):
    with zipfile.ZipFile(path) as z:
        result={'filename':path.name,'kind':kind,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'files':[],'evidence':'Measured execution: actual ZIP artifact'}
        for name in z.namelist():
            raw=z.read(name)
            result['files'].append({'path':name,'size':len(raw),'text':raw.decode(errors='replace') if len(raw)<100000 else '[Too large for inline view]'})
        return result

def hook(python,hook_name,destination,cwd):
    code=(f'import sys; sys.path.insert(0, {str(_setuptools_dir())!r}); '
          f'from setuptools import build_meta as b; import setuptools; '
          f'print(setuptools.__version__, setuptools.__file__); print(b.{hook_name}({str(destination)!r}))')
    return run([python,'-I','-c',code],cwd)

def identity(python):
    code='import sys,platform,json; print(json.dumps({"version":sys.version,"executable":sys.executable,"platform":platform.platform()}))'
    return json.loads(subprocess.run([python,'-I','-c',code],capture_output=True,text=True,check=True).stdout)

def main():
    global OUTPUT,HOME
    parser=argparse.ArgumentParser()
    parser.add_argument('--python',default=sys.executable)
    parser.add_argument('--output-dir')
    args=parser.parse_args()
    python=args.python;who=identity(python)
    tag='lifecycle-'+Path(who['executable']).name.replace('.','')
    OUTPUT=ROOT/(args.output_dir or f'evidence/{tag}')
    if OUTPUT.resolve()==(ROOT/'evidence').resolve():raise SystemExit('Refusing to write into evidence/ itself; inherited files live there.')
    OUTPUT.mkdir(parents=True,exist_ok=True)
    fixtures=[fixture('packaging'),fixture('setuptools')]
    wheelhouse_note='artifacts/ (lab wheels; see evidence/wheel-provenance.json)'
    with tempfile.TemporaryDirectory(prefix='python-engineering-') as tmp:
        tmp=Path(tmp);HOME=tmp/'home';HOME.mkdir()
        project=tmp/'specimen';shutil.copytree(ROOT/'specimen',project,ignore=shutil.ignore_patterns('build','*.egg-info','dist','__pycache__'))
        build=tmp/'builds';build.mkdir();normal=build/'regular';normal.mkdir();edit=build/'editable';edit.mkdir();sd=build/'sdist';sd.mkdir()
        for hook_name,destination in [('build_wheel',normal),('build_editable',edit),('build_sdist',sd)]:
            hook(python,hook_name,destination,project)
        wheel=next(normal.glob('*.whl'));editable=next(edit.glob('*.whl'));sdist=next(sd.glob('*.tar.gz'))
        for p in (wheel,editable,sdist):shutil.copy2(p,OUTPUT/p.name)
        # The source archive must hold everything its backend needs to build a wheel.
        unpack=tmp/'unpack';unpack.mkdir()
        with tarfile.open(sdist) as t:t.extractall(unpack,filter='data')
        sdist_root=next(unpack.iterdir());from_sdist=build/'from-sdist';from_sdist.mkdir()
        hook(python,'build_wheel',from_sdist,sdist_root)
        # Frontend path with build isolation: the interpreter's own pip provisions the backend from the lab wheels.
        pip_out=build/'pip-isolated';pip_out.mkdir()
        run([python,'-m','pip','--version'],tmp)
        run([python,'-m','pip','wheel','--no-index','--find-links',ARTIFACTS,'--no-deps','--wheel-dir',pip_out,project],tmp)
        # A new target environment: no inherited third-party packages.
        env=tmp/'target';run([python,'-m','venv',env],tmp);target=env/'bin/python'
        run([target,'-m','pip','--version'],tmp)
        before=sorted(str(p.relative_to(env)) for p in env.rglob('*') if p.is_file())
        run([target,'-m','pip','install','--no-index','--find-links',ARTIFACTS,wheel],tmp)
        after=sorted(str(p.relative_to(env)) for p in env.rglob('*') if p.is_file())
        run([target,'-c','import trace_probe,importlib.metadata as m; print(trace_probe.__file__); print(trace_probe.accepts("3.12", ">=3.10,<4")); print(trace_probe.message()); print(m.version("trace-probe-lab"))'],tmp)
        run([env/'bin/trace-probe','3.12','>=3.10,<4'],tmp)
        run([target,'-m','unittest','discover','-s',project/'tests','-v'],tmp)
        run([target,'-m','pip','check'],tmp)
        run([target,'-c','import importlib.metadata as m; d=m.distribution("trace-probe-lab"); print(d.read_text("entry_points.txt")); print(d.read_text("direct_url.json"))'],tmp)
        # A source edit cannot change a regular installed copy.
        resource=project/'src/trace_probe/message.txt';original=resource.read_text();resource.write_text('EDITED SOURCE RESOURCE\n')
        run([target,'-c','import trace_probe; print(trace_probe.message()); assert "EDITED" not in trace_probe.message()'],tmp)
        # The backend goes into this disposable target only.
        run([target,'-m','pip','install','--no-index','--find-links',ARTIFACTS,'setuptools==84.2.1'],tmp)
        run([target,'-m','pip','install','--no-build-isolation','--no-deps','--editable',project],tmp)
        run([target,'-c','import sys,trace_probe; print(trace_probe.__file__); print(trace_probe.message()); assert "EDITED" in trace_probe.message(); print([p for p in sys.path if "specimen" in p])'],tmp)
        run([target,'-c','import pathlib,sys; [print(p.name, repr(p.read_text())) for d in sys.path if d.endswith("site-packages") for p in sorted(pathlib.Path(d).glob("*.pth"))]'],tmp)
        run([env/'bin/trace-probe','3.12','>=3.10,<4'],tmp)
        resource.write_text(original)
        run([target,'-c','import trace_probe; print(trace_probe.message()); assert "EDITED" not in trace_probe.message()'],tmp)
        run([target,'-m','pip','check'],tmp)
        run([target,'-c','import importlib.metadata as m; d=m.distribution("trace-probe-lab"); print(d.read_text("direct_url.json")); print(d.read_text("RECORD"))'],tmp)
        (OUTPUT/'installed-files.json').write_text(json.dumps({'before':before,'after':after,'added':sorted(set(after)-set(before)),'limitation':'Paths relative to one disposable venv; temporary paths no longer exist.'},indent=2))
        (OUTPUT/'wheels.json').write_text(json.dumps([wheel_data(OUTPUT/wheel.name,'regular'),wheel_data(OUTPUT/editable.name,'editable')],indent=2))
    pip_version=next(r['stdout'].split()[1] for r in log if r['command'][1:]==['-m','pip','--version'])
    summary={'evidence':'Measured execution, ASSISTANT_RUN','captured_utc':_dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
             'interpreter':who,'frontend_pip':pip_version,'backend':'setuptools 84.2.1 from artifacts/ (direct hooks) and from the wheelhouse (pip build isolation)',
             'wheelhouse':wheelhouse_note,'fixtures':[str(p.relative_to(ROOT)) for p in fixtures],
             'commands_recorded':len(log),'unexpected_failures':sum(x['exit_code']!=x['expected_exit'] for x in log if x['expected_exit'] is not None),
             'operations':['setuptools build_wheel/build_editable/build_sdist','wheel rebuilt from sdist','pip wheel with default build isolation, offline','clean venv regular install and console script','specimen unit tests','regular source edit isolation','editable source/resource updates and .pth contents','pip check','installed file diff'],
             'limitations':['The checkout directory is written as <lab> in recorded commands and output.','Source inspection is pinned to CPython 3.12.3 and setuptools 84.2.1; the interpreter that ran is recorded above.','Temporary editable paths no longer exist; the editable wheel here is for reading, not installing.','python -m build, uv and native extensions are not part of this experiment.']}
    (OUTPUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
