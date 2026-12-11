"""Create a source bundle and verify it without the private research build tree."""
from pathlib import Path
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {'.git', '.research', '__pycache__', '.mypy_cache', '.pytest_cache', '.ruff_cache', '.lab-venv'}
DESTINATION = ROOT.parent / 'Python_Engineering_Lab.zip'


def source_files():
    return sorted(p for p in ROOT.rglob('*') if p.is_file()
                  and not EXCLUDED.intersection(p.relative_to(ROOT).parts)
                  and p.suffix != '.pyc' and p.name != 'MANIFEST_SHA256.json')


def bundle():
    files = source_files()
    manifest = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (ROOT / 'MANIFEST_SHA256.json').write_text(json.dumps(manifest, indent=2) + '\n')
    with zipfile.ZipFile(DESTINATION, 'w', zipfile.ZIP_DEFLATED) as archive:
        for p in files + [ROOT / 'MANIFEST_SHA256.json']:
            archive.write(p, 'python-engineering-lab/' + str(p.relative_to(ROOT)))
    with zipfile.ZipFile(DESTINATION) as archive:
        assert archive.testzip() is None
        for relative, digest in manifest.items():
            assert hashlib.sha256(archive.read('python-engineering-lab/' + relative)).hexdigest() == digest
    return len(files)


PROBE = '''
import hashlib,json,threading
from pathlib import Path
from urllib.request import urlopen
import server
from workbench.runner import build_case
root=Path.cwd()
assert not (root/'.research').exists()
manifest=json.loads((root/'MANIFEST_SHA256.json').read_text())
for name,digest in manifest.items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest
docs=server.depth_documents();walks=server.source_walks()
sections=sum(len(d['sections']) for d in docs);steps=sum(len(w['steps']) for w in walks)
assert len(docs)==5 and all(d['sections'] for d in docs),sections
assert len({d['id'] for d in docs})==len(docs)
assert walks and all(w['steps'] for w in walks),(len(walks),steps)
assert len({w['id'] for w in walks})==len(walks)
http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
routes=['/','/api/depth','/api/walks','/api/experiments','/api/field-labs','/api/workbench','/api/dependency-examples','/api/wheels','/files/content/deep_execution.md']
try:
 for route in routes:
  with urlopen('http://127.0.0.1:'+str(http.server_port)+route) as response:assert response.status==200 and len(response.read())>20
finally:http.shutdown();http.server_close();t.join()
result=build_case('metadata-static')
assert result['status']=='captured',result
assert all(c['exit_code']==0 for c in result['commands']),result
print(json.dumps({'manifest_files':len(manifest),'modules':len(docs),'sections':sections,'walks':len(walks),'walk_steps':steps,'http_routes':routes,'fresh_build':result}))
'''


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, default=ROOT/'evidence/remediation/clean-bundle.json')
    args = parser.parse_args()
    if args.report.resolve() in {(ROOT/'evidence/clean-bundle.json').resolve(), (ROOT/'evidence/clean-bundle-v2.json').resolve()}:
        parser.error('Keep inherited clean-bundle captures; choose a new report file')
    bundle()
    with tempfile.TemporaryDirectory(prefix='fde-clean-bundle-') as directory:
        with zipfile.ZipFile(DESTINATION) as archive:
            archive.extractall(directory)
        extracted = Path(directory)/'python-engineering-lab'
        private_home, private_tmp = Path(directory)/'home', Path(directory)/'tmp'
        private_home.mkdir(); private_tmp.mkdir()
        environment = {'PATH':os.defpath,'HOME':str(private_home),'TMPDIR':str(private_tmp),
                       'PIP_CONFIG_FILE':os.devnull,'PIP_NO_INDEX':'1','PIP_NO_CACHE_DIR':'1',
                       'PIP_DISABLE_PIP_VERSION_CHECK':'1','PYTHONNOUSERSITE':'1'}
        clean_env = Path(directory)/'clean-venv'
        clean_python = clean_env/'bin/python'
        commands = []
        for argv in ([sys.executable,'-I','-m','venv',str(clean_env)],
                     [str(clean_python),'-m','pip','install','--no-index','--find-links',str(extracted/'artifacts'),
                      '-r',str(extracted/'requirements-lab.txt')]):
            install = subprocess.run(argv, cwd=extracted, env=environment, text=True, capture_output=True, timeout=120)
            commands.append({'command':argv,'cwd':str(extracted),'environment':environment,
                             'exit_code':install.returncode,'stdout':install.stdout,'stderr':install.stderr})
            if install.returncode:
                print(install.stdout); print(install.stderr, file=sys.stderr); raise SystemExit(install.returncode)
        run = subprocess.run([str(clean_python), '-c', PROBE], cwd=extracted, env=environment,
                             text=True, capture_output=True, timeout=240)
        if run.returncode:
            print(run.stdout); print(run.stderr, file=sys.stderr); raise SystemExit(run.returncode)
        report = {'captured_utc':datetime.now(timezone.utc).isoformat(),'observer':'ASSISTANT_RUN',
                  'meaning':'Clean extracted bundle and fresh venv installed from the bundled offline wheelhouse; no private CPython build tree.',
                  'installation_commands':commands,
                  'exit_code':run.returncode,'result':json.loads(run.stdout),'server_log':run.stderr,
                  'limits':['Same workspace OS/interpreter; not a second operating-system execution test.']}
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report,indent=2)+'\n')
    count=bundle()
    print(json.dumps({'files':count,'bytes':DESTINATION.stat().st_size,'path':str(DESTINATION),
                      'sha256':hashlib.sha256(DESTINATION.read_bytes()).hexdigest(),'clean_extract_passed':True},indent=2))
