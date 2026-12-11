"""A private loopback Simple index: observe real pip requests, artifacts and cache state."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import hashlib,json,os,subprocess,sys,tempfile,threading
ROOT=Path(__file__).resolve().parents[1]
WHEELS=ROOT/'artifacts/dependency-lab/wheelhouse';requests=[];records=[]
class Index(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  requests.append({'method':'GET','path':self.path,'accept':self.headers.get('Accept'),'if_none_match':self.headers.get('If-None-Match')})
  if self.path.startswith('/simple/'):
   name=self.path.strip('/').split('/')[-1].replace('-','_');files=sorted(WHEELS.glob(name+'-*.whl'))
   links=['<!doctype html><html><body>']
   for f in files:
    digest=hashlib.sha256(f.read_bytes()).hexdigest();links.append(f'<a href="/files/{f.name}#sha256={digest}">{f.name}</a>')
   links.append('</body></html>');body='\n'.join(links).encode();typ='text/html; charset=utf-8'
  elif self.path.startswith('/files/'):
   name=self.path.rsplit('/',1)[-1];file=WHEELS/name
   if not file.is_file() or file.parent!=WHEELS:self.send_error(404);return
   body=file.read_bytes();typ='application/octet-stream'
  else:self.send_error(404);return
  self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','public, max-age=600');self.send_header('ETag','"'+hashlib.sha256(body).hexdigest()+'"');self.end_headers();self.wfile.write(body)
server=ThreadingHTTPServer(('127.0.0.1',0),Index);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
try:
 with tempfile.TemporaryDirectory(prefix='fde-index-cache-') as d:
  base=Path(d);cache=base/'cache';index=f'http://127.0.0.1:{server.server_port}/simple/'
  for label in ('first-download','second-download'):
   dest=base/label;dest.mkdir();before=len(requests)
   command=[sys.executable,'-m','pip','--isolated','--disable-pip-version-check','download','--no-deps','--only-binary',':all:','--index-url',index,'--trusted-host','127.0.0.1','--cache-dir',str(cache),'--dest',str(dest),'fde-codec==2.5.1','--verbose','--verbose']
   env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME','PIP_NO_INDEX')};env.update(PIP_CONFIG_FILE=os.devnull,PIP_DISABLE_PIP_VERSION_CHECK='1')
   p=subprocess.run(command,cwd=base,env=env,capture_output=True,text=True,timeout=90)
   records.append({'id':label,'command':command,'cwd':str(base),'stdout':p.stdout,'stderr':p.stderr,'exit_code':p.returncode,'requests_this_pass':requests[before:],'cache_files_after':[str(f.relative_to(cache)) for f in cache.rglob('*') if f.is_file()],'downloaded':[f.name for f in dest.iterdir()]})
   (ROOT/'evidence/index-cache.json').write_text(json.dumps({'evidence':'Measured execution attempt','records':records,'requests':requests},indent=2))
   if p.returncode:raise RuntimeError(p.stdout+p.stderr)
  result={'evidence':'Measured execution','source':'Original synthetic wheels via a private temporary loopback Simple HTML index','records':records,'requests':requests,'observations':['Both commands use separate empty destinations and the same explicit pip cache.','Read actual request paths/cache-file sets and pip Using cached messages; no timing/speed claim is made.','trusted-host applies only to this disposable 127.0.0.1 HTTP index for the command, never global configuration.'],'limitations':['Not a public PyPI availability or TLS test. The server implements only the required Simple HTML subset.','Index revalidation and wheel-byte caching are distinct; a second request for an index page does not prove a wheel was re-downloaded.','Ephemeral URLs and cache paths are historical after cleanup.']}
  (ROOT/'evidence/index-cache.json').write_text(json.dumps(result,indent=2))
  print(json.dumps({'passes':len(records),'request_paths':[r['path'] for r in requests],'cache_files':[len(r['cache_files_after']) for r in records]},indent=2))
finally:server.shutdown();server.server_close();thread.join()
