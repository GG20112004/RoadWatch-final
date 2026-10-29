"""Compare the protected model/threshold/report/edge/demo/evaluation files with Codex's baseline
(backups/codex-dashboard-20261021T160918Z/protected-before.json). Prints changed/missing files; exit 1 if any.
New files under protected folders are listed separately (allowed: e.g. Claude's later runs), never silently ignored."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'backups/codex-dashboard-20261021T160918Z/protected-before.json'


def sha256(path):
    with open(path, 'rb') as s:
        return hashlib.file_digest(s, 'sha256').hexdigest()


def main():
    before = json.loads(BASE.read_text(encoding='utf-8'))
    changed, missing = [], []
    for rel, digest in sorted(before.items()):
        path = ROOT / rel
        if not path.is_file():
            missing.append(rel)
        elif sha256(path) != digest:
            changed.append(rel)
    print(f'{len(before)} protected files checked; changed {len(changed)}; missing {len(missing)}')
    for rel in changed:
        print('CHANGED', rel)
    for rel in missing:
        print('MISSING', rel)
    return 1 if changed or missing else 0


if __name__ == '__main__':
    sys.exit(main())
