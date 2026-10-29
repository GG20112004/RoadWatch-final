"""Bounded, pinned OTA examples for development review; no training or inference."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import re
import statistics
import urllib.request

import cv2
import numpy as np

from edge.prepare_detrac import write_json
from shared.evaluation import ROOT
from shared.incidents import sha256_file

REPO = 'starwit/overhead-traffic-anomalies'
REVISION = 'a850526f75efb820361b552c1409c3dd0c78a75c'
BASE = f'https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/'
API = f'https://huggingface.co/api/datasets/{REPO}/tree/{REVISION}/'
DIRECTORY = ROOT / 'data/evaluation/ota-positive-sources'
PLAN = (
    {'id': 'ota-wrong-way-01', 'scene': 'RangelineS116thSt',
     'object_id': '27d69b1185d7310bbe77b42facb4cfa9', 'label': 23,
     'start_ms': 1750323690580, 'end_ms': 1750323710707},
    {'id': 'ota-stationary-01', 'scene': 'RangelineSMedicalDr',
     'object_id': '2c709415f4d239a4a323c7464ee44590', 'label': 25,
     'start_ms': 1729783864623, 'end_ms': 1729783889623},
    {'id': 'ota-roundabout-wrong-way-01', 'scene': 'RangelineSMedicalDr',
     'object_id': 'b95176df8634329cafd54753b5124714', 'label': 22,
     'start_ms': 1729704635996, 'end_ms': 1729704657827},
)
FRAME_NAME = re.compile(r'^frame_(\d{13})_(\d+)\.jpg$')
BLOCK = 256 * 1024


class BoundedSource:
    """Require exact HTTP byte ranges; never fall back to a whole shard."""
    def __init__(self, budget=96 * 1024 * 1024):
        self.budget, self.used, self.cache = budget, 0, {}

    def get(self, url, start=None, end=None, limit=200000):
        key = (url, start, end)
        if key in self.cache:
            return self.cache[key]
        requested = end-start+1 if start is not None else limit
        if requested <= 0 or self.used + requested > self.budget:
            raise ValueError('Bounded download budget reached; no full dataset download attempted.')
        headers = {'User-Agent': 'RoadWatch-research-pilot/1.0'}
        if start is not None:
            headers['Range'] = f'bytes={start}-{end}'
            # Distinct resolver URLs prevent intermediary caches mixing byte ranges.
            url += f'?rw_start={start}&rw_end={end}'
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=25) as response:
            if start is not None:
                content_range = response.headers.get('Content-Range', '')
                if response.status != 206 or not content_range.startswith(f'bytes {start}-{end}/'):
                    raise ValueError('Source did not honor the requested range; refusing whole-shard transfer.')
            data = response.read(requested+1)
        self.used += len(data)
        if len(data) > requested or start is not None and len(data) != requested:
            raise ValueError('Source response exceeds its bound or is truncated.')
        self.cache[key] = data
        return data


def tar_headers(data, offset=0):
    """Locate verified JPEG tar headers inside a 512-aligned partial response."""
    entries = []
    for local in range((-offset) % 512, len(data)-511, 512):
        header = data[local:local+512]
        name = header[:100].split(b'\0', 1)[0].decode('ascii', errors='replace')
        match = FRAME_NAME.fullmatch(name)
        if not match or header[257:262] != b'ustar' or header[156:157] not in (b'0', b'\0'):
            continue
        try:
            expected = int(header[148:156].strip(b'\0 '), 8)
            size = int(header[124:136].strip(b'\0 '), 8)
        except ValueError:
            continue
        if expected != sum(header[:148])+8*32+sum(header[156:]) or not 0 < size <= 5*1024*1024:
            continue
        entries.append({'offset': offset+local, 'name': name, 'timestamp_ms': int(match[1]), 'size': size})
    return entries


def block_at(source, shard, position):
    start = max(0, min((position//BLOCK)*BLOCK, shard['size']-512))
    end = min(shard['size']-1, start+BLOCK-1)
    entries = [entry for entry in tar_headers(source.get(BASE+shard['path'], start, end), start)
               if entry['offset'] >= position]
    if not entries and end+1 < shard['size']:
        start = end+1
        end = min(shard['size']-1, start+BLOCK-1)
        entries = tar_headers(source.get(BASE+shard['path'], start, end), start)
    return entries


def payload_at(source, shard, start, size):
    parts, end = [], start+size
    if end > shard['size']:
        raise ValueError('JPEG payload exceeds the shard boundary.')
    while start < end:
        block_start = start//BLOCK*BLOCK
        block_end = min(shard['size']-1, block_start+BLOCK-1)
        data = source.get(BASE+shard['path'], block_start, block_end)
        length = min(end-start, block_end+1-start)
        parts.append(data[start-block_start:start-block_start+length])
        start += length
    return b''.join(parts)


def first_entry(source, shard):
    entries = block_at(source, shard, 0)
    if not entries or entries[0]['offset'] != 0:
        raise ValueError('Unexpected shard format: the first entry must be a timestamped JPEG.')
    return entries[0]


def find_shard(source, shards, timestamp):
    low, high = 0, len(shards)
    while low < high:
        middle = (low+high)//2
        if first_entry(source, shards[middle])['timestamp_ms'] <= timestamp:
            low = middle+1
        else:
            high = middle
    if low == 0:
        raise ValueError('Requested example precedes the available source frames.')
    return low-1


def seek_entry(source, shard, timestamp):
    """Binary search sorted JPEG headers, then start just before the interval."""
    low, high, best = 0, shard['size'], first_entry(source, shard)
    while high-low > 2*BLOCK:
        middle = ((low+high)//2//512)*512
        entries = block_at(source, shard, middle)
        if not entries:
            raise ValueError('Could not locate a JPEG header in the bounded search block.')
        entry = entries[0]
        if entry['timestamp_ms'] <= timestamp:
            best = entry
            low = entry['offset'] + 512 + math.ceil(entry['size']/512)*512
        else:
            high = middle
    entries = block_at(source, shard, max(0, low-BLOCK))
    for entry in entries:
        if entry['timestamp_ms'] <= timestamp and entry['timestamp_ms'] >= best['timestamp_ms']:
            best = entry
    return best


def read_interval(source, shards, start_ms, end_ms):
    shard_index = find_shard(source, shards, start_ms)
    entry = seek_entry(source, shards[shard_index], start_ms)
    frames = []
    while shard_index < len(shards):
        shard = shards[shard_index]
        position = entry['offset']
        while position+512 <= shard['size']:
            entries = block_at(source, shard, position)
            if not entries or entries[0]['offset'] != position:
                break  # TAR end padding: continue with the next shard.
            entry = entries[0]
            timestamp = entry['timestamp_ms']
            if timestamp > end_ms:
                return frames
            if timestamp >= start_ms:
                payload = payload_at(source, shard, position+512, entry['size'])
                image = cv2.imdecode(np.frombuffer(payload, np.uint8), cv2.IMREAD_COLOR)
                if image is None:
                    raise ValueError('Source JPEG failed to decode.')
                frames.append((timestamp, image, {'shard': shard['path'], 'name': entry['name'],
                    'offset': position+512, 'size': entry['size'], 'sha256': hashlib.sha256(payload).hexdigest()}))
            position += 512+math.ceil(entry['size']/512)*512
        shard_index += 1
        if shard_index < len(shards):
            entry = first_entry(source, shards[shard_index])
    return frames


def prepare():
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    receipt_path = DIRECTORY / 'receipt.json'
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
        if receipt['revision'] != REVISION:
            raise ValueError('Existing receipt has a different source revision.')
        for clip in receipt['clips']:
            for key, digest in (('path', 'sha256'), ('timestamps_path', 'timestamps_sha256')):
                if sha256_file(ROOT/clip[key]) != clip[digest]:
                    raise ValueError('Cached example differs from its receipt; refusing to overwrite it.')
        source = BoundedSource()
        if not (DIRECTORY/'source-README.md').is_file():
            (DIRECTORY/'source-README.md').write_bytes(source.get(BASE+'README.md'))
        for clip in receipt['clips']:
            metadata_path = DIRECTORY/(clip['scene']+'-anomaly-labels.csv')
            if not metadata_path.is_file():
                metadata_path.write_bytes(source.get(BASE+clip['scene']+'/testdata/anomaly-labels.csv'))
            if sha256_file(metadata_path) != clip['source_labels_sha256']:
                raise ValueError('Cached publisher annotations differ from the source receipt.')
        if {plan['id'] for plan in PLAN} <= {clip['id'] for clip in receipt['clips']}:
            print('Reusing verified traffic positives: '+str(receipt_path), flush=True)
            return receipt
    source, rows = BoundedSource(), []
    (DIRECTORY/'source-README.md').write_bytes(source.get(BASE+'README.md'))
    for plan in PLAN:
        print('Preparing labelled source example: '+plan['id'], flush=True)
        clip_receipt = DIRECTORY/f"{plan['id']}-receipt.json"
        if clip_receipt.exists():
            cached = json.loads(clip_receipt.read_text(encoding='utf-8'))
            if cached['revision'] != REVISION or any(cached['clip'].get(key) != value for key, value in plan.items()):
                raise ValueError('Cached example does not match the pinned plan.')
            row = cached['clip']
            if sha256_file(ROOT/row['path']) != row['sha256'] or sha256_file(ROOT/row['timestamps_path']) != row['timestamps_sha256']:
                raise ValueError('Cached example bytes changed; refusing to replace them.')
            rows.append(row)
            continue
        label_bytes = source.get(BASE+plan['scene']+'/testdata/anomaly-labels.csv')
        (DIRECTORY/(plan['scene']+'-anomaly-labels.csv')).write_bytes(label_bytes)
        labels = list(csv.DictReader(io.StringIO(label_bytes.decode('utf-8-sig'))))
        annotation = next((row for row in labels if row['object_id'] == plan['object_id'] and int(row['label']) == plan['label']), None)
        if annotation is None:
            raise ValueError('Pinned source annotation is missing.')
        shards = json.loads(source.get(API+plan['scene']+'/testdata/frames_shards'))
        shards = sorted((item for item in shards if item['path'].endswith('.tar')), key=lambda item: item['path'])
        frames = read_interval(source, shards, plan['start_ms'], plan['end_ms'])
        times = [row[0] for row in frames]
        gaps = [b-a for a, b in zip(times, times[1:])]
        if len(frames) < 4 or any(not 0 < gap <= 700 for gap in gaps):
            raise ValueError('Source interval lacks continuous frames; it cannot enter the traffic replay.')
        fps = 1000/statistics.median(gaps)
        video = ROOT/'data/evaluation'/f"{plan['id']}.mp4"
        if video.exists():
            raise ValueError('An unreceipted output exists; inspect it before replacing it.')
        height, width = frames[0][1].shape[:2]
        writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*'mp4v'), fps, (width, height))
        if not writer.isOpened():
            raise ValueError('Video encoder failed to open.')
        try:
            for _, image, _ in frames:
                if image.shape[:2] != (height, width):
                    raise ValueError('Source dimensions changed.')
                writer.write(image)
        finally:
            writer.release()
        timestamps_path = DIRECTORY/f"{plan['id']}-timestamps.json"
        write_json(timestamps_path, {'schema_version': 1, 'source_timestamps_ms': times,
                   'relative_seconds': [(time-times[0])/1000 for time in times],
                   'source_frames': [row[2] for row in frames]})
        rows.append({**plan, 'annotation': annotation, 'path': video.relative_to(ROOT).as_posix(),
                     'sha256': sha256_file(video), 'timestamps_path': timestamps_path.relative_to(ROOT).as_posix(),
                     'timestamps_sha256': sha256_file(timestamps_path), 'frames': len(frames),
                     'preview_fps': fps, 'source_size': [width, height], 'max_source_gap_seconds': max(gaps)/1000,
                     'source_labels_sha256': hashlib.sha256(label_bytes).hexdigest(),
                     'annotation_scope': 'Publisher object/time label; selected moving lane and expected direction still need review.',
                     'split': 'development', 'original_split': 'OTA testdata (consumed here for development; not a reserved test)',
                     'source_group': 'OTA-'+plan['scene']+'-'+str(times[0]//86400000),
                     'source_url': 'https://huggingface.co/datasets/'+REPO,
                     'training_overlap': 'Unknown for pretrained YOLO; no RoadWatch training performed.'})
        write_json(clip_receipt, {'revision': REVISION, 'clip': rows[-1]})
        print(f"Saved {plan['id']}: {len(frames)} frames, {(times[-1]-times[0])/1000:.2f}s original time", flush=True)
    receipt = {'schema_version': 1, 'repository': REPO, 'revision': REVISION,
               'prepared_at_utc': datetime.now(timezone.utc).isoformat(), 'downloaded_bytes': source.used,
               'download_budget_bytes': source.budget, 'license': 'CC-BY-NC-SA-4.0',
               'attribution': 'H. Lichtenberg, Overhead Traffic Anomalies (OTA), Starwit Technologies GmbH, 2025; source data from Carmel, Indiana.',
               'clips': rows, 'training_performed': False, 'live_models_modified': False,
               'limitations': ['Publisher labels do not confirm our selected lane or camera direction.',
                               'Preview MP4 cadence approximates original capture; use saved timestamps for inference.',
                               'Short development examples are not a benchmark or proof of breakdown causality.']}
    write_json(receipt_path, receipt)
    print('Receipt: '+str(receipt_path), flush=True)
    return receipt


def draft_example_config(example):
    """Scene-specific draft areas for these examples, never live camera settings."""
    from shared.traffic_rules import validate_traffic_config
    # Category 23 describes the wrong side of a road, not necessarily reversed
    # circulation. Counterclockwise circulation crosses these lower arcs rightward.
    return validate_traffic_config({'fixed_camera': True,
        'stalled_enabled': example['label'] == 25, 'wrong_way_enabled': example['label'] in (22,23),
        'lane': [.74, .27, .89, .45] if example['label'] == 25 else
                [.38, .42, .60, .56] if example['label'] == 22 else [.12, .30, .96, .45],
        'direction': 'Left' if example['label'] == 25 else 'Right'})


def register_examples(receipt):
    """Append new draft review entries while preserving every existing review."""
    from shared.traffic_evaluation import prepare_manifest, save_manifest
    manifest = prepare_manifest()
    added = []
    for example in receipt['clips']:
        identifier = example['id']
        existing = next((clip for clip in manifest['clips'] if clip['id'] == identifier), None)
        if existing:
            if (existing['source_sha256'] != example['sha256'] or
                    existing.get('source_clock_sha256') != example['timestamps_sha256']):
                raise ValueError('Registered example differs from the source receipt; refusing to replace its review.')
            continue
        config = draft_example_config(example)
        manifest['clips'].append({'id': identifier, 'path': example['path'],
            'source_sha256': example['sha256'], 'source_clock_path': example['timestamps_path'],
            'source_clock_sha256': example['timestamps_sha256'],
            'source_group': example['source_group'], 'split': 'development',
            'source_url': example['source_url'], 'training_overlap': example['training_overlap'],
            'publisher_annotation': example['annotation'], 'original_split': example['original_split'],
            'publisher_behaviour': {22:'Short wrong-direction travel in a roundabout',
                                    23:'Wrong side of the road',25:'Broken-down vehicle'}[example['label']],
            'config': config, 'config_reviewed': False, 'labels': dict(stalled=None, wrong_way=None, crowd=None),
            'label_basis': '', 'configuration_basis': 'Draft area from source-frame inspection; stationary vehicle source box checked against publisher track. Whole-video moving-lane/direction review pending; reference labels remain unknown.'})
        added.append(identifier)
    if added:
        save_manifest(manifest)
    print('New review entries: '+(', '.join(added) if added else 'none; saved reviews preserved'), flush=True)
    return added


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    register_examples(prepare())
