"""Measure the actual PyPA build frontend using captured offline dependencies."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import venv
ROOT=Path(__file__).resolve().parents[1]
log=[]
with tempfile.TemporaryDirectory(prefix='fde-build-frontend-') as d:
    tmp=Path(d);env=tmp/'frontend';venv.EnvBuilder(with_pip=True).create(env);python=env/'bin/python'
    project=tmp/'specimen';shutil.copytree(ROOT/'specimen',project,ignore=shutil.ignore_patterns('build','*.egg-info','dist','__pycache__'))
    context=os.environ.copy();context.pop('PYTHONPATH',None);context.pop('PYTHONHOME',None)
    context.update(PIP_NO_INDEX='1',PIP_FIND_LINKS=str(ROOT/'artifacts'),PIP_DISABLE_PIP_VERSION_CHECK='1')
    for command in [
        [python,'-m','pip','install','--no-index','--find-links',ROOT/'artifacts/research-tools','--find-links',ROOT/'artifacts','build'],
        [python,'-c','import sys,importlib.metadata as m; print(sys.version); print({n:m.version(n) for n in ["build","pyproject_hooks","packaging","pip"]})'],
        [python,'-m','build','--outdir',ROOT/'artifacts/build-frontend',project],
    ]:
        p=subprocess.run(list(map(str,command)),cwd=tmp,env=context,text=True,capture_output=True,timeout=180)
        log.append(dict(command=list(map(str,command)),cwd=str(tmp),stdout=p.stdout,stderr=p.stderr,exit_code=p.returncode,evidence='Measured execution'))
        (ROOT/'evidence/build-frontend.json').write_text(json.dumps(log,indent=2))
        if p.returncode:raise RuntimeError(json.dumps(log[-1],indent=2))
print('PyPA build frontend: '+str(len(log))+' commands passed; default isolation and sdist-to-wheel build measured.')
