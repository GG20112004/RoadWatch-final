"""Prepare a fixed original-test sample without training or threshold search."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import quote

from PIL import Image

from edge.prepare_detrac import download, write_json, DATASET, VERSION
from edge.evaluate_detrac import MODEL, MODEL_SHA256
from shared.detrac_data import read_sequence, frame_labels, MAX_XML_BYTES
from shared.detrac_holdout import TEST_SEQUENCES, PARAMETERS, select_frame_roles, validate_holdout_manifest
from shared.evaluation import ROOT
from shared.incidents import sha256_file

DATA = ROOT / 'data/detrac-holdout'


def recover_completed_image(name, path):
    """Rebuild a lost receipt for an atomic, completed download in this cache.

    A crash saving the receipt can leave a final JPEG without its log entry.
    Validate its format and hash; do not claim a known original download time
    or an independently supplied source checksum. Partial files are not used.
    """
    if not path.is_file():
        return None
    size = path.stat().st_size
    if not 0 < size <= 2_000_000:
        raise ValueError('Recovered source exceeds the bounded image size.')
    with Image.open(path) as image:
        if image.format != 'JPEG' or image.size != (960, 540):
            raise ValueError('Recovered source is not the expected original JPEG shape.')
        image.verify()
    return {'kaggle_file': name,
            'url': f'https://www.kaggle.com/api/v1/datasets/download/{DATASET}/{quote(name, safe="")}?datasetVersionNumber={VERSION}',
            'sha256': sha256_file(path), 'size_bytes': size,
            'recovered_completed_cache': True,
            'receipt_recovered_at_utc': datetime.now(timezone.utc).isoformat()}


def freeze_protocol():
    development = ROOT / 'data/detrac-expanded/manifest.json'
    comparison_path = ROOT / 'storage/detrac-expanded/comparison.json'
    comparison = json.loads(comparison_path.read_text(encoding='utf-8'))
    if comparison['manifest_sha256'] != sha256_file(development):
        raise ValueError('Expanded manifest changed since training; restore the trained manifest first.')
    candidate = Path(comparison['checkpoint'])
    candidate.relative_to(ROOT / 'artifacts/models')
    provenance_path = candidate.parent.parent / 'provenance.json'
    provenance = json.loads(provenance_path.read_text(encoding='utf-8'))
    if sha256_file(MODEL) != MODEL_SHA256 or sha256_file(candidate) != provenance['best_sha256']:
        raise ValueError('Baseline or candidate weights differ from pinned provenance.')
    if provenance['manifest_sha256'] != sha256_file(development):
        raise ValueError('Candidate was trained against a different development manifest.')
    calibrated = comparison['training_calibrated']
    if calibrated['selection_split'] != 'train' or calibrated['validation_used_for_selection']:
        raise ValueError('Cannot freeze a threshold selected on validation/test data.')
    expected = {'schema_version': 1, 'dataset': DATASET, 'dataset_version': VERSION,
                'original_split': 'UA-DETRAC-test', 'sequences': TEST_SEQUENCES, 'parameters': PARAMETERS,
                'development_manifest': development.relative_to(ROOT).as_posix(),
                'development_manifest_sha256': sha256_file(development),
                'comparison_sha256': sha256_file(comparison_path),
                'candidate_provenance_sha256': sha256_file(provenance_path),
                'selection': 'First two sorted official-test sequence IDs per weather in an external inventory; original-test XML identity/weather checked. No model results used for recording selection.',
                'models': {
                    'baseline': {'path': MODEL.relative_to(ROOT).as_posix(), 'sha256': MODEL_SHA256,
                                 'detection_confidence': calibrated['baseline_confidence']},
                    'candidate': {'path': candidate.relative_to(ROOT).as_posix(), 'sha256': provenance['best_sha256'],
                                  'detection_confidence': calibrated['candidate_confidence']}},
                'adoption_policy': 'Vehicle-only measurements. Preserve the existing multi-class live detector; a candidate without person/bicycle/vehicle categories cannot directly replace it. No automatic installation.',
                'training_allowed': False, 'threshold_search_allowed': False}
    path = DATA / 'protocol.json'
    if path.exists():
        existing = json.loads(path.read_text(encoding='utf-8'))
        if {key: value for key, value in existing.items() if key != 'frozen_at_utc'} != expected:
            raise ValueError('Frozen held-out policy changed; refusing silent protocol replacement.')
        return existing
    expected['frozen_at_utc'] = datetime.now(timezone.utc).isoformat()
    write_json(path, expected)
    return expected


def prepare():
    protocol = freeze_protocol()  # freeze models/thresholds before test labels/images
    receipt_path = DATA / 'source-receipts.json'
    receipts = json.loads(receipt_path.read_text(encoding='utf-8')) if receipt_path.exists() else {}
    sequences, jobs = {}, []
    for seq, weather in TEST_SEQUENCES.items():
        name = f'DETRAC-Test-Annotations-XML/DETRAC-Test-Annotations-XML/{seq}.xml'
        path = DATA / f'raw/annotations/{seq}.xml'
        receipts[name] = download(name, path, MAX_XML_BYTES, receipts.get(name))
        write_json(receipt_path, receipts)
        annotation = read_sequence(path, seq)
        if annotation['attributes'].get('sence_weather') != weather:
            raise ValueError('Original-test XML weather differs from the frozen selection.')
        sequences[seq] = annotation
        for number, roles in select_frame_roles(annotation['frames'], protocol['parameters']).items():
            image_name = f'DETRAC-Images/DETRAC-Images/{seq}/img{number:05d}.jpg'
            image_path = DATA / f'raw/images/{seq}/img{number:05d}.jpg'
            jobs.append((seq, number, roles, image_name, image_path))
        print(f'Original test XML verified: {seq} ({weather})', flush=True)
    recovered = 0
    for _, _, _, name, path in jobs:
        if name not in receipts:
            receipt = recover_completed_image(name, path)
            if receipt:
                receipts[name] = receipt
                recovered += 1
    if recovered:
        write_json(receipt_path, receipts)
        print(f'Validated completed cached images with recovered receipts: {recovered}', flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(download, name, path, 2_000_000, receipts.get(name)): name
                   for _, _, _, name, path in jobs}
        for count, future in enumerate(as_completed(futures), 1):
            name = futures[future]
            receipts[name] = future.result()
            write_json(receipt_path, receipts)
            if count % 40 == 0 or count == len(jobs):
                print(f'Held-out source frames ready: {count}/{len(jobs)}', flush=True)
    rows = []
    for seq, number, roles, name, path in jobs:
        with Image.open(path) as image:
            if image.format != 'JPEG' or image.size != (960, 540):
                raise ValueError('Unexpected held-out source image format/dimensions.')
            image.verify()
        targets, ignored = frame_labels(sequences[seq], number, 960, 540)
        rows.append({'sequence': seq, 'frame': number, 'original_split': 'UA-DETRAC-test',
                     **roles, 'path': path.relative_to(ROOT).as_posix(),
                     'sha256': receipts[name]['sha256'], 'width': 960, 'height': 540,
                     'targets': targets, 'ignored_regions': ignored})
    manifest = {'dataset': DATASET, 'dataset_version': VERSION, 'original_split': 'UA-DETRAC-test',
                'sequences': TEST_SEQUENCES, 'sequence_attributes': {s: a['attributes'] for s, a in sequences.items()},
                'protocol_sha256': sha256_file(DATA / 'protocol.json'), 'frames': rows,
                'annotation_sha256': {s: sha256_file(DATA / f'raw/annotations/{s}.xml') for s in sequences},
                'downloaded_bytes': sum(value['size_bytes'] for value in receipts.values()),
                'training_performed': False, 'sample_only': True}
    development = json.loads((ROOT / protocol['development_manifest']).read_text(encoding='utf-8'))
    validate_holdout_manifest(manifest, development, protocol['parameters'])
    path = DATA / 'manifest.json'
    if path.exists() and json.loads(path.read_text(encoding='utf-8')) != manifest:
        raise ValueError('Prepared held-out manifest changed; refusing silent sample replacement.')
    write_json(path, manifest)
    print(json.dumps({'unique_images': len(rows), 'detection_observations': sum(r['detection'] for r in rows),
                      'tracking_observations': sum(r['tracking'] for r in rows),
                      'downloaded_bytes': manifest['downloaded_bytes'], 'training_performed': False}, indent=2), flush=True)
    return manifest


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    prepare()
