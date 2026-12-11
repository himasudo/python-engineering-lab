"""The recorded pip resolver traces must agree with the expected selections, the teaching model and the retained sources."""
import hashlib
import json
from pathlib import Path
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server  # noqa: E402
from workbench.resolution import solve  # noqa: E402

EVIDENCE = json.loads((ROOT / 'evidence/resolver-trace.json').read_text())
RECORDS = {r['id']: r for r in EVIDENCE['records']}
RUN = {k: r for k, r in RECORDS.items() if not r.get('skipped')}
EXAMPLES = json.loads((ROOT / 'content/dependency_examples.json').read_text())
PIP26 = ROOT / 'artifacts/pip-26.2.2-py3-none-any.whl'
RETAINED26 = ROOT / 'sources/pip-26.2.2'
RETAINED24 = ROOT / 'sources/pip-24.0-debian'


def events(ident, kind):
    return [e for e in RECORDS[ident]['trace']['events'] if e['event'] == kind]


def line(root, rel, number):
    return (root / rel).read_text().splitlines()[number - 1]


class ResolverTrace(unittest.TestCase):
    def test_every_example_is_recorded_or_skipped_with_a_reason(self):
        for example in EXAMPLES['examples']:
            ident = example['id']
            with self.subTest(example=ident):
                if ident in RECORDS:
                    self.assertTrue(RECORDS[ident]['skipped'])
                    self.assertIn('pip evaluates markers for the interpreter it runs in', RECORDS[ident]['reason'])
                    self.assertNotIn('passed', RECORDS[ident])
                else:
                    self.assertIn(f'{ident}-pip24', RUN)
                    self.assertIn(f'{ident}-pip26', RUN)
        self.assertEqual([k for k, r in RECORDS.items() if r.get('skipped')], ['marker313win'])
        self.assertIn('3.12.3', EVIDENCE['version'])

    def test_runs_pass_and_match_expected_and_model(self):
        for ident, record in RUN.items():
            with self.subTest(record=ident):
                self.assertTrue(record['passed'])
                self.assertEqual(record['exit_code'], record['expected_exit'])
                self.assertEqual(record['selected'], record['expected'])
                self.assertTrue(record['agrees_with_model'])
                self.assertEqual(record['repeat'], {'exit_code': record['exit_code'], 'identical_events': True, 'identical_preferences': True})
        self.assertEqual({r['trace']['pip_version'] for r in RUN.values() if r['frontend'] == 'pip24'}, {'24.0'})
        self.assertEqual({r['trace']['pip_version'] for r in RUN.values() if r['frontend'] == 'pip26'}, {'26.2.2'})

    def test_model_view_is_reproduced_by_the_current_model(self):
        for ident, record in RUN.items():
            example = next(e for e in EXAMPLES['examples'] if e['id'] == record['example'])
            model = solve({'candidates': EXAMPLES['candidates'], 'requirements': example['requirements'],
                           'constraints': example['constraints'], 'environment': example['environment']})
            with self.subTest(record=ident):
                self.assertEqual(record['model']['selected'], model['selected'])
                self.assertEqual(record['model']['actions'], [e['action'] for e in model['log']])

    def test_summary_is_derived_from_events(self):
        for ident, record in RUN.items():
            s = record['summary']
            with self.subTest(record=ident):
                self.assertEqual(s['rounds'], len(events(ident, 'starting_round')))
                self.assertEqual(len(s['conflict_rounds']), len(events(ident, 'resolving_conflicts')))
                self.assertEqual(len(s['backjumps']), len(events(ident, 'backjump_enter')))
                self.assertEqual([p['pinned'].split('==')[0] for p in s['pins']], [e['candidate']['name'] for e in events(ident, 'pinning')])
                if record['exit_code'] == 0:
                    # pip's mapping also holds the Requires-Python pseudo-identifier and one identifier per requested extra.
                    final = {k: v for k, v in s['final_mapping'].items() if not k.startswith('<') and '[' not in k}
                    self.assertEqual(final, record['selected'])
        for ident in ('extra-pip24', 'extra-pip26'):
            self.assertEqual(RUN[ident]['summary']['final_mapping']['fde-feature[fast]'], '1.0.0')

    def test_preference_tuple_shapes(self):
        for ident, record in RUN.items():
            n = 8 if record['frontend'] == 'pip24' else 7
            for item in record['trace']['preferences']:
                tup = eval(item['returned'], {'inf': float('inf')})  # recorded repr of a tuple of bools, numbers and a str
                with self.subTest(record=ident, identifier=item['identifier']):
                    self.assertEqual(len(tup), n)
                    self.assertEqual(tup[-1], item['identifier'])

    def test_pip24_direct_field_never_discriminates(self):
        # zip() makes `candidate` a tuple, so `direct` is True whenever information exists.
        for ident, record in RUN.items():
            if record['frontend'] != 'pip24':
                continue
            for item in record['trace']['preferences']:
                tup = eval(item['returned'], {'inf': float('inf')})
                self.assertIs(tup[1], False, (ident, item))
        self.assertIn('candidate, ireqs = zip(*lookups)', line(RETAINED24, 'pip/_internal/resolution/resolvelib/provider.py', 146))
        self.assertIn('direct = candidate is not None', line(RETAINED24, 'pip/_internal/resolution/resolvelib/provider.py', 156))

    def test_order_differs_by_version(self):
        pins24 = [p['pinned'].split('==')[0] for p in RUN['backtrack-pip24']['summary']['pins']]
        pins26 = [p['pinned'].split('==')[0] for p in RUN['backtrack-pip26']['summary']['pins']]
        self.assertLess(pins24.index('fde-db'), pins24.index('fde-codec'))
        self.assertLess(pins26.index('fde-codec'), pins26.index('fde-db'))
        codec26 = eval(RUN['backtrack-pip26']['summary']['first_preference']['fde-codec']['returned'], {'inf': float('inf')})
        db26 = eval(RUN['backtrack-pip26']['summary']['first_preference']['fde-db']['returned'], {'inf': float('inf')})
        self.assertEqual((codec26[3], db26[3]), (False, True))  # not upper_bounded
        reject24 = events('backtrack-pip24', 'rejecting_candidate')[0]['information'][0]['requirement']
        reject26 = events('backtrack-pip26', 'rejecting_candidate')[0]['information'][0]['requirement']
        self.assertEqual((reject24, reject26), ('fde-codec>=4', 'Python >=99'))

    def test_conflict_backjumping_differs_by_version(self):
        s24, s26 = RUN['conflict-pip24']['summary'], RUN['conflict-pip26']['summary']
        self.assertEqual(s24['conflict_rounds'], [2])
        self.assertEqual([b['result'] for b in s24['backjumps']], [False])
        self.assertEqual(s26['conflict_rounds'], [3, 6, 10])
        self.assertEqual([(b['optimistic_ratio'], b['result']) for b in s26['backjumps']], [(0.1, False), (0.0, True), (0.0, False)])
        self.assertEqual((s26['save_state_calls'], s26['rollback_states_calls']), (1, 1))
        self.assertEqual(events('conflict-pip26', 'rollback_states')[0]['optimistic_ratio'], 0.0)
        for ident in ('conflict-pip24', 'conflict-pip26'):
            self.assertIn('ResolutionImpossible', RUN[ident]['stderr_tail'])
            self.assertIn('fde-app==2.0.0 and fde-db==2.0.0', RUN[ident]['stderr_tail'])
        self.assertIn('fde-codec', s26['promoted'])

    def test_retained_pip26_files_are_wheel_members(self):
        with zipfile.ZipFile(PIP26) as wheel:
            for rel in ('pip/_vendor/resolvelib/__init__.py', 'pip/_vendor/resolvelib/reporters.py',
                        'pip/_vendor/resolvelib/resolvers/resolution.py', 'pip/_vendor/resolvelib/resolvers/criterion.py',
                        'pip/_internal/resolution/resolvelib/provider.py', 'pip/_internal/resolution/resolvelib/reporter.py',
                        'pip/_internal/resolution/resolvelib/factory.py'):
                with self.subTest(member=rel):
                    self.assertEqual((RETAINED26 / rel).read_bytes(), wheel.read(rel))

    def test_retained_versions_and_hashes(self):
        self.assertIn('__version__ = "1.0.1"', (RETAINED24 / 'pip/_vendor/resolvelib/__init__.py').read_text())
        self.assertIn('__version__ = "1.2.1"', (RETAINED26 / 'pip/_vendor/resolvelib/__init__.py').read_text())
        meta = json.loads((RETAINED24 / 'SOURCE.json').read_text())
        for rel in ('pip/_vendor/resolvelib/__init__.py', 'pip/_vendor/resolvelib/resolvers.py', 'pip/_vendor/resolvelib/reporters.py',
                    'pip/_internal/resolution/resolvelib/provider.py', 'pip/_internal/resolution/resolvelib/reporter.py',
                    'pip/_internal/resolution/resolvelib/factory.py'):
            with self.subTest(file=rel):
                self.assertEqual(hashlib.sha256((RETAINED24 / rel).read_bytes()).hexdigest(), meta['files'][rel]['sha256'])

    def test_cited_lines(self):
        r24, r26 = 'pip/_vendor/resolvelib/resolvers.py', 'pip/_vendor/resolvelib/resolvers/resolution.py'
        self.assertIn('name = min(unsatisfied_names, key=self._get_preference)', line(RETAINED24, r24, 426))
        self.assertIn('def _backjump(self, causes):', line(RETAINED24, r24, 270))
        self.assertIn('name = min(narrowed_unstatisfied_names, key=self._get_preference)', line(RETAINED26, r26, 509))
        self.assertIn('def _rollback_states(self) -> None:', line(RETAINED26, r26, 298))
        self.assertIn('_OPTIMISTIC_BACKJUMPING_RATIO: float = 0.1', line(RETAINED26, r26, 35))
        self.assertIn('_CONFLICT_PRIORITY_THRESHOLD = 5', line(RETAINED26, 'pip/_internal/resolution/resolvelib/provider.py', 31))

    def test_walk_observations_resolve(self):
        walks = {w['id']: w for w in server.source_walks()}
        for ident in ('resolver-loop-ubuntu-pip24', 'resolver-loop-pip26'):
            for step in walks[ident]['steps']:
                with self.subTest(walk=ident, line=step['line']):
                    self.assertTrue(step['observed'])
                    for obs in step['observed']:
                        self.assertEqual(obs['provenance'], 'Measured execution, ASSISTANT_RUN (evidence/resolver-trace.json)')
                    source = (ROOT / step['source_file']).read_text().splitlines()
                    self.assertIn(step['symbol'], source[step['line'] - 1])
                    self.assertEqual(hashlib.sha256((ROOT / step['source_file']).read_bytes()).hexdigest(), step['sha256'])
        self.assertIn('resolver-trace', [e['id'] for e in server.experiment_index()])

    def test_no_container_paths(self):
        text = (ROOT / 'evidence/resolver-trace.json').read_text()
        self.assertNotIn('/home/', text)
        self.assertNotIn('/root/', text)
        self.assertNotIn('/tmp/', text)


if __name__ == '__main__':
    unittest.main()
