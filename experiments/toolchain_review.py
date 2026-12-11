"""Capture a native build with compiler executables outside the default PATH.

python experiments/toolchain_review.py --output /tmp/new-toolchain-review.json
Uses symlinks to the real installed GCC/G++; does not simulate compiler output.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from workbench.runner import build_case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Choose a new output to preserve previous captures')
    gcc, gxx = shutil.which('gcc'), shutil.which('g++')
    if not gcc or not gxx:
        parser.error('GCC and G++ are required for this real native-build probe')
    with tempfile.TemporaryDirectory(prefix='lab-toolchain-review-') as temporary:
        tools = Path(temporary)/'compiler tools'
        tools.mkdir()
        (tools/'gcc').symlink_to(gcc)
        (tools/'g++').symlink_to(gxx)
        with patch.dict(os.environ, {'PATH':str(tools), 'CC':'missing-compiler', 'CFLAGS':'--invalid-host-flag'}):
            result = build_case('native-extension')
        codes = result['phase_exit_codes']
        passed = (codes['build wheel'] == codes['import/application probe'] == 0
                  and codes['native wrong initialization symbol (expected failure)'] == 1
                  and all('CFLAGS' not in c['environment'] for c in result['commands']))
        report = {'observer':'ASSISTANT_RUN','captured_utc':datetime.now(timezone.utc).isoformat(),
                  'controlled_change':'Host PATH contains only a compiler directory with spaces; host CC and CFLAGS are deliberately invalid.',
                  'compiler_symlinks':{'gcc':gcc,'g++':gxx},'all_passed':passed,'result':result,
                  'limits':['Linux native build only; Homebrew/macOS and Windows were not executed.','Temporary symlinks/run directories are removed after capture.']}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2)+'\n')
        print(json.dumps({'all_passed':passed,'output':str(args.output)}))
        return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
