"""Summarize retained evidence without turning recipes/models into measurements."""
from pathlib import Path
import ast,json,re,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server

def load(name):return json.loads((ROOT/'evidence'/name).read_text())
def summarize(name):
 data=load(name);records=data if isinstance(data,list) else data.get('records',data.get('results',[]))
 return {'records':len(records),'exit_codes':[r.get('exit_code') for r in records],'path':'evidence/'+name}
old=load('lifecycle.json');frontend=load('build-frontend.json')
summary={'revision':2,'date':'2026-12-11 Asia/Kolkata','meaning':'Assistant-run companion evidence; not learner mastery','runtimes':{'source_baseline':'CPython v3.12.3','exact_execution_probe':load('execution-deep.json')['records'][0]['observations'],'app_tools':'Each live server/target records its own identity; captured packaging/dependency runs use CPython3.12.16'},'deep_material':{'modules':len(server.depth_documents()),'sections':sum(len(d['sections']) for d in server.depth_documents()),'words':sum(len(p.read_text().split()) for p in (ROOT/'content').glob('deep_*.md')),'walks':len(server.source_walks()),'walk_steps':sum(len(w['steps']) for w in server.source_walks()),'source_locations':len(json.loads((ROOT/'content/sources.json').read_text()))},'collections':{name:summarize(name) for name in ['execution-deep.json','imports-deep.json','dependencies-deep.json','packaging-matrix.json','native-tags.json','index-cache.json','lifecycle.json','build-frontend.json','native.json']},'packaging_acceptance':load('workbench/verification.json'),'build_frontend_versions':ast.literal_eval(frontend[1]['stdout'].splitlines()[-1]),'limitations':['Exact CPython3.12.3 measurements use a 64-bit debug build, not a claim about identical release-build allocator bytes.','GDB unavailable and ptrace/strace denied; native debugger/system-call recipes are not labeled successful.','Foreign targets are resolution/compatibility checks, not foreign binary execution.','Interactive operation/import/resolution models have explicit bounded scope and are not full production emulators.','Temporary source/venv paths in captures are historical; editable artifacts with those paths are for inspection.','Passing software/experiment checks does not establish exhaustive pedagogy or learner mastery.']}
for name,file in [('python','server-tests-v2.log'),('javascript','model-tests-v2.log')]:
 path=ROOT/'evidence'/file
 if path.exists():
  text=path.read_text();match=re.search(r'Ran (\d+) tests',text) if name=='python' else re.search(r'tests (\d+)',text)
  summary.setdefault('application_tests',{})[name]={'count':int(match.group(1)) if match else None,'log':'evidence/'+file,'passed':('OK' in text if name=='python' else bool(re.search(r'fail 0\b',text)))}
(ROOT/'evidence/summary.json').write_text(json.dumps(summary,indent=2));print('Updated revision2 evidence summary.')
