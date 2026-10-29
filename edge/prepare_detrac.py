"""Download a bounded annotated UA-DETRAC pilot from pinned Kaggle version 2."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import time
from urllib.parse import quote

import cv2
import numpy as np
from PIL import Image
import requests

from shared.detrac_data import read_sequence, frame_labels, training_image
from shared.evaluation import ROOT
from shared.incidents import sha256_file

DATA = ROOT / 'data/detrac'
DATASET = 'bratjay/ua-detrac-orig'
VERSION = 2
# All four are original UA-DETRAC training sequences. Validation below is a
# separate-recording development subset; the official 40-sequence test stays unused.
SEQUENCES = {'MVI_20011': 'train', 'MVI_20012': 'train', 'MVI_20032': 'val', 'MVI_20033': 'val'}
EXPANDED_SEQUENCES = {
    'MVI_20011': 'train', 'MVI_20012': 'train', 'MVI_20034': 'train', 'MVI_20035': 'train',
    'MVI_40131': 'train', 'MVI_40141': 'train', 'MVI_40152': 'train',
    'MVI_40962': 'train', 'MVI_40963': 'train', 'MVI_63521': 'train', 'MVI_63544': 'train',
    'MVI_20032': 'val', 'MVI_20033': 'val', 'MVI_40201': 'val',
    'MVI_40981': 'val', 'MVI_63525': 'val',
}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.part')
    temporary.write_text(json.dumps(value, indent=2), encoding='utf-8')
    # Windows scanners can briefly hold the destination open. Keep the old
    # complete JSON until atomic replacement succeeds; never truncate it.
    for attempt in range(6):
        try:
            temporary.replace(path)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(.1 * 2 ** attempt)


def download(name, destination, max_bytes, previous=None):
    url = f'https://www.kaggle.com/api/v1/datasets/download/{DATASET}/{quote(name, safe="")}?datasetVersionNumber={VERSION}'
    if destination.is_file() and previous:
        if destination.stat().st_size != previous['size_bytes'] or sha256_file(destination) != previous['sha256']:
            raise ValueError(f'Cached source has changed: {destination.name}')
        return previous
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + '.part')
    for attempt in range(4):
        try:
            with requests.get(url, timeout=(20, 60), stream=True) as response:
                response.raise_for_status()
                count = 0
                if int(response.headers.get('Content-Length', '0')) > max_bytes:
                    raise ValueError(f'Download exceeds source size limit: {name}')
                with temporary.open('wb') as output:
                    for chunk in response.iter_content(256 * 1024):
                        count += len(chunk)
                        if count > max_bytes:
                            raise ValueError(f'Download exceeds source size limit: {name}')
                        output.write(chunk)
            if not count:
                raise ValueError(f'Empty download: {name}')
            temporary.replace(destination)
            return {'kaggle_file': name, 'url': url, 'sha256': sha256_file(destination),
                    'size_bytes': count, 'downloaded_at_utc': datetime.now(timezone.utc).isoformat()}
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(min(2 ** attempt * 2, 10))
    raise RuntimeError('Download did not complete.')


def prepare(frames_per_sequence=40, expanded=False):
    if not 5 <= frames_per_sequence <= 250:
        raise ValueError('Pilot supports 5 to 250 frames per sequence; no whole-dataset download.')
    receipt_path = DATA / 'source-receipts.json'
    receipts = json.loads(receipt_path.read_text(encoding='utf-8')) if receipt_path.exists() else {}
    roles = EXPANDED_SEQUENCES if expanded else SEQUENCES
    destination = ROOT / 'data/detrac-expanded' if expanded else DATA
    sequences = {}
    for sequence in roles:
        name = f'DETRAC-Train-Annotations-XML/DETRAC-Train-Annotations-XML/{sequence}.xml'
        path = DATA / f'raw/annotations/{sequence}.xml'
        receipts[name] = download(name, path, 10_000_000, receipts.get(name))
        write_json(receipt_path, receipts)
        sequences[sequence] = read_sequence(path, sequence)
        print(f'{sequence}: {len(sequences[sequence]["frames"])} labelled source frames', flush=True)
    jobs = []
    for sequence, annotation in sequences.items():
        available = sorted(annotation['frames'])
        indices = np.linspace(0, len(available) - 1, min(frames_per_sequence, len(available)), dtype=int)
        for index in sorted(set(indices.tolist())):
            frame = available[index]
            name = f'DETRAC-Images/DETRAC-Images/{sequence}/img{frame:05d}.jpg'
            path = DATA / f'raw/images/{sequence}/img{frame:05d}.jpg'
            jobs.append((sequence, frame, name, path))
    # No more than four concurrent public, single-file requests; no account token is used.
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(download, name, path, 2_000_000, receipts.get(name)): name
                   for _, _, name, path in jobs}
        for count, future in enumerate(as_completed(futures), start=1):
            name = futures[future]
            receipts[name] = future.result()
            write_json(receipt_path, receipts)
            if count % 20 == 0 or count == len(jobs):
                print(f'Source frames ready: {count}/{len(jobs)}', flush=True)
    rows = []
    for sequence, number, name, path in jobs:
        with Image.open(path) as picture:
            if picture.format != 'JPEG' or picture.size != (960, 540):
                raise ValueError(f'Unexpected source image format or dimensions: {path.name}')
            picture.verify()
        image = cv2.imread(str(path))
        if image is None or image.shape != (540, 960, 3):
            raise ValueError(f'Image cannot be decoded: {path.name}')
        targets, ignored = frame_labels(sequences[sequence], number, 960, 540)
        split = roles[sequence]
        stem = f'{sequence}_img{number:05d}'
        converted = destination / f'yolo/images/{split}/{stem}.jpg'
        label = destination / f'yolo/labels/{split}/{stem}.txt'
        converted.parent.mkdir(parents=True, exist_ok=True)
        label.parent.mkdir(parents=True, exist_ok=True)
        if expanded:
            shutil.copyfile(path, converted)
        elif not cv2.imwrite(str(converted), training_image(image, targets, ignored)):
            raise ValueError('Could not save prepared training image.')
        lines = []
        for target in targets:
            x1, y1, x2, y2 = target['box']
            lines.append(f'0 {(x1+x2)/1920:.8f} {(y1+y2)/1080:.8f} {(x2-x1)/960:.8f} {(y2-y1)/540:.8f}')
        label.write_text('\n'.join(lines) + ('\n' if lines else ''), encoding='utf-8')
        rows.append({'sequence': sequence, 'frame': number, 'split': split,
                     'original_split': 'UA-DETRAC-train', 'path': path.relative_to(ROOT).as_posix(),
                     'sha256': receipts[name]['sha256'], 'width': 960, 'height': 540,
                     'targets': targets, 'ignored_regions': ignored,
                     'prepared_image': converted.relative_to(ROOT).as_posix(),
                     'prepared_sha256': sha256_file(converted),
                     'label': label.relative_to(ROOT).as_posix(), 'label_sha256': sha256_file(label)})
    # File lists prevent stale images from an earlier, differently sized pilot being included.
    for split in ('train', 'val'):
        (destination / f'yolo/{split}.txt').write_text(''.join(
            './images/' + split + '/' + Path(row['prepared_image']).name + '\n'
            for row in rows if row['split'] == split), encoding='utf-8')
    yaml = destination / 'yolo/data.yaml'
    yaml.write_text(f'path: {json.dumps((destination / "yolo").as_posix())}\ntrain: train.txt\nval: val.txt\nnames:\n  0: vehicle\n', encoding='utf-8')
    manifest = {'dataset': DATASET, 'dataset_version': VERSION,
                'created_at_utc': datetime.now(timezone.utc).isoformat(), 'sequences': roles,
                'expanded': expanded, 'ignore_aware_loss': expanded,
                'sequence_attributes': {key: value['attributes'] for key, value in sequences.items()},
                'annotation_sha256': {key: sha256_file(DATA / f'raw/annotations/{key}.xml') for key in sequences},
                'selection': 'Evenly spaced annotated frames across each complete original recording',
                'frames_per_sequence': frames_per_sequence, 'frames': rows,
                'classes': ['vehicle'], 'conversion': 'Car/bus/van/others pooled as vehicle; clipped boxes; truncation >0.5 excluded. Ignored areas black-masked for YOLO preparation, protecting retained target boxes. Baseline uses original unmasked images.',
                'downloaded_bytes': sum(r['size_bytes'] for r in receipts.values()),
                'selected_source_bytes': sum(receipts[name]['size_bytes'] for _, _, name, _ in jobs) + sum(
                    receipts[f'DETRAC-Train-Annotations-XML/DETRAC-Train-Annotations-XML/{seq}.xml']['size_bytes'] for seq in roles),
                'official_test_used': False, 'scope': 'Small vehicle detection development pilot, not anomaly labels or a representative held-out benchmark.'}
    if expanded:
        manifest['conversion'] = 'Original unmasked JPEGs; car/bus/van/others pooled as vehicle; clipped boxes; truncation >0.5 excluded. Training classification gradients ignore unlabelled regions, preserving supervised target anchors. No geometric augmentation.'
    write_json(destination / 'manifest.json', manifest)
    print(json.dumps({key: manifest[key] for key in ('dataset', 'dataset_version', 'downloaded_bytes', 'official_test_used')}, indent=2))
    print(f'Prepared {len(rows)} frames; {sum(len(row["targets"]) for row in rows)} vehicle boxes. Manifest: {destination / "manifest.json"}', flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frames-per-sequence', type=int, default=40)
    parser.add_argument('--expanded', action='store_true')
    args = parser.parse_args()
    prepare(args.frames_per_sequence, args.expanded)


if __name__ == '__main__':
    main()
