"""Rerun fixed cases without overwriting their inherited captures.

Usage: python tools/verify_workbench_review.py --output evidence/remediation/workbench
Checks every inherited phase outcome plus the new environment and native-loader phases.
Raw commands, outputs and artifacts are retained alongside the comparison.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from workbench.runner import CASES, build_case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Choose a new directory to preserve previous executions')
    args.output.mkdir(parents=True)
    checks = []
    for case in CASES:
        result = build_case(case)
        (args.output / (case+'.json')).write_text(json.dumps(result, indent=2)+'\n')
        prior = json.loads((ROOT/'evidence/workbench'/f'{case}.json').read_text())
        codes = result.get('phase_exit_codes', {})
        same = all(codes.get(phase) == value for phase, value in prior['phase_exit_codes'].items())
        checks.append({'case': case, 'inherited_outcomes_match': same,
                       'created_environment': codes.get('create disposable environment') == 0,
                       'status': result.get('status'), 'phase_exit_codes': codes})
        if case == 'native-extension':
            checks[-1]['missing_init_symbol_observed'] = (
                codes.get('native wrong initialization symbol (expected failure)') == 1
                and 'PyInit__wrong_name' in result['commands'][-1]['stderr'])
        print(case, checks[-1], flush=True)
    report = {'observer':'ASSISTANT_RUN', 'captured_utc':datetime.now(timezone.utc).isoformat(),
              'meaning':'New execution; inherited capture phase outcomes compared individually, not a claim of full semantic equivalence.',
              'cases':len(checks), 'checks':checks,
              'all_passed':all(c['inherited_outcomes_match'] and c['created_environment']
                               and c.get('missing_init_symbol_observed', True) for c in checks)}
    (args.output/'verification.json').write_text(json.dumps(report, indent=2)+'\n')
    return 0 if report['all_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
