"""Build a topic-to-material/evidence index from retained technical requirements."""
from pathlib import Path
import json,re,sys
ROOT=Path(__file__).resolve().parents[1]
config=ROOT/'content/requirements.json'
if len(sys.argv)>1:
 text=Path(sys.argv[1]).read_text();group=None;topic=None;groups=[]
 for line in text.splitlines():
  match=re.match(r'### Part ([A-H]) — (.+)',line)
  if match:
   group={'part':match[1],'title':match[2],'topics':[]};groups.append(group);continue
  if line.startswith('## 6.'):break
  if group and line.startswith('- '):group['topics'].append(line[2:])
 config.write_text(json.dumps(groups,indent=2))
groups=json.loads(config.read_text())
modules={'A':'execution','B':'imports','C':'imports','D':'packaging','E':'packaging','F':'packaging','G':'dependencies','H':'integration'}
files={'execution':'deep_execution.md','imports':'deep_imports_env.md','packaging':'deep_packaging.md','dependencies':'deep_dependencies.md','integration':'deep_integration.md'}
evidence={'A':['execution-deep.json','cpython-build.json','native.json','native-trace.json','native-trials.json','gap-probes.json'],'B':['imports-deep.json','ubuntu-env.json','import-machinery.json','gap-probes.json'],'C':['imports-deep.json','execution-deep.json','ubuntu-env.json','gap-probes.json'],'D':['workbench/metadata-static.json','ubuntu-env.json','build-frontend.json','index-cache.json','gap-probes.json'],'E':['workbench/verification.json','packaging-matrix.json','backend-internals.json','gap-probes.json','field-owners.json'],'F':['workbench/verification.json','build-frontend.json','backend-internals.json','wheel-provenance.json','hook-exchange.json','gap-probes.json'],'G':['dependencies-deep.json','index-cache.json','resolver-trace.json','gap-probes.json'],'H':['workbench/verification.json','lifecycle.json','lifecycle-python312/lifecycle.json','hook-exchange.json','wheel-reproducibility.json']}
rows=[]
for group in groups:
 for index,topic in enumerate(group['topics']):
  boundary='Explanation/source walkthrough plus selected controlled measurements; read cited records for the exact measured variant.'
  if any(x in topic.lower() for x in ['page table','mmu','physical','gdb']):boundary='Mechanism explained; native tracing/page-table inspection not available in this workspace. Reproducible local recipe retained.'
  if 'alternative' in topic.lower():boundary='Implementation comparison explained; only CPython was executed.'
  if any(x in topic.lower() for x in ['platform','abi']):boundary='Real native Linux wheel and target resolution measured; foreign-platform binary execution not claimed.'
  if 'PyPI' in topic:boundary='Service/interface explained; real pip requests measured against a private Simple index, not public PyPI availability.'
  rows.append({'id':group['part']+f'{index+1:02d}','part':group['part'],'topic':topic,'material':'content/'+files[modules[group['part']]],'reader_route':'#depth/'+modules[group['part']],'evidence':['evidence/'+p for p in evidence[group['part']]],'boundary':boundary})
(ROOT/'content/coverage_matrix.json').write_text(json.dumps({'schema':'python-engineering-topic-coverage-v2','meaning':'A traceability index, not a claim that each topic has exhaustive dynamic instrumentation.','topics':rows},indent=2))
lines=['# Requirement-to-evidence matrix','', '11 December 2026. Technical bullets from Parts A–H and the integration requirements are indexed below. Evidence is attributed at the suite/case level; this does not imply every variant of every topic was executed.','', '| ID | Requested topic | Explanatory material | Evidence | Boundary |','| --- | --- | --- | --- | --- |']
for r in rows:
 topic=r['topic'].replace('|','\\|');lines.append('| '+r['id']+' | '+topic+' | ['+r['material']+']('+r['material']+') | '+', '.join('['+Path(p).name+']('+p+')' for p in r['evidence'])+' | '+r['boundary']+' |')
(ROOT/'REQUIREMENT_MATRIX.md').write_text('\n'.join(lines)+'\n');print('Indexed',len(rows),'technical requirement bullets.')
