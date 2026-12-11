"""Create a source bundle and verify it without the private research build tree."""
from pathlib import Path
import hashlib
import json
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
assert len(docs)==5 and sections==81,sections
assert len(walks)==34 and steps==204,(len(walks),steps)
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
    bundle()
    with tempfile.TemporaryDirectory(prefix='fde-clean-bundle-') as directory:
        with zipfile.ZipFile(DESTINATION) as archive:
            archive.extractall(directory)
        run = subprocess.run([sys.executable, '-c', PROBE], cwd=Path(directory)/'python-engineering-lab',
                             text=True, capture_output=True, timeout=240)
        if run.returncode:
            print(run.stdout); print(run.stderr, file=sys.stderr); raise SystemExit(run.returncode)
        report = {'date':'2026-12-11 Asia/Kolkata','observer':'ASSISTANT_RUN',
                  'meaning':'Clean extracted bundle; no private CPython build tree, no public index required by fixed build.',
                  'exit_code':run.returncode,'result':json.loads(run.stdout),'server_log':run.stderr,
                  'limits':['Same workspace OS/interpreter; not a second operating-system execution test.']}
        (ROOT/'evidence/clean-bundle-v2.json').write_text(json.dumps(report,indent=2)+'\n')
    count=bundle()
    print(json.dumps({'files':count,'bytes':DESTINATION.stat().st_size,'path':str(DESTINATION),
                      'sha256':hashlib.sha256(DESTINATION.read_bytes()).hexdigest(),'clean_extract_passed':True},indent=2))
