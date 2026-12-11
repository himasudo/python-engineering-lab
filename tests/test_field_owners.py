"""evidence/field-owners.json: which schema setuptools 84.2.1 checks each pyproject field against (E23, E24)."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOC = json.loads((ROOT / 'evidence/field-owners.json').read_text())
RECORDS = {r['id']: r for r in DOC['records']}
LABS = json.loads((ROOT / 'content/field_labs.json').read_text())
PYPROJECT = 'https://packaging.python.org/en/latest/specifications/pyproject-toml/'
WHOLE_FILE = 'https://packaging.python.org/en/latest/specifications/declaring-build-dependencies/'
SETUPTOOLS = 'https://setuptools.pypa.io/en/latest/userguide/pyproject_config.html'


class FieldOwners(unittest.TestCase):
    def obs(self, ident):
        r = RECORDS[ident]
        self.assertEqual(r['exit_code'], 0, ident)
        return r['observations']

    def test_one_record_per_field_lab_and_every_lab_links_it(self):
        self.assertEqual({'owner-' + l['field'] for l in LABS}, {i for i in RECORDS if i.startswith('owner-')})
        for l in LABS:
            self.assertIn({'file': 'evidence/field-owners.json', 'record': 'owner-' + l['field']}, l['measured'])

    def test_each_table_is_checked_against_its_own_schema(self):
        for l in LABS:
            f, o = l['field'], self.obs('owner-' + l['field'])
            if f.startswith('project.'):
                want = PYPROJECT
            elif f.startswith('tool.setuptools'):
                want = SETUPTOOLS
            elif f.startswith('build-system.') or f == 'dependency-groups':
                want = WHOLE_FILE
            else:
                self.assertEqual(o['result'], 'accepted', f)
                continue
            self.assertEqual((o['result'], o['schema_url']), ('rejected', want), f)
            # The message names the field or, for packages.find.*, the enclosing `packages` key, which
            # accepts either a list or a find directive and so reports the alternative it could not match.
            parts = f.split('.')
            self.assertTrue(any('data.' + '.'.join(parts[:n]) in o['message'] for n in range(len(parts), 0, -1)), (f, o['message']))

    def test_unknown_keys_closed_standard_tables_open_tool_tables(self):
        self.assertIn("must not contain {'not-a-field'}", self.obs('unknown-key-project')['message'])
        self.assertIn("must not contain {'not-a-field'}", self.obs('unknown-key-tool-setuptools')['message'])
        self.assertEqual(self.obs('unknown-key-tool-pytest')['result'], 'accepted')

    def test_provenance_and_redaction(self):
        text = (ROOT / 'evidence/field-owners.json').read_text()
        self.assertNotIn('/home/', text)
        self.assertNotIn('/root/', text)
        self.assertEqual(DOC['evidence'], 'Measured execution, ASSISTANT_RUN')
        for r in DOC['records']:
            self.assertEqual(r['command'][:2], ['/usr/bin/python3.12', '-I'])


if __name__ == '__main__':
    unittest.main()
