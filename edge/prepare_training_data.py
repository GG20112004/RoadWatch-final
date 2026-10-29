"""Register an eight-video WTS pilot; importing source files never assigns labels."""
import argparse
import json
from pathlib import Path
import shutil

import cv2

from shared.incidents import sha256_file
from shared.training_data import ROOT, MANIFEST, wts_group

PLAN = ROOT / 'data/training/pilot-plan.json'


def prepare(videos_root=None):
    plan = json.loads(PLAN.read_text(encoding='utf-8'))
    existing = json.loads(MANIFEST.read_text(encoding='utf-8')) if MANIFEST.exists() else {
        'schema_version': 1, 'classes': ['accident'], 'windows': []}
    by_id = {r['id']: r for r in existing['windows']}
    videos_root = Path(videos_root).resolve() if videos_root else None
    for index, entry in enumerate(plan, 1):
        identifier = f'wts-pilot-{index:02d}'
        target_root = (ROOT / 'data/training/videos').resolve()
        target = (target_root / entry['name'].removeprefix('videos/')).resolve()
        if not target.is_relative_to(target_root):
            raise ValueError('Pilot target path escapes the training-video directory.')
        if videos_root:
            # Directory containing videos/train and videos/val after official extraction.
            source = (videos_root / entry['name']).resolve()
            if not source.is_relative_to(videos_root) or not source.is_file():
                raise ValueError(f'Missing selected source: {source}')
            if source.stat().st_size != entry['bytes']:
                raise ValueError(f'Source size differs from inspected Kaggle v1 inventory: {source}')
            digest = sha256_file(source)
            if target.exists() and sha256_file(target) != digest:
                raise ValueError(f'Local input changed; refusing to overwrite: {target}')
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                part = target.with_suffix('.mp4.part')
                try:
                    shutil.copyfile(source, part)
                    if sha256_file(part) != digest:
                        raise ValueError('Copied source hash mismatch.')
                    part.replace(target)
                finally:
                    part.unlink(missing_ok=True)
        row = by_id.get(identifier) or {'id': identifier, 'split': entry['split'],
            'source_group': wts_group(entry['name']), 'wts_relative_path': entry['name'],
            'path': target.relative_to(ROOT).as_posix(), 'source_sha256': None,
            'start_seconds': None, 'end_seconds': None, 'labels': {c: None for c in existing['classes']},
            'reviewer': None, 'label_basis': None,
            'folder_hint_normal': entry['folder_hint_normal'], 'training_overlap': 'unknown'}
        if target.exists():
            digest = sha256_file(target)
            if row['source_sha256'] and digest != row['source_sha256']:
                raise ValueError(f'Registered source changed: {identifier}')
            row['source_sha256'] = digest
            cap = cv2.VideoCapture(str(target))
            try:
                fps, frames = cap.get(cv2.CAP_PROP_FPS), cap.get(cv2.CAP_PROP_FRAME_COUNT)
                if not cap.isOpened() or fps <= 0 or frames <= 0:
                    raise ValueError(f'Cannot decode metadata: {identifier}')
                row['source_fps'], row['source_duration_seconds'] = fps, frames / fps
            finally:
                cap.release()
        by_id[identifier] = row
    existing['windows'] = list(by_id.values())
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    temporary = MANIFEST.with_suffix('.json.part')
    temporary.write_text(json.dumps(existing, indent=2, allow_nan=False), encoding='utf-8')
    temporary.replace(MANIFEST)
    print(f'Pilot manifest: {MANIFEST}')
    print('Labels remain unknown until reviewed. Folder hints are not training truth.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--videos-root', type=Path)
    args = parser.parse_args()
    try:
        prepare(args.videos_root)
    except ValueError as error:
        print(error)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
