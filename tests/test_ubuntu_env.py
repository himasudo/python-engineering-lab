"""Checks on evidence/ubuntu-env.json, on the retained Ubuntu and Debian-pip sources it cites,
and on imports section 15, which reports it.

The first class reads retained evidence only (STATIC). The second runs the experiment's cheapest
probes live when /usr/bin/python3.12 is Ubuntu's build, and is skipped otherwise or when
LAB_SKIP_LIVE=1.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = json.loads((ROOT / 'evidence/ubuntu-env.json').read_text())
RECORDS = {r['id']: r for r in EVIDENCE['records']}
UBUNTU = ROOT / 'sources/ubuntu-python3.12-3.12.3-1ubuntu0.18'
PIP = ROOT / 'sources/pip-24.0-debian'
SECTION = (ROOT / 'content/deep_imports_env.md').read_text().split('## 15. ')[1].split('\n## 16. ')[0]


def line(path: Path, number: int) -> str:
    return path.read_text().splitlines()[number - 1]


class RetainedUbuntuEvidence(unittest.TestCase):
    def test_every_record_passed_or_was_skipped_with_reason(self):
        self.assertGreaterEqual(len(RECORDS), 29)
        for rid, r in RECORDS.items():
            with self.subTest(rid):
                self.assertTrue(r.get('passed') is True or r.get('skipped') or r['id'] in ('installed-equals-patched', 'sys-path0'))

    def test_interpreter_is_ubuntu_build_and_files_match_retained_copies(self):
        r = RECORDS['installed-equals-patched']
        self.assertTrue(all(f['equal'] for f in r['files'].values()), r['files'])
        self.assertTrue(r['packages']['python3.12'].startswith('3.12.3-1ubuntu'))
        self.assertFalse(r['bundled_wheels_dir_exists'])
        for f in r['files']:
            self.assertEqual(hashlib.sha256((UBUNTU / 'patched/Lib' / f).read_bytes()).hexdigest(), r['files'][f]['retained_sha256'])

    def test_site_and_scheme_results(self):
        system = RECORDS['system-paths']['data']
        self.assertEqual(system['getsitepackages'], ['/usr/local/lib/python3.12/dist-packages', '/usr/lib/python3/dist-packages', '/usr/lib/python3.12/dist-packages'])
        self.assertEqual(system['default_scheme'], 'posix_local')
        self.assertEqual(system['paths']['purelib'], '/usr/local/lib/python3.12/dist-packages')
        self.assertNotIn('/usr/lib/python3.12/site-packages', system['sys_path'])
        self.assertEqual(system['posix_prefix_purelib'], '/usr/lib/python3.12/site-packages')
        self.assertEqual(RECORDS['system-paths-deb-layout']['data']['default_scheme'], 'deb_system')
        self.assertEqual(RECORDS['system-paths-deb-layout']['data']['paths']['purelib'], '/usr/lib/python3/dist-packages')
        venv = RECORDS['venv-paths']['data']
        self.assertEqual(venv['default_scheme'], 'venv')
        self.assertEqual(len(venv['getsitepackages']), 4)
        self.assertTrue(venv['sys_path'][-1].endswith('/lib/python3.12/site-packages'))
        ssp = RECORDS['venv-system-site-path']['data']
        self.assertEqual(len(ssp['getsitepackages']), 8)
        self.assertEqual(ssp['sys_path'][-2:], ['/usr/local/lib/python3.12/dist-packages', '/usr/lib/python3/dist-packages'])
        self.assertTrue(ssp['sys_path'][-3].endswith('/system-site/lib/python3.12/site-packages'))

    def test_pep668_block_and_exemptions(self):
        for rid in ('pep668-blocked', 'pep668-uninstall'):
            self.assertEqual(RECORDS[rid]['exit_code'], 1)
            self.assertIn('externally-managed-environment', RECORDS[rid]['stderr'])
        for rid in ('pep668-report-exemption', 'pep668-target-exemption', 'pep668-override-flag', 'pep668-override-env', 'venv-pip-not-blocked'):
            self.assertEqual(RECORDS[rid]['exit_code'], 0, rid)
            self.assertIn('Would install setuptools', RECORDS[rid]['stdout'], rid)
            self.assertIn('--dry-run', RECORDS[rid]['command'], rid)
        self.assertIn('pip 24.0 from /usr/lib/python3/dist-packages/pip', RECORDS['pip-version']['stdout'])

    def test_ensurepip_and_venv_seed(self):
        r = RECORDS['ensurepip-system']
        self.assertEqual(r['exit_code'], 1)
        self.assertIn('ensurepip is disabled in Debian/Ubuntu for the system python', r['stdout'])
        self.assertFalse(r['root_created'])
        seed = RECORDS['venv-ensurepip-source']['data']['pip']
        self.assertEqual(seed['wheel_path'], '/usr/share/python-wheels/pip-24.0-py3-none-any.whl')
        self.assertIsNone(seed['wheel_name'])
        self.assertIn('lib64 -> lib', RECORDS['venv-with-pip']['tree'])
        self.assertIn('pip-24.0.dist-info', RECORDS['venv-with-pip']['installed'])

    def test_activate_quoting(self):
        patched = RECORDS['activate-patched-source']
        self.assertFalse(patched['marker_created'])
        self.assertIn('$(touch PWNED)', patched['stdout'])
        upstream = RECORDS['activate-upstream-source']
        self.assertTrue(upstream['marker_created'])
        self.assertNotIn('$(touch PWNED)', upstream['stdout'])
        self.assertTrue(any("VIRTUAL_ENV='" in x for x in RECORDS['activate-patched']['activate_lines']))
        self.assertTrue(any('VIRTUAL_ENV="' in x for x in upstream['activate_lines']))

    def test_sys_path0(self):
        launches = RECORDS['sys-path0']['launches']
        self.assertEqual(launches['script']['result']['path0'], str(Path(launches['script']['command'][1]).parent))
        self.assertEqual(launches['c']['result']['path0'], '')
        self.assertEqual(launches['stdin']['result']['path0'], '')
        self.assertEqual(launches['m']['result']['path0'], launches['m']['cwd'])
        for k in ('script-P', 'c-P', 'script-I'):
            self.assertEqual(launches[k]['result']['path0'], '/usr/lib/python312.zip', k)
        self.assertEqual(launches['script-I']['result']['isolated'], 1)
        self.assertEqual(launches['m-P']['exit_code'], 1)
        self.assertIn('No module named show', launches['m-P']['stderr'])

    def test_importer_cache_pyc_and_uninstall(self):
        entries = {e['entry']: e for e in RECORDS['system-path-entries']['data']}
        self.assertIsNone(entries['/usr/lib/python312.zip']['cache'])
        self.assertFalse(entries['/usr/lib/python312.zip']['exists'])
        self.assertEqual(entries['/usr/lib/python3.12']['cache'], 'FileFinder')
        if not RECORDS['pyc-unwritable'].get('skipped'):
            self.assertFalse(RECORDS['pyc-unwritable']['pycache_exists_after'])
            self.assertEqual(RECORDS['pyc-writable-root']['pycache_after'], ['leaf.cpython-312.pyc'])
        rows = RECORDS['system-dist-info']['data']
        self.assertTrue(rows)
        self.assertTrue(all(not r['has_RECORD'] and r['files_is_None'] for r in rows))
        self.assertTrue(all(r['INSTALLER'] == 'debian' for r in rows if r['kind'] == 'dist-info'))
        nr = RECORDS['uninstall-no-record']
        self.assertIn('RECORD file not found. Hint: The package was installed by debian.', nr['stderr'])
        self.assertTrue(nr['module_still_present'])
        out = RECORDS['uninstall-outside-env']
        self.assertEqual(out['exit_code'], 0)
        self.assertIn('outside environment', out['stdout'] + out['stderr'])


class SectionCitesWhatItClaims(unittest.TestCase):
    """Every source line the section cites holds the code it describes."""

    def test_patched_source_lines(self):
        lib = UBUNTU / 'patched/Lib'
        self.assertIn('is_virtual_environment', line(lib / 'site.py', 375))
        self.assertIn('if is_virtual_environment:', line(lib / 'site.py', 387))
        self.assertIn("'deb_system': {", line(lib / 'sysconfig.py', 40))
        self.assertIn("'posix_local': {", line(lib / 'sysconfig.py', 52))
        self.assertIn('def _get_preferred_schemes', line(lib / 'sysconfig.py', 308))
        self.assertIn("return 'venv'", line(lib / 'sysconfig.py', 342))
        self.assertIn('def _ensurepip_is_disabled_in_debian_for_system', line(lib / 'ensurepip/__init__.py', 10))
        self.assertIn('_ensurepip_is_disabled_in_debian_for_system()', line(lib / 'ensurepip/__init__.py', 178))
        self.assertIn('def _get_packages', line(lib / 'ensurepip/__init__.py', 87))
        self.assertIn('def _setup_pip', line(lib / 'venv/__init__.py', 358))
        self.assertIn('def replace_variables', line(lib / 'venv/__init__.py', 406))
        self.assertIn('export VIRTUAL_ENV=__VENV_DIR__', line(lib / 'venv/scripts/common/activate', 45))
        self.assertIn('def set_data(self, path, data, *, _mode=0o666)', line(lib / 'importlib/_bootstrap_external.py', 1212))
        self.assertIn('def invalidate_caches', line(lib / 'importlib/_bootstrap_external.py', 1439))
        self.assertIn('del sys.path_importer_cache[name]', line(lib / 'importlib/_bootstrap_external.py', 1446))

    def test_debian_pip_lines_and_hashes(self):
        src = json.loads((PIP / 'SOURCE.json').read_text())
        for rel, meta in src['files'].items():
            self.assertEqual(hashlib.sha256((PIP / rel).read_bytes()).hexdigest(), meta['sha256'], rel)
        i = PIP / 'pip/_internal'
        self.assertIn('installing_into_current_environment = (', line(i / 'commands/install.py', 275))
        self.assertIn('check_externally_managed()', line(i / 'commands/install.py', 285))
        self.assertIn('check_externally_managed()', line(i / 'commands/uninstall.py', 98))
        self.assertIn('def check_externally_managed', line(i / 'utils/misc.py', 639))
        self.assertIn('sys.prefix != getattr(sys, "base_prefix", sys.prefix)', line(i / 'utils/virtualenv.py', 19))
        self.assertIn('RECORD file not found', line(i / 'req/req_uninstall.py', 74))
        self.assertIn('outside environment', line(i / 'req/req_uninstall.py', 447))

    def test_section_names_existing_records_and_labels_mint_unverified(self):
        for rid in set(re.findall(r'`([a-z0-9]+(?:-[a-z0-9]+)+)` record', SECTION)) | set(re.findall(r'\| `([a-z0-9-]+)` \|\s*$', SECTION, re.M)):
            self.assertIn(rid, RECORDS, rid)
        self.assertIn('| Unverified |', SECTION)
        self.assertIn('Linux Mint', SECTION)
        self.assertIn('evidence/ubuntu-env.json', SECTION)

    def test_walk_steps_carry_current_ubuntu_lines(self):
        p = subprocess.run(['python3', str(ROOT / 'tools/ubuntu_walk_lines.py'), '--check'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout)
        walks = json.loads((ROOT / 'content/import_walks.json').read_text())
        steps = {(w['id'], s['line']): s for w in walks for s in w['steps']}
        install = steps[('venv-builder-and-prefixes', 405)]['ubuntu']
        self.assertEqual((install['line'], install['definition_unchanged']), (454, False))
        main = steps[('site-pth-processing', 592)]['ubuntu']
        self.assertEqual((main['line'], main['definition_unchanged']), (611, True))
        for s in steps.values():
            if 'ubuntu' in s and s['ubuntu']['line']:
                text = (ROOT / s['ubuntu']['file']).read_text().splitlines()[s['ubuntu']['line'] - 1]
                self.assertEqual(text, (ROOT / 'sources/cpython-3.12.3' / s['path']).read_text().splitlines()[s['line'] - 1])

    def test_server_lists_collection(self):
        import sys
        sys.path.insert(0, str(ROOT))
        import server
        names = [e['id'] if isinstance(e, dict) else e[0] for e in server.experiment_index()] if hasattr(server, 'experiment_index') else []
        self.assertIn('ubuntu-env', json.dumps(names))


@unittest.skipIf(os.environ.get('LAB_SKIP_LIVE') == '1', 'LAB_SKIP_LIVE=1')
@unittest.skipUnless(Path('/usr/bin/python3.12').exists() and shutil.which('dpkg-query'), 'needs Ubuntu/Debian /usr/bin/python3.12')
class LiveUbuntuChecks(unittest.TestCase):
    """Runs on the current machine; the result is not retained."""

    def setUp(self):
        q = subprocess.run(['dpkg-query', '-W', '-f', '${Version}', 'python3.12'], capture_output=True, text=True)
        if q.returncode != 0 or 'ubuntu' not in q.stdout:
            self.skipTest('python3.12 is not an Ubuntu package here')

    def test_ensurepip_disabled_live(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = subprocess.run(['/usr/bin/python3.12', '-m', 'ensurepip', '--root', tmp + '/r'], capture_output=True, text=True)
            self.assertEqual(p.returncode, 1)
            self.assertIn('ensurepip is disabled in Debian/Ubuntu', p.stdout)
            self.assertFalse(Path(tmp, 'r').exists())

    def test_default_scheme_live(self):
        p = subprocess.run(['/usr/bin/python3.12', '-c', 'import sysconfig;print(sysconfig.get_default_scheme())'],
                           capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != 'DEB_PYTHON_INSTALL_LAYOUT'})
        self.assertEqual(p.stdout.strip(), 'posix_local')


if __name__ == '__main__':
    unittest.main()
