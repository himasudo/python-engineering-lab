"""Temporary circular imports; no edits to installed/user packages."""
from pathlib import Path
import subprocess
import sys
import tempfile
with tempfile.TemporaryDirectory(prefix='cycle-lab-') as d:
 root=Path(d)
 (root/'alpha.py').write_text('from beta import value\nready = 7\n')
 (root/'beta.py').write_text('from alpha import ready\nvalue = ready + 1\n')
 for label,source in [('early read','from beta import value\nready = 7\n'),('bind before peer import','ready = 7\nfrom beta import value\n')]:
  (root/'alpha.py').write_text(source)
  # Remove pycache between same-length edits so timestamp cache cannot mask the change.
  import shutil
  shutil.rmtree(root/'__pycache__',ignore_errors=True)
  p=subprocess.run([sys.executable,'-c','import alpha; print(alpha.value)'],cwd=root,text=True,capture_output=True)
  print(label,'exit',p.returncode);print(p.stdout);print(p.stderr)
