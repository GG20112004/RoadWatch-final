"""Isolated, pinned DETR candidate comparison; never replaces the live model."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
import sys
from time import perf_counter

import cv2
import requests
import torch

from shared.evaluation import ROOT, REPORT, ClipDecision, load_manifest, manifest_hash, metrics, model_file_hashes
from shared.incidents import sha256_file

REPO = 'hilmantm/detr-traffic-accident-detection'
REVISION = '38c6660dd2563da5eaf8ba62481b78ebec2fd5d6'
DIRECTORY = ROOT/'artifacts/models/comparison/detr'
FILES = {
    'model.safetensors': (166496880, '9925eccd073b8fb7663ea231cf2205fe96fb0138d1cb1d29417995725a0618f3'),
    'config.json': (1332, 'd86c396e9dbb605091e2f1f0f2ca3db71200dde2ca259cba2914bd54ce88da7e'),
    'preprocessor_config.json': (274, '84084dff7cb5f0ab9394adc87f34d813a4e0c3d7ad56aa7d73d775174ffaca3f'),
    'README.md': (3703, '8ffd3072adcf051def6a04618884e516a628da4ebe56d68313ce6318eb84cd06'),
}


def verify_files():
    for name, (size, digest) in FILES.items():
        path = DIRECTORY/name
        if not path.is_file() or path.stat().st_size != size or sha256_file(path) != digest:
            raise RuntimeError(f'Candidate asset missing or changed: {name}. Run -PrepareOnly.')


def prepare():
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    for name, (size, digest) in FILES.items():
        path = DIRECTORY/name
        if path.exists():
            if path.stat().st_size != size or sha256_file(path) != digest:
                raise RuntimeError(f'Refusing to overwrite changed candidate asset: {name}')
            continue
        print('Downloading verified candidate asset:', name, flush=True)
        temporary = path.with_suffix(path.suffix+'.part')
        count = 0
        with requests.get(f'https://huggingface.co/{REPO}/resolve/{REVISION}/{name}', stream=True, timeout=(20, 60)) as response:
            response.raise_for_status()
            with temporary.open('wb') as output:
                for chunk in response.iter_content(1024*1024):
                    count += len(chunk)
                    if count > size:
                        raise RuntimeError('Candidate download exceeded its pinned size.')
                    output.write(chunk)
        if count != size or sha256_file(temporary) != digest:
            raise RuntimeError('Candidate download does not match its pinned hash.')
        temporary.replace(path)
    verify_files()


def load_candidate():
    verify_files()
    dependencies = ROOT/'artifacts/comparison_dependencies'
    if not dependencies.is_dir():
        raise RuntimeError('Comparison dependencies are missing. See docs/accident-diagnostic.md.')
    sys.path.insert(0, str(dependencies))
    os.environ['HF_HOME'] = str(ROOT/'.hf-cache')
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    from transformers import DetrConfig, DetrForObjectDetection, DetrImageProcessor
    config = DetrConfig.from_pretrained(str(DIRECTORY), local_files_only=True)
    if config.id2label != {0: 'accident', 1: 'accident', 2: 'vehicle'}:
        raise RuntimeError('Unexpected candidate label mapping.')
    # All trained backbone tensors are in the verified checkpoint. Avoid a second
    # download of generic ImageNet weights before loading those trained tensors.
    config.use_pretrained_backbone = False
    model, loading = DetrForObjectDetection.from_pretrained(str(DIRECTORY), config=config,
        local_files_only=True, use_safetensors=True, output_loading_info=True)
    if any(loading.get(key) for key in ('missing_keys', 'unexpected_keys', 'mismatched_keys', 'error_msgs')):
        raise RuntimeError('Candidate checkpoint did not load exactly: '+str(loading))
    processor = DetrImageProcessor.from_pretrained(str(DIRECTORY), local_files_only=True)
    if processor.size != {'shortest_edge': 800, 'longest_edge': 1333}:
        raise RuntimeError('Unexpected candidate input dimensions.')
    device = 'cuda:0' if torch.cuda.is_available() else 'cpu'
    return model.eval().to(device), processor, device


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    if args.prepare_only:
        prepare()
        print('Verified DETR candidate assets ready; live weights unchanged.')
        return
    manifest = load_manifest()
    reference = json.loads(REPORT.read_text(encoding='utf-8'))
    if reference['manifest_sha256'] != manifest_hash(manifest) or reference.get('model_file_hashes') != model_file_hashes():
        raise RuntimeError('Run evaluation first with the current labels and live weights.')
    by_id = {row['id']: row for row in reference['clips']}
    started = perf_counter()
    model, processor, device = load_candidate()
    loaded_seconds = perf_counter()-started
    rows = []
    for clip in manifest['clips']:
        if clip['split'] != 'development':
            continue
        previous = by_id.get(clip['id'])
        if not previous or previous['status'] != 'complete':
            raise RuntimeError('Comparison requires complete saved development results.')
        if sha256_file(ROOT/clip['path']) != clip['source_sha256']:
            raise RuntimeError('An evaluation video changed.')
        print('Comparing candidate:', clip['id'], flush=True)
        samples = {round(row['video_time_seconds']*previous['source_fps']): row for row in previous['samples']}
        decision = ClipDecision('accident')
        traces = []
        capture = cv2.VideoCapture(str(ROOT/clip['path']))
        try:
            if not capture.isOpened() or not math.isclose(capture.get(cv2.CAP_PROP_FPS), previous['source_fps'], rel_tol=1e-8):
                raise RuntimeError('Source metadata differs from the baseline.')
            for index in range(max(samples)+1):
                ok, frame = capture.read()
                if not ok:
                    raise RuntimeError('Video ended before a saved sample position.')
                if index not in samples:
                    del frame
                    continue
                timestamp = samples[index]['video_time_seconds']
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                with torch.inference_mode():
                    inputs = processor(images=rgb, return_tensors='pt').to(device)
                    outputs = model(**inputs)
                    result = processor.post_process_object_detection(outputs, threshold=.1,
                        target_sizes=torch.tensor([rgb.shape[:2]], device=device))[0]
                class_scores = {label: max(result['scores'][result['labels'] == label].cpu().tolist(), default=0.) for label in (0, 1, 2)}
                score = max(class_scores[0], class_scores[1])
                decision.append(timestamp, score)
                traces.append({'video_time_seconds': timestamp, 'score': score, 'scores_by_class_id': class_scores})
                del frame, rgb, inputs, outputs, result
        finally:
            capture.release()
        row = {**clip, 'status': 'complete', 'predictions': {'accident': decision.prediction, 'fight': None},
            'maximum_accident_score': decision.maximum_score, 'samples': traces}
        rows.append(row)
        print(f"  candidate: {decision.prediction} | maximum score: {decision.maximum_score:.3f}", flush=True)
    if reference['manifest_sha256'] != manifest_hash(load_manifest()) or reference['model_file_hashes'] != model_file_hashes():
        raise RuntimeError('Labels or live weights changed during comparison; refusing to publish stale results.')
    if any(sha256_file(ROOT/row['path']) != row['source_sha256'] for row in rows):
        raise RuntimeError('A source video changed during comparison.')
    verify_files()
    report = {'run_at_utc': datetime.now(timezone.utc).isoformat(), 'candidate_repository': REPO,
        'candidate_revision': REVISION, 'candidate_asset_hashes': {name: value[1] for name, value in FILES.items()},
        'manifest_sha256': reference['manifest_sha256'], 'baseline_model_file_hashes': reference['model_file_hashes'],
        'preprocessing': 'OpenCV BGR to RGB; published DETR processor: shortest side 800, longest at most 1333; ImageNet normalization.',
        'label_mapping': model.config.id2label, 'accident_class_ids': [0, 1],
        'threshold': .6, 'minimum_consecutive_samples': 2, 'maximum_gap_seconds': .7,
        'device': device, 'model_load_seconds': loaded_seconds, 'total_seconds_including_load': perf_counter()-started,
        'baseline_metrics': reference['metrics']['development']['accident'], 'candidate_metrics': metrics(rows, 'accident', 'development'),
        'clips': rows, 'live_model_replaced': False, 'production_database_modified': False,
        'source_frames_saved': False, 'external_alerts': 'disabled',
        'limitations': 'Development comparison on six curated clips, training overlap unknown, one pedestrian negative. Duplicate accident class names retained from the published configuration; separate per-ID scores recorded. Models have uncalibrated, non-interchangeable scores. No held-out, timing, localization or live-performance claim.'}
    path = ROOT/'storage/evaluation/accident_comparison.json'
    temporary = path.with_suffix('.json.part')
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    temporary.replace(path)
    print(json.dumps(report['candidate_metrics'], indent=2))
    print('Comparison report:', path)


if __name__ == '__main__':
    main()
