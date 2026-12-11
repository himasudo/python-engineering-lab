"""The lab contains no Note Store or course-assignment implementation (requirement H05).

The specimen is the only application code. This checks the tree for an implementation, not for the words:
documents may name Note Store to say that it is out of scope.
"""
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
CODE_SUFFIXES = {'.py', '.mjs', '.js', '.toml', '.cfg', '.c', '.h', '.sh'}


def tracked():
    out = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True)
    if out.returncode:
        return [p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and '.git' not in p.parts]
    return out.stdout.splitlines()


class Scope(unittest.TestCase):
    def test_no_note_store_code(self):
        pattern = re.compile(r'note[_-]?store|NoteStore', re.I)
        offenders = []
        for name in tracked():
            path = ROOT / name
            if name == 'tests/test_scope.py' or name.startswith(('sources/', 'evidence/', 'artifacts/')) or path.suffix not in CODE_SUFFIXES or not path.exists():
                continue
            for number, line in enumerate(path.read_text(errors='replace').splitlines(), 1):
                if pattern.search(line) and 'unrelated to Note Store' not in line:
                    offenders.append(f'{name}:{number}: {line.strip()[:80]}')
        self.assertEqual(offenders, [])
        self.assertFalse([n for n in tracked() if pattern.search(n)])

    def test_the_specimen_is_the_only_application_package(self):
        packages = sorted(p.parent.relative_to(ROOT).as_posix() for p in (ROOT / 'specimen').rglob('__init__.py'))
        self.assertEqual(packages, ['specimen/src/trace_probe'])


if __name__ == '__main__':
    unittest.main()
