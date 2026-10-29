"""Prepare public traffic samples and the existing upstream demo for manual review."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil

import requests

from shared.evaluation import ROOT, MANIFEST, load_manifest, save_manifest
from shared.incidents import sha256_file

CATALOG_COMMIT = '09e0b532bbcb0fa94b025e80572250fe2684dcb2'
CATALOG_URL = f'https://github.com/roboflow/supervision/blob/{CATALOG_COMMIT}/src/supervision/assets/list.py'
ASSETS = (
    {'id': 'traffic-review-01', 'filename': 'vehicles.mp4', 'bytes': 35345757,
     'md5': '8155ff4e4de08cfa25f39de96483f918', 'category': 'Vehicle traffic — review labels'},
    {'id': 'traffic-review-02', 'filename': 'vehicles-2.mp4', 'bytes': 29782444,
     'md5': '830af6fba21ffbf14867a7fea595937b', 'category': 'Vehicle traffic — review labels'},
)
FIGHT_SHA256 = '72afc8b28699d13604d85c79588cd28d570d25e5feb4df32bb817d4a949b6042'
FIGHT_COMMIT = '430228c3507d3d5f3c63bfeaa3e10861e9663f37'
FIGHT_URL = f'https://github.com/NgMQuang/Lightweight-YOLO-based-real-time-violence-detection-on-CPU/blob/{FIGHT_COMMIT}/ViolenceDetector/demo.mp4'


def verify_asset(path, asset):
    if path.stat().st_size != asset['bytes']:
        raise RuntimeError(f'{path.name}: unexpected file size; refusing to overwrite it.')
    digest = hashlib.md5(usedforsecurity=False)
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(65536), b''):
            digest.update(chunk)
    if digest.hexdigest() != asset['md5']:
        raise RuntimeError(f'{path.name}: publisher checksum mismatch; refusing to overwrite it.')


def download_asset(session, target, asset):
    if target.exists():
        verify_asset(target, asset)
        return
    temporary = target.with_suffix('.mp4.part')
    try:
        url = 'https://media.roboflow.com/supervision/video-examples/'+asset['filename']
        with session.get(url, stream=True, timeout=(10, 30)) as response:
            response.raise_for_status()
            received = 0
            with temporary.open('wb') as output:
                for chunk in response.iter_content(65536):
                    received += len(chunk)
                    if received > asset['bytes']:
                        raise RuntimeError('Download exceeded the expected size.')
                    output.write(chunk)
        verify_asset(temporary, asset)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def add_review_record(manifest, record):
    existing = next((row for row in manifest['clips'] if row['id'] == record['id']), None)
    if existing:
        if any(existing.get(key) != record[key] for key in ('path', 'source_group', 'source_sha256')):
            raise RuntimeError('Existing review record has a different source; refusing to replace it.')
        return  # Preserve the reviewer labels and chosen split on repeated preparation.
    manifest['clips'].append({**record, 'split': 'development',
        'labels': {'accident': None, 'fight': None}, 'label_basis': '', 'training_overlap': 'unknown'})


def prepare(root=ROOT, manifest_path=MANIFEST):
    root = Path(root)
    manifest = load_manifest(manifest_path, root)
    destination = root/'data/evaluation'
    records = []
    with requests.Session() as session:
        for asset in ASSETS:
            target = destination/(asset['id']+'.mp4')
            download_asset(session, target, asset)
            record = {'id': asset['id'], 'path': target.relative_to(root).as_posix(),
                'source_group': 'roboflow-supervision:'+asset['filename'],
                'source_sha256': sha256_file(target), 'category': asset['category'],
                'source_url': 'https://media.roboflow.com/supervision/video-examples/'+asset['filename']}
            add_review_record(manifest, record)
            records.append({**record, 'bytes': asset['bytes'], 'publisher_md5': asset['md5']})
            print('Ready for review:', asset['id'], flush=True)
    source = root/'third_party/fight-detection/ViolenceDetector/demo.mp4'
    if not source.is_file() or sha256_file(source) != FIGHT_SHA256:
        raise RuntimeError('Expected pinned upstream fight demo is missing or changed; no manifest update made.')
    target = destination/'fight-demo-review.mp4'
    if target.exists() and sha256_file(target) != FIGHT_SHA256:
        raise RuntimeError('Existing fight demo copy differs; refusing to overwrite it.')
    if not target.exists():
        shutil.copyfile(source, target)
    record = {'id': 'fight-demo-review', 'path': target.relative_to(root).as_posix(),
        'source_group': 'NgMQuang-upstream-demo:'+FIGHT_COMMIT,
        'source_sha256': FIGHT_SHA256, 'category': 'Upstream fight model demo — review labels',
        'source_url': FIGHT_URL}
    add_review_record(manifest, record)
    records.append({**record, 'bytes': target.stat().st_size})
    save_manifest(manifest, manifest_path, root)
    provenance = {'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
        'catalog_url': CATALOG_URL, 'catalog_commit': CATALOG_COMMIT, 'clips': records,
        'verification': 'Traffic bytes match the pinned publisher catalog MD5 and expected sizes; local SHA-256 recorded. The existing fight demo matches its pinned SHA-256.',
        'labels': 'All three start unknown; manual whole-video review required independently for accident and fight.',
        'license_scope': 'Roboflow code is MIT; no separate sample-video license established. Fight repository code is MIT; embedded footage rights are not established by the code license. Retain attribution; local review only, no redistribution.',
        'limitations': 'Development review examples, not independent held-out data. Pretraining overlap unknown. Two traffic scenes cannot establish deployment false-alert rates. The upstream demo may contain multiple scenes.'}
    (root/'docs/evaluation-review-provenance.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8')
    print('Ready: traffic-review-01, traffic-review-02, fight-demo-review', flush=True)
    print('Open Evaluation, watch each whole video, then save accident/fight labels independently.', flush=True)


if __name__ == '__main__':
    prepare()
