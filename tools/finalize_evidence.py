"""Snapshot current inventory without replacing inherited execution evidence.

The server computes this inventory on request. Test outcomes come only from
separately dated verification records, never from counting test functions.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/current-summary.json')
    args = parser.parse_args()
    if args.output.resolve() == (ROOT / 'evidence/summary.json').resolve():
        parser.error('evidence/summary.json is an inherited capture; choose a new output file')
    record = {'captured_utc': datetime.now(timezone.utc).isoformat(),
              'evidence': 'STATIC inventory snapshot; execution evidence is separately identified',
              **server.evidence_summary()}
    args.output.write_text(json.dumps(record, indent=2) + '\n')
    print(args.output)


if __name__ == '__main__':
    main()
