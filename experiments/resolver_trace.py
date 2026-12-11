"""Record what pip's resolver does on the lab's dependency examples (Measured execution, ASSISTANT_RUN).

For each controlled example in content/dependency_examples.json that runs on this host, the
script runs `pip install --dry-run --ignore-installed --report` against the offline fixture
wheelhouse with Ubuntu's pip 24.0 (resolvelib 1.0.1, inside a venv) and with pip 26.2.2
(resolvelib 1.2.1, imported from its wheel file). A driver records:

- every reporter callback resolvelib makes (starting_round, adding_requirement, pinning,
  rejecting_candidate, resolving_conflicts, ending_round, ending), with requirement strings,
  parent candidates and the pinned mapping at the end of each round;
- every call of PipProvider.get_preference, with the identifier and the tuple pip returned;
- every call of PipProvider.narrow_requirement_selection (pip 26 only), with what it kept;
- every backjump: the state stack (one pinned mapping per state) on entry and exit, the
  optimistic backjumping ratio, and the save_state and rollback_states calls (resolvelib 1.2.1);
- the installation report pip wrote.

Each pip run is repeated once with the same arguments, and the record says whether the
second run produced the same event sequence and preference tuples.

It then runs the lab's transparent teaching search (workbench/resolution.py) on the same
example and records both selections side by side. Nothing is installed: --dry-run never
writes to the venv. The wrappers call the original methods and change nothing.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from workbench.resolution import solve  # noqa: E402

WHEELHOUSE = ROOT / 'artifacts/dependency-lab/wheelhouse'
PIP26 = ROOT / 'artifacts/pip-26.2.2-py3-none-any.whl'
EXAMPLES = json.loads((ROOT / 'content/dependency_examples.json').read_text())

DRIVER = r'''
import json, sys
pip_path, out_path, pip_args = sys.argv[1], sys.argv[2], sys.argv[3:]
if pip_path:
    sys.path.insert(0, pip_path)
from pip._internal.resolution.resolvelib import resolver as _resolver, provider as _provider
from pip._internal.resolution.resolvelib.reporter import PipReporter
import pip
log = {'pip_version': pip.__version__, 'events': [], 'preferences': []}
ev = log['events'].append

def cand(c):
    return None if c is None else {'name': c.name, 'version': str(c.version)}

def info(items):
    out = []
    for i in items or ():
        out.append({'requirement': i.requirement.format_for_error(), 'parent': cand(i.parent)})
    return out

def mapping(state):
    return {k: str(v.version) for k, v in state.mapping.items()}

class Recording(PipReporter):
    def starting(self):
        ev({'event': 'starting'}); return super().starting()
    def starting_round(self, index):
        ev({'event': 'starting_round', 'index': index}); return super().starting_round(index)
    def ending_round(self, index, state):
        ev({'event': 'ending_round', 'index': index, 'mapping': mapping(state)}); return super().ending_round(index, state)
    def ending(self, state):
        ev({'event': 'ending', 'mapping': mapping(state)}); return super().ending(state)
    def adding_requirement(self, requirement, parent):
        ev({'event': 'adding_requirement', 'requirement': requirement.format_for_error(), 'parent': cand(parent)})
        return super().adding_requirement(requirement, parent)
    def resolving_conflicts(self, causes):
        ev({'event': 'resolving_conflicts', 'causes': info(causes)}); return super().resolving_conflicts(causes)
    def rejecting_candidate(self, criterion, candidate):
        ev({'event': 'rejecting_candidate', 'candidate': cand(candidate), 'information': info(criterion.information)})
        return super().rejecting_candidate(criterion, candidate)
    def pinning(self, candidate):
        ev({'event': 'pinning', 'candidate': cand(candidate)}); return super().pinning(candidate)

_resolver.PipReporter = Recording
original = _provider.PipProvider.get_preference
def get_preference(self, *args, **kwargs):
    result = original(self, *args, **kwargs)
    identifier = kwargs.get('identifier', args[0] if args else None)
    resolutions = kwargs.get('resolutions', args[1] if len(args) > 1 else {})
    log['preferences'].append({'identifier': identifier, 'pinned': sorted(resolutions), 'returned': repr(result)})
    return result
_provider.PipProvider.get_preference = get_preference

if hasattr(_provider.PipProvider, 'narrow_requirement_selection'):
    original_narrow = _provider.PipProvider.narrow_requirement_selection
    def narrow_requirement_selection(self, identifiers, resolutions, candidates, information, backtrack_causes):
        identifiers = list(identifiers)
        result = list(original_narrow(self, identifiers, resolutions, candidates, information, backtrack_causes))
        ev({'event': 'narrow_requirement_selection', 'identifiers': identifiers, 'returned': result,
            'backtrack_causes': info(backtrack_causes),
            'conflict_counts': dict(getattr(self, '_conflict_counts', {})),
            'conflict_promoted': sorted(getattr(self, '_conflict_promoted', ()))})
        return result
    _provider.PipProvider.narrow_requirement_selection = narrow_requirement_selection

try:
    from pip._vendor.resolvelib.resolvers.resolution import Resolution
except ImportError:
    from pip._vendor.resolvelib.resolvers import Resolution
log['resolution_class'] = Resolution.__module__ + '.' + Resolution.__qualname__

def stack(self):
    return [mapping(s) for s in self._states]

original_backjump = Resolution._backjump
def _backjump(self, causes):
    ev({'event': 'backjump_enter', 'stack': stack(self),
        'optimistic_ratio': getattr(self, '_optimistic_backjumping_ratio', None),
        'saved_states': None if not hasattr(self, '_save_states') else self._save_states is not None})
    try:
        result = original_backjump(self, causes)
    except BaseException as e:
        ev({'event': 'backjump_exit', 'raised': type(e).__name__, 'stack': stack(self)})
        raise
    ev({'event': 'backjump_exit', 'returned': result, 'stack': stack(self)})
    return result
Resolution._backjump = _backjump

for _name in ('_save_state', '_rollback_states'):
    if hasattr(Resolution, _name):
        def _wrap(original, label):
            def wrapper(self):
                original(self)
                ev({'event': label, 'stack': stack(self),
                    'optimistic_ratio': self._optimistic_backjumping_ratio})
            return wrapper
        setattr(Resolution, _name, _wrap(getattr(Resolution, _name), _name.lstrip('_')))

from pip._internal.cli.main import main
try:
    code = main(pip_args)
finally:
    with open(out_path, 'w') as f:
        json.dump(log, f, indent=2)
sys.exit(code)
'''


def run(argv, cwd, home):
    env = {k: v for k, v in os.environ.items() if not k.startswith(('PYTHON', 'PIP_'))}
    env.update(HOME=str(home), PIP_NO_CACHE_DIR='1', PIP_DISABLE_PIP_VERSION_CHECK='1')
    return subprocess.run([str(a) for a in argv], cwd=cwd, env=env, capture_output=True, text=True, timeout=600)


def scrub(text: str, tmp: str) -> str:
    return text.replace(str(ROOT), '<lab>').replace(tmp, '<tmp>')


def tail(text: str, lines: int = 30) -> str:
    return '\n'.join(text.splitlines()[-lines:])


def selected_from_report(report: dict) -> dict:
    return {item['metadata']['name']: item['metadata']['version'] for item in report.get('install', [])}


def summarise(trace: dict) -> dict:
    """Derived only from the recorded events, so every value can be checked against the trace."""
    events = trace.get('events', [])
    current = None
    conflict_rounds, pins, backjumps = [], [], []
    for event in events:
        kind = event['event']
        if kind == 'starting_round':
            current = event['index']
        elif kind == 'pinning':
            pins.append({'round': current, 'pinned': f"{event['candidate']['name']}=={event['candidate']['version']}"})
        elif kind == 'resolving_conflicts':
            conflict_rounds.append(current)
        elif kind == 'backjump_enter':
            backjumps.append({'round': current, 'states_before': len(event['stack']), 'optimistic_ratio': event['optimistic_ratio']})
        elif kind == 'backjump_exit':
            backjumps[-1].update(states_after=len(event['stack']), result=event.get('returned', event.get('raised')))
    first_preference = {}
    for item in trace.get('preferences', []):
        first_preference.setdefault(item['identifier'], {'pinned': item['pinned'], 'returned': item['returned']})
    return {
        'rounds': sum(1 for e in events if e['event'] == 'starting_round'),
        'pins': pins,
        'conflict_rounds': conflict_rounds,
        'backjumps': backjumps,
        'save_state_calls': sum(1 for e in events if e['event'] == 'save_state'),
        'rollback_states_calls': sum(1 for e in events if e['event'] == 'rollback_states'),
        'narrowed': [e['returned'] for e in events if e['event'] == 'narrow_requirement_selection' and e['returned'] != e['identifiers']],
        'promoted': sorted({n for e in events if e['event'] == 'narrow_requirement_selection' for n in e['conflict_promoted']}),
        'first_preference': first_preference,
        'final_mapping': next((e['mapping'] for e in events if e['event'] == 'ending'), None),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--python', default='/usr/bin/python3.12')
    parser.add_argument('--output', default='evidence/resolver-trace.json')
    args = parser.parse_args()
    records = []
    with tempfile.TemporaryDirectory(prefix='lab-resolver-') as tmp_name:
        tmp = Path(tmp_name)
        home = tmp / 'home'
        home.mkdir()
        venv = tmp / 'venv'
        made = run([args.python, '-m', 'venv', venv], tmp, home)
        if made.returncode:
            raise SystemExit(made.stderr)
        vpy = venv / 'bin/python'
        target = subprocess.run([vpy, '-c', 'import json,platform,sys;print(json.dumps({"python_full_version":platform.python_version(),"sys_platform":sys.platform,"implementation_name":sys.implementation.name}))'],
                                capture_output=True, text=True, check=True)
        host = json.loads(target.stdout)
        for example in EXAMPLES['examples']:
            env = example['environment']
            runs_here = all(host.get(k, v) == v for k, v in env.items() if k in host) and env.get('python_version') == host['python_full_version'].rsplit('.', 1)[0]
            model = solve({'candidates': EXAMPLES['candidates'], 'requirements': example['requirements'],
                           'constraints': example['constraints'], 'environment': env})
            model_view = {'selected': model['selected'], 'decisions': len(model['log']), 'visits': model['visits'],
                          'actions': [e['action'] for e in model['log']]}
            if not runs_here:
                records.append({'id': example['id'], 'skipped': True,
                                'reason': 'The example targets ' + json.dumps(env) + '; pip evaluates markers for the interpreter it runs in, and this host is ' + json.dumps(host) + '.',
                                'model': model_view, 'expected': example['expected']})
                continue
            constraints = tmp / f"{example['id']}-constraints.txt"
            constraints.write_text(''.join(c + '\n' for c in example['constraints']))
            for label, pip_path in (('pip24', ''), ('pip26', str(PIP26))):
                out = tmp / f"{example['id']}-{label}.json"
                report = tmp / f"{example['id']}-{label}-report.json"
                pip_args = ['install', '--dry-run', '--ignore-installed', '--no-index', '--find-links', str(WHEELHOUSE),
                            '--report', str(report), '--quiet', '-c', str(constraints), *example['requirements']]
                p = run([vpy, '-I', '-c', DRIVER, pip_path, out, *pip_args], tmp, home)
                trace = json.loads(out.read_text()) if out.exists() else {}
                # Second identical run: does the same input give the same event sequence?
                again = tmp / f"{example['id']}-{label}-again.json"
                p2 = run([vpy, '-I', '-c', DRIVER, pip_path, again, *[str(report) + '.again' if a == str(report) else a for a in pip_args]], tmp, home)
                trace2 = json.loads(again.read_text()) if again.exists() else {}
                repeat = {'exit_code': p2.returncode, 'identical_events': trace2.get('events') == trace.get('events'),
                          'identical_preferences': trace2.get('preferences') == trace.get('preferences')}
                rep = json.loads(report.read_text()) if report.exists() else None
                selected = selected_from_report(rep) if rep else None
                expected_exit = 0 if example['expected'] else 1
                records.append(json.loads(scrub(json.dumps({
                    'id': f"{example['id']}-{label}", 'example': example['id'], 'frontend': label,
                    'command': ['<venv>/bin/python', '-I', '-c', '<DRIVER in experiments/resolver_trace.py>', 'pip' if not pip_path else lab_rel(pip_path), '<out>', *pip_args],
                    'exit_code': p.returncode, 'expected_exit': expected_exit,
                    'selected': selected, 'expected': example['expected'], 'model': model_view,
                    'agrees_with_model': selected == model['selected'],
                    'passed': (p.returncode == expected_exit and selected == example['expected'] and bool(trace.get('events'))
                               and repeat['exit_code'] == p.returncode and repeat['identical_events'] and repeat['identical_preferences']),
                    'summary': summarise(trace),
                    'repeat': repeat,
                    'stdout_tail': tail(p.stdout), 'stderr_tail': tail(p.stderr), 'trace': trace,
                    'report_environment': (rep or {}).get('environment'),
                    'evidence': 'Measured execution, ASSISTANT_RUN',
                }), tmp_name)))
                print(example['id'], label, p.returncode, selected, len(trace.get('events', [])))
    identity = subprocess.run([args.python, '-I', '-c', 'import sys; print(sys.version)'], capture_output=True, text=True).stdout.strip()
    result = {
        'schema': 1, 'captured_utc': _dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'interpreter': args.python, 'version': identity,
        'limits': ['--dry-run resolves and reports without installing; download and install phases are not exercised.',
                   'The wheelhouse is the lab\'s synthetic offline catalog; no index is contacted.',
                   'pip 26.2.2 is imported from its wheel file inside the same venv as pip 24.0; pip 24.0 is the venv\'s own pip.',
                   'Wrappers call the original reporter and provider methods; they record and change nothing.',
                   'Examples whose marker environment differs from this host are not run with pip; pip evaluates markers for the running interpreter.'],
        'records': records,
    }
    (ROOT / args.output).write_text(json.dumps(result, indent=2) + '\n')


def lab_rel(path: str) -> str:
    return path.replace(str(ROOT), '<lab>')


if __name__ == '__main__':
    main()
