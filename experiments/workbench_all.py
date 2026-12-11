"""Capture all controlled packaging cases and assert their intended boundaries."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
from pathlib import Path
from workbench.runner import CASES,build_case
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/workbench';OUT.mkdir(parents=True,exist_ok=True)

def capture(name):
    result=build_case(name,retain_artifacts=True);(OUT/f'{name}.json').write_text(json.dumps(result,indent=2));return name,result

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--refresh',action='store_true');args=parser.parse_args()
    results={}
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(capture,name) for name in CASES if args.refresh or not (OUT/f'{name}.json').exists()]
        for f in as_completed(futures):
            name,r=f.result();results[name]=r;print(name,r.get('phase_exit_codes'),flush=True)
    for name in CASES:
        if name not in results:results[name]=json.loads((OUT/f'{name}.json').read_text())
    checks=[]
    def check(label,value):
        checks.append({'check':label,'passed':bool(value)})
    for name in ('metadata-static','dynamic-version','backend-path','remapped-package-dir','namespace-package','package-data','hook-editable','native-extension','dev-extra','build-hook-transcript'):
        r=results[name];codes=r.get('phase_exit_codes',{})
        check(name+' builds and imports',codes.get('build wheel',codes.get('build/install editable'))==0 and (codes.get('import/application probe',codes.get('existing source edit and new module visibility'))==0))
    for name in ('backend-missing','requirement-impossible','static-dynamic-conflict','python-incompatible'):
        codes=results[name].get('phase_exit_codes',{});check(name+' deliberate failure observed',any(x!=0 for x in codes.values()))
    check('excluded resource fails only after build/install',results['exclude-data']['phase_exit_codes'].get('build wheel')==0 and results['exclude-data']['phase_exit_codes'].get('import/application probe')!=0)
    check('excluded subpackage not importable',results['include-exclude']['phase_exit_codes'].get('build wheel')==0 and results['include-exclude']['phase_exit_codes'].get('import/application probe')!=0)
    check('strict editable existing source updates but new module remains hidden',results['strict-editable']['phase_exit_codes'].get('build/install editable')==0 and results['strict-editable']['phase_exit_codes'].get('existing source edit and new module visibility')!=0 and '23' in results['strict-editable']['commands'][-1]['stdout'])
    check('uninstall respects untracked file',results['uninstall']['observations'][0].get('untracked_file_retained') and results['uninstall']['phase_exit_codes'].get('uninstall using records')==0)
    check('hook transcript captured real backend inputs',len(results['build-hook-transcript']['hooks'])>=5)
    for name,r in results.items():check(name+' exact target identity captured',r.get('target_identity',{}).get('versions',{}).get('pip') is not None)
    for name in ('local-install','local-dev-install'):check(name+' exact local source install succeeds',results[name]['phase_exit_codes'].get('install local project')==0)
    flat=results['flat-src']['phase_exit_codes'];check('flat/src location distinction',flat.get('src checkout before install')!=0 and flat.get('flat checkout before install')==0 and flat.get('outside both checkouts before install')!=0 and flat.get('import/application probe')==0)
    ep=results['entry-points'];check('console/GUI/plugin groups generated','[gui_scripts]' in ep['installed_metadata']['entry_points.txt'] and '[lab.inspectors]' in ep['installed_metadata']['entry_points.txt']);check('installed wrapper bytes retained',ep['generated_wrapper']['text'].startswith('#!'))
    hooks=results['dynamic-build-dependency']['hooks'];check('hook adds backend-only requirement',any(h['hook']=='get_requires_for_build_wheel' and 'lab-dev-sentinel==1.0' in h.get('returned',[]) for h in hooks) and any(h.get('build_sentinel_version')=='1.0' for h in hooks) and 'Requires-Dist: lab-dev-sentinel' not in results['dynamic-build-dependency']['installed_metadata']['METADATA'])
    check('missing readme actual backend warning is nonfatal',results['readme-missing']['phase_exit_codes'].get('build wheel')==0 and any('MISSING.md' in c['stderr'] for c in results['readme-missing']['commands']))
    report={'cases':len(results),'checks':checks,'all_passed':all(c['passed'] for c in checks),'evidence':'Measured execution with explicit expected-failure invariants'}
    (OUT/'verification.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
    if not report['all_passed']:raise SystemExit(1)
