"""Download five pinned public CCTV examples; preserve labels and existing files."""
from datetime import datetime, timezone
import hashlib
import json
import re
import shutil
from urllib.parse import quote

import requests

from shared.evaluation import ROOT, MANIFEST, save_manifest
from shared.incidents import sha256_file

REPOSITORY = 'accidentbench/accidentbench.github.io'
COMMIT = 'c628d7439568a560402d2d791228376d398a68e2'
SOURCES = [('headon.mp4', 'Head-on'), ('rearend (2).mp4', 'Rear-end'),
           ('sideswipe.mp4', 'Sideswipe'), ('single (3).mp4', 'Single-vehicle'),
           ('tbone (3).mp4', 'T-bone')]


def prepare():
    destination = ROOT/'data/evaluation'
    destination.mkdir(parents=True, exist_ok=True)
    existing = json.loads(MANIFEST.read_text(encoding='utf-8')) if MANIFEST.is_file() else {'schema_version': 1, 'clips': []}
    by_id = {row['id']: row for row in existing['clips']}
    records = []
    session = requests.Session()
    for index, (name, category) in enumerate(SOURCES, 1):
        identifier = f'accident-gallery-{index:02d}'
        remote_path = 'assets/videos/real-world/'+name
        encoded = quote(remote_path, safe='/')
        pointer_url = f'https://raw.githubusercontent.com/{REPOSITORY}/{COMMIT}/{encoded}'
        response = session.get(pointer_url, timeout=20)
        response.raise_for_status()
        pointer = response.text
        digest_match = re.search(r'oid sha256:([a-f0-9]{64})', pointer)
        size_match = re.search(r'size (\d+)', pointer)
        if not digest_match or not size_match or int(size_match[1]) > 12_000_000:
            raise RuntimeError('Unexpected or oversized public example; download stopped.')
        expected, size = digest_match[1], int(size_match[1])
        file = destination/f'{identifier}.mp4'
        download_url = f'https://media.githubusercontent.com/media/{REPOSITORY}/{COMMIT}/{encoded}'
        if file.exists():
            if sha256_file(file) != expected:
                raise RuntimeError(f'{file.name} has changed; refusing to overwrite it.')
        else:
            temporary = file.with_suffix('.mp4.part')
            try:
                with session.get(download_url, stream=True, timeout=(10, 30)) as download:
                    download.raise_for_status()
                    digest, received = hashlib.sha256(), 0
                    with temporary.open('wb') as target:
                        for chunk in download.iter_content(65536):
                            received += len(chunk)
                            if received > size:
                                raise RuntimeError('Download exceeded the published file size.')
                            digest.update(chunk)
                            target.write(chunk)
                if received != size or digest.hexdigest() != expected:
                    raise RuntimeError('Downloaded example failed its published size/hash check.')
                temporary.replace(file)
            finally:
                temporary.unlink(missing_ok=True)
        row = {'id': identifier, 'path': file.relative_to(ROOT).as_posix(), 'source_group': f'{REPOSITORY}:{name}',
               'source_sha256': expected, 'split': 'development', 'labels': {'accident': True, 'fight': None},
               'label_basis': f'ACCIDENT authors label this whole public gallery video as {category}; fight label unknown.',
               'source_url': download_url, 'training_overlap': 'unknown', 'category': category}
        if identifier not in by_id:
            by_id[identifier] = row
        records.append({**row, 'bytes': size, 'repository_commit': COMMIT, 'pointer_url': pointer_url})
        print(f'Public CCTV example {index}/{len(SOURCES)} ready: {category}', flush=True)
    walking = ROOT.parent/'hospital-surveillance/data/source/walking.mp4'
    if walking.is_file() and 'walking-review' not in by_id:
        target = destination/'walking-review.mp4'
        digest = sha256_file(walking)
        if target.exists() and sha256_file(target) != digest:
            raise RuntimeError('Existing walking copy differs; refusing to overwrite it.')
        if not target.exists():
            shutil.copyfile(walking, target)
        by_id['walking-review'] = {'id': 'walking-review', 'path': target.relative_to(ROOT).as_posix(),
            'source_group': 'user-downloaded-walking-video', 'source_sha256': digest,
            'split': 'development', 'labels': {'accident': None, 'fight': None},
            'label_basis': '', 'training_overlap': 'unknown',
            'source_url': 'https://www.pexels.com/video/bustling-street-scene-with-diverse-shoppers-36214841/'}
    existing['clips'] = list(by_id.values())
    save_manifest(existing)
    provenance = {'retrieved_at_utc': datetime.now(timezone.utc).isoformat(), 'clips': records,
                  'project_page': 'https://accidentbench.github.io/',
                  'dataset_license_listing': 'CC BY-NC-SA 4.0 (publisher dataset listing on Kaggle; gallery has no separate license file)',
                  'dataset_listing': 'https://www.kaggle.com/datasets/picekl/accident',
                  'scope': 'Five curated public gallery examples, not the full benchmark or an independent held-out set. Local educational evaluation; video files are ignored by Git.'}
    path = ROOT/'docs/evaluation-data-provenance.json'
    path.write_text(json.dumps(provenance, indent=2), encoding='utf-8')
    print('Evaluation clips:', len(existing['clips']))
    print('Manifest:', MANIFEST.relative_to(ROOT))
    print('Unknown labels stay unknown. Review the walking video in the Evaluation tab before labelling it.')


if __name__ == '__main__':
    prepare()
