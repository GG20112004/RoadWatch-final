"""Check the weak real-video scores against the original graph and training normalization."""
import ast
from datetime import datetime, timezone
import gzip
import json
import os
import subprocess

import numpy as np
import torch

from edge.compare_teammate_crops import OUTPUT as CROP_REPORT
from edge.prepare_detrac import write_json
from edge.teammate_human_monitor import HumanPoseWindow, match_movenet_people
from edge.teammate_pose_model import PINNED_FILES, TeammatePoseModel, normalize_pose_batch
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from shared.person_pose_crop import reject_duplicate_crop_poses

OUTPUT = ROOT/'storage/teammate_evaluation/real-pose-parity.json'
CODE = ('edge/check_teammate_real_pose_parity.py', 'scripts/check_teammate_pose_windows.cjs',
        'third_party/teammate-hads/src/training/train.py',
        'third_party/teammate-hads/src/lib/cnn-lstm-classifier.ts',
        'work/teammate-model-check/tfjs-4.22.0.cjs')


def training_normalizer():
    # Execute only the inspected pure NumPy function, never the training module/top-level setup.
    path = ROOT/'third_party/teammate-hads/src/training/train.py'
    tree = ast.parse(path.read_text(encoding='utf-8'))
    functions = [item for item in tree.body if isinstance(item, ast.FunctionDef) and item.name == 'normalize_pose_sequences']
    if len(functions) != 1:
        raise ValueError('Expected the original single training-normalization function.')
    namespace = {'np': np}
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace['normalize_pose_sequences']


def representative_cases(cached, classifier, report):
    cases = []
    for interval in cached['intervals']:
        for mode in ('full-frame', 'person-crops'):
            window = HumanPoseWindow()
            scored = []
            for sample in interval['samples']:
                objects = sample['objects']
                if mode == 'full-frame':
                    matched = match_movenet_people(sample['full_frame_result'], objects)
                else:
                    matched = {}
                    for crop in sample['crop_results']:
                        found = match_movenet_people(crop['projected_result'], objects)
                        key = crop['target_track_id']
                        if key in found:
                            matched[key] = found[key]
                    matched, _ = reject_duplicate_crop_poses(matched)
                _, current = window.update(sample['time_seconds']+.001, matched, objects, classifier)
                for person in current['people']:
                    if person.get('scores'):
                        poses = np.array([pose for _, pose in window.tracks[person['track_id']]['samples']], dtype=np.float32)
                        scored.append({'interval_id': interval['interval_id'], 'variant': mode,
                                       'source_time_seconds': sample['time_seconds'], 'track_id': person['track_id'],
                                       'raw_poses': poses.tolist(), 'python_scores': person['scores']})
            original = next(r for r in report['rows'] if r['interval_id'] == interval['interval_id'] and r['variant'] == mode)
            if len(scored) != original['scored_person_windows']:
                raise ValueError('Numeric cache does not reproduce the saved crop-window coverage.')
            if scored:
                for position in dict.fromkeys((0,len(scored)-1)):
                    case = scored[position]
                    case['name'] = f"{interval['interval_id']}/{mode}/{position}"
                    cases.append(case)
    if not cases:
        raise ValueError('No real windows available for adapter checking.')
    return cases


