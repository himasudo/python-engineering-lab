"""Exercise actual HTTP APIs and check rendered internal destinations, without a browser.

python tools/verify_http_review.py --output evidence/remediation/http
Writes new execution records and refuses an existing destination.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Choose a new directory to preserve previous executions')
    args.output.mkdir(parents=True)
    output = args.output.resolve()
    http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{http.server_port}'
    checks = []

    def api(route, payload=None):
        request = Request(base+route, data=None if payload is None else json.dumps(payload).encode(),
                          headers={'Content-Type':'application/json'})
        with urlopen(request, timeout=90) as response:
            raw = response.read()
            return {'status':response.status, 'data':json.loads(raw)}

    def check(name, value):
        checks.append({'check':name, 'passed':bool(value)})
        assert value, name

    try:
        names = ['chapters','sources','fields','failures','traces','references','runtime','specimen',
                 'wheels','evidence','depth','walks','experiments','workbench','dependency-examples','field-labs']
        snapshots = {name:api('/api/'+name) for name in names}
        (output/'api-snapshots.json').write_text(json.dumps(snapshots, indent=2)+'\n')
        check('16 GET APIs', all(r['status'] == 200 for r in snapshots.values()))
        rendering = subprocess.run(['node', str(ROOT/'tools/verify_render_review.mjs'),
                                    str(output/'api-snapshots.json'), str(output/'render-results.json')],
                                   capture_output=True, text=True, check=True)
        rendered = json.loads((output/'render-results.json').read_text())
        check('Node render states and internal hash destinations', not rendered['errors'] and not rendered['hashErrors'])
        files = [link for link in rendered['links'] if link.startswith('/files/')]
        for link in files:
            with urlopen(base+link, timeout=10) as response:
                check(link, response.status == 200 and bool(response.read()))
        toml = (ROOT/'specimen/pyproject.toml').read_text()
        failed = api('/api/toml', {'text':toml.replace('where = ["src"]','where = ["lib"]'), 'build':True})
        check('missing root build propagates failure', not failed['data']['ok'] and failed['data']['stages']['build'] == 'failed')
        parsed = api('/api/toml', {'text':'[project', 'build':True})
        check('parse failure stops later stages', parsed['data']['stages'] == {'parse':'failed','checks':'not-run','discovery':'not-run','build':'not-run'})
        native = {'candidates':[{'name':'probe','version':'1','wheel_tags':['cp312-cp312-linux_x86_64']}],
                  'requirements':['probe==1'], 'supported_tags':['cp312-cp312-linux_x86_64']}
        accepted = api('/api/resolve', native)
        rejected = api('/api/resolve', {**native,'supported_tags':['py3-none-any']})
        check('resolver accepts and rejects explicit native target tags', bool(accepted['data']['selected']) and rejected['data']['selected'] is None)
        edited = toml.replace('name = "trace-probe-lab"','name = "http-review-probe"')
        job = api('/api/workbench', {'case':'metadata-static','text':edited})
        check('HTTP build launches asynchronously', job['status'] == 202)
        deadline = time.monotonic()+120
        while time.monotonic() < deadline:
            result = api('/api/jobs/'+job['data']['id'])
            if result['data']['status'] in ('finished','failed'):
                break
            time.sleep(.1)
        check('HTTP edited build completes with correct distribution identity',
              result['data']['status'] == 'finished' and all(c['exit_code']==0 for c in result['data']['result']['commands'])
              and 'Name: http-review-probe' in result['data']['result']['installed_metadata']['METADATA'])
        (output/'post-results.json').write_text(json.dumps({'missing-root':failed,'parse':parsed,
            'native-accepted':accepted,'native-rejected':rejected,'edited-build':result}, indent=2)+'\n')
        report = {'observer':'ASSISTANT_RUN','captured_utc':datetime.now(timezone.utc).isoformat(),
                  'checks':checks,'rendered_states':rendered['count'],'retained_file_requests':len(files),
                  'all_passed':all(c['passed'] for c in checks),
                  'limitation':'HTTP and Node function/handler inspection. No browser, visual layout, keyboard or assistive-technology verification.'}
        (output/'verification.json').write_text(json.dumps(report, indent=2)+'\n')
        print(json.dumps({k:v for k,v in report.items() if k!='checks'}, indent=2))
    finally:
        http.shutdown();http.server_close();thread.join()


if __name__ == '__main__':
    main()
