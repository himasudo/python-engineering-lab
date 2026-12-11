"""Field investigations link only to runs that exercise the field, and say what each link shows."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server  # noqa: E402

LABS = {l['field']: l for l in server.field_labs_with_evidence()}
CASES = {p.stem for p in (ROOT / 'evidence/workbench').glob('*.json')} - {'verification', 'build-hook-transcript'}


class FieldLabs(unittest.TestCase):
    def test_every_link_resolves(self):
        for name, lab in LABS.items():
            with self.subTest(name):
                self.assertTrue(lab['workbench_case'] is None or lab['workbench_case'] in CASES, lab['workbench_case'])
                self.assertTrue(lab['workbench_case'] or lab.get('measured'), 'neither a case nor a measured record')
                for run in lab.get('measured_runs', []):
                    self.assertNotIn('error', run)
                    self.assertIn('exit_code', run)

    def test_entry_point_fields_link_to_the_case_that_declares_them(self):
        config = json.loads((ROOT / 'evidence/workbench/entry-points.json').read_text())['configuration']
        for name, table in (('project.scripts', '[project.scripts]'), ('project.gui-scripts', '[project.gui-scripts]'),
                            ('project.entry-points', '[project.entry-points.')):
            self.assertEqual(LABS[name]['workbench_case'], 'entry-points')
            self.assertIn(table, config)

    def test_tool_tables_link_to_runs_of_the_tool(self):
        for name, tool in (('tool.pytest.ini_options', 'pytest'), ('tool.mypy', 'mypy'), ('tool.ruff', 'Ruff')):
            lab = LABS[name]
            self.assertIsNone(lab['workbench_case'])
            self.assertTrue(any(r['record'].startswith(tool) for r in lab['measured_runs']))

    def test_unchanged_specimen_links_say_so(self):
        for name in ('project.name', 'project.description', 'project.dependencies'):
            self.assertEqual(LABS[name]['workbench_case'], 'metadata-static')
            self.assertIn('not recorded', LABS[name]['case_shows'])

    def test_discovery_root_shows_both_outcomes(self):
        runs = {r['record']: r for r in LABS['tool.setuptools.packages.find.where']['measured_runs']}
        self.assertEqual(runs['build wheel']['exit_code'], 1)
        self.assertIn("'lib' does not exist", runs['build wheel']['stderr_tail'] + runs['build wheel']['stdout_tail'])
        self.assertEqual(runs['discovery-empty-root']['exit_code'], 0)

    def test_field_reference_matches_the_recorded_runs(self):
        fields = {f['name']: f for f in json.loads((ROOT / 'content/fields.json').read_text())}
        self.assertIn('only warns', fields['project.readme']['failure'])
        self.assertIn('does not exist stops the build', fields['tool.setuptools.packages.find.where']['failure'])
        self.assertNotIn('metadata-only', json.dumps(fields))

    def test_content_builder_leaves_maintained_files_alone(self):
        text = (ROOT / 'tools/build_content.py').read_text()
        for name in ('traces.json', 'failures.json'):
            self.assertNotIn(f"save('{name}'", text)


if __name__ == '__main__':
    unittest.main()
