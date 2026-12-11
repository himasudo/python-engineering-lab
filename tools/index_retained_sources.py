"""Index every exact walkthrough location alongside the original excerpt catalog."""
from pathlib import Path
import hashlib,json,re,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server
path=ROOT/'content/sources.json';original=json.loads(path.read_text());records=[];ids=set()
for item in original:
 if item['id'].startswith('walk-'):continue
 item=dict(item)
 if item['project']=='pip' and item['path']=='pip/_internal/operations/build/wheel.py':item['id']='pip-build-wheel'
 base=item['id'];number=2
 while item['id'] in ids:item['id']=base+'-'+str(number);number+=1
 ids.add(item['id']);folder='cpython-3.12.3' if item['project']=='CPython' else item['project']+'-'+item['version']
 item['retained_file']='sources/'+folder+'/'+item['path'];records.append(item)
for walk in server.source_walks():
 for index,step in enumerate(walk['steps']):
  relative=step.get('path',step.get('source_path',walk.get('path',walk.get('source_path'))))
  retained=ROOT/step.get('source_file',walk.get('source_file','sources/cpython-3.12.3/'+relative))
  body=retained.read_bytes();text=body.decode();excerpt=step['excerpt']
  if excerpt not in text:raise ValueError('Excerpt mismatch: '+str(retained))
  ident='walk-'+walk['id']+'-'+str(index+1)
  if ident in ids:raise ValueError(ident)
  ids.add(ident)
  version=step.get('version',walk.get('version'));project='CPython' if version=='v3.12.3' else walk.get('project','pip')
  start=text[:text.index(excerpt)].count('\n')+1
  # pip keeps its package under src/ upstream. A Debian-patched copy has no upstream file of the same bytes, so it gets no link.
  upstream='https://github.com/python/cpython/blob/v3.12.3/' if project=='CPython' else f'https://github.com/pypa/{project}/blob/{version}/'+('src/' if project=='pip' else '')
  fallback=None if 'ubuntu' in str(version) else upstream+relative+'#L'+str(step['line'])
  records.append({'id':ident,'project':project,'version':version,'path':relative,'symbol':step.get('symbol',step.get('callable')),'start':start,'excerpt':excerpt,'sha256':hashlib.sha256(body).hexdigest(),'url':step.get('url',step.get('source_url',fallback)),'retained_file':str(retained.relative_to(ROOT)),'evidence':'Source-code inspection; literal retained file/hash','walk_id':walk['id']})
path.write_text(json.dumps(records,indent=2));print('Indexed',len(records),'unique source locations')