def check():
    torch.set_num_threads(2)
    parent_sha = sha256_file(CROP_REPORT)
    parent = json.loads(CROP_REPORT.read_text(encoding='utf-8'))
    for collection in ('model_file_hashes', 'code_sha256'):
        for name, digest in parent[collection].items():
            asset = (ROOT/name).resolve()
            if not asset.is_relative_to(ROOT.resolve()) or sha256_file(asset) != digest:
                raise ValueError('Crop experiment assets changed.')
    cache_path = (ROOT/parent['numeric_cache']['path']).resolve()
    if not cache_path.is_relative_to(ROOT.resolve()) or sha256_file(cache_path) != parent['numeric_cache']['sha256']:
        raise ValueError('Cached real pose bytes changed.')
    initial_code = {name: sha256_file(ROOT/name) for name in CODE}
    cached = json.loads(gzip.decompress(cache_path.read_bytes()))
    classifier = TeammatePoseModel()
    cases = representative_cases(cached, classifier, parent)
    input_path = cache_path.parent/'parity-input.json'
    reference_path = cache_path.parent/'tfjs-real-reference.json'
    write_json(input_path, {'model_files': PINNED_FILES, 'cases': cases})
    node = subprocess.run(['node', str(ROOT/'scripts/check_teammate_pose_windows.cjs'), str(input_path), str(reference_path)],
                          cwd=ROOT, capture_output=True, text=True, timeout=120,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    if node.returncode:
        raise RuntimeError('Original TFjs real-pose check failed: '+node.stderr[-2000:])
    reference = json.loads(reference_path.read_text(encoding='utf-8'))
    if reference['input_sha256'] != sha256_file(input_path):
        raise ValueError('Real TFjs reference belongs to different input bytes.')
    normalizer = training_normalizer()
    checks = []
    for case in cases:
        raw = np.array([case['raw_poses']], dtype=np.float32)
        normalized = normalize_pose_batch(raw)
        upstream = normalizer(raw)
        original = next(r for r in reference['cases'] if r['name'] == case['name'])
        js_normalized = np.array(original['normalized'], dtype=np.float32)
        np.testing.assert_allclose(normalized, upstream, atol=2e-5, rtol=1e-6)
        np.testing.assert_allclose(normalized, js_normalized, atol=2e-5, rtol=1e-6)
        actual = classifier.predict_normalized(normalized)
        expected = np.array(original['scores'], dtype=np.float32)
        np.testing.assert_allclose(actual, expected, atol=1e-6, rtol=0)
        np.testing.assert_array_equal(actual.argmax(axis=1), expected.argmax(axis=1))
        checks.append({key: case[key] for key in ('name','interval_id','variant','source_time_seconds','track_id')})
        checks[-1].update(maximum_score_difference=float(np.abs(actual-expected).max()),
                         training_normalization_difference=float(np.abs(normalized-upstream).max()),
                         browser_normalization_difference=float(np.abs(normalized-js_normalized).max()),
                         python_scores=actual[0].tolist(), tfjs_scores=expected[0].tolist(),
                         top_class=classifier.classes[int(actual[0].argmax())], passed=True)
    if (sha256_file(CROP_REPORT) != parent_sha or sha256_file(cache_path) != parent['numeric_cache']['sha256'] or
            any(sha256_file(ROOT/p) != digest for p, digest in initial_code.items()) or
            any(sha256_file(ROOT/p) != digest for p, digest in parent['model_file_hashes'].items())):
        raise ValueError('Real-pose comparison inputs changed during checking.')
    result = {'test': 'Original graph and normalization agreement on selected real cached pose windows; not accuracy',
              'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'status': 'passed',
              'parent_crop_sha256': parent_sha, 'numeric_cache': parent['numeric_cache'],
              'model_file_hashes': parent['model_file_hashes'], 'code_sha256': initial_code,
              'input_sha256': sha256_file(input_path), 'tfjs_version': reference['tfjs_version'], 'cases': checks,
              'cpu_score_absolute_tolerance': 1e-6, 'normalization_absolute_tolerance': 2e-5,
              'training_performed': False, 'production_database_modified': False, 'external_alerts': 'disabled',
              'limitations': ['First/last scored windows from each available interval/input mode are development representatives, not independent accuracy data.',
                              'Agreement checks the original graph and inspected normalization functions, not the checkpoint training dataset or reported 80%.',
                              'Similar fighting scores on reviewed walking and restaurant inputs remain a checkpoint/input validation issue; no threshold is tuned here.']}
    write_json(OUTPUT, result)
    print(f'Passed original TFjs / training-normalization checks on {len(checks)} real numeric windows.', flush=True)
    return result


if __name__ == '__main__':
    check()
