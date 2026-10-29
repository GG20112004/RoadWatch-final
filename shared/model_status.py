"""Plain-language model status for the dashboard, read from saved run reports (Claude, 20 Oct 2026).

Every number shown comes from a file written by training (report.json: validation) or by
edge.eval_video (test-*.json: the single frozen-test score). Nothing is recomputed or rounded up.
Status uses the project target (precision, recall and F1 all >= 0.90) and floor (all >= 0.80),
on the FROZEN TEST only; a model without a frozen-test score is "Not measured".
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET, FLOOR = .90, .80
RUNS = ROOT / 'artifacts/models/training/video_runs'

# Each entry: what the model does, where its evidence lives, and whether it can raise alarms.
MODELS = [
    {'key': 'accident-live', 'anomaly': 'Accident', 'name': 'accident.pt (YOLO, third-party)', 'role': 'Live alarms',
     'run': None, 'test': None,
     'note': 'Training data unknown. On 247 reviewed TAD validation clips it raised an alarm on 1 of 160 accidents.'},
    {'key': 'accident-video-2s', 'anomaly': 'Accident', 'name': 'R(2+1)D video model, 2 s', 'role': 'Superseded',
     'run': '20261019T162224260893Z', 'test': 'test-road-accident-test.json', 'test_label': 'Traffic-camera accident test (TAD)', 'note': 'First TAD candidate.'},
    {'key': 'accident-video-4s', 'anomaly': 'Accident', 'name': 'R(2+1)D video model, 4 s', 'role': 'Superseded',
     'run': '20261019T170505609852Z', 'test': 'test-road-accident-test.context4.json', 'test_label': 'Traffic-camera accident test (TAD)',
     'more_tests': [{'file': 'test-road-accident-street-test.json', 'label': 'Street accident test (new footage)'}],
     'note': 'Trained on traffic-camera footage only; flags busy pedestrian street scenes as accidents.'},
    {'key': 'fight-live', 'anomaly': 'Fight', 'name': 'Fight detector + classifier (ONNX, third-party)', 'role': 'Live alarms',
     'run': None, 'test': None, 'note': 'Publisher says trained on RWF-2000-derived data; no independent frozen-test score.'},
    {'key': 'fight-video-2s', 'anomaly': 'Fight', 'name': 'R(2+1)D video model, 2 s', 'role': 'Superseded',
     'run': '20261019T064927035614Z', 'test': 'test-road-fight-test.json', 'test_label': 'Street fight test (UCF-Crime)',
     'note': 'SCFD + reviewed UCF street fights.'},
]
EXTRA = ROOT / 'storage/model_status_extra.json'   # later candidates appended by the training log step

LIMITS = [
    'Scores come from small frozen tests (tens to a few hundred 2–4 s clips); one clip moves a percentage by about 0.5–2 points.',
    'Each frozen test was scored once per candidate, and every candidate (and threshold) was chosen on validation. Across candidates the fight test has been scored 3 times, the traffic-camera accident test 6 times and the street accident test 4 times, so the latest scores are slightly optimistic.',
    'Accident models have two frozen tests: traffic cameras (TAD, 187 clips) and street junctions / pedestrian streets (134 clips). The fight test is UCF-Crime street scenes (59 clips). Other camera types are untested.',
    'Falls, stopped vehicles, wrong-way, crowd risk and restricted zones use rules or experimental models without a frozen accuracy test.',
    'Mugging has no classifier. Stampede/crowd-crush risk is an uncalibrated index, not a probability.',
    'The possible-weapon detector is experimental: trained on staged university CCTV and checked on one held-out camera, with no frozen test. Live combined escalation is opt-in and only raises a review alarm after repeated detections and sustained elevated crowd state; it does not confirm a real weapon.',
    'Alarms are candidates for human review; emergency services are not connected.',
]


def _load(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def status_of(metrics):
    if not metrics:
        return 'Not measured'
    values = [metrics.get(k) for k in ('precision', 'recall', 'f1')]
    if any(v is None for v in values):
        return 'Not measured'
    if all(v >= TARGET for v in values):
        return 'Meets 90% target'
    if all(v >= FLOOR for v in values):
        return 'Below 90% target'
    return 'Below 80% floor'


def models(root=ROOT):
    entries = list(MODELS) + (_load(Path(root) / EXTRA.relative_to(ROOT)) or [])
    out = []
    for entry in entries:
        row = dict(entry)
        test_name = row.pop('test', None)  # entry field = test file name; row['test'] = its metrics
        extra_tests = row.pop('more_tests', [])  # further frozen tests: [{'file': ..., 'label': ...}]
        report = _load(Path(root) / RUNS.relative_to(ROOT) / entry['run'] / 'report.json') if entry.get('run') else None
        test = _load(Path(root) / RUNS.relative_to(ROOT) / entry['run'] / test_name) if test_name else None
        if report:
            cls = report['classes'][0]
            row['validation'] = report['selected_validation'][cls]
            row['selected_epoch'] = report['selected_epoch']
        if test:
            row['test'] = test['metrics']
            row['test_groups'] = test.get('source_groups')
            row['test_file'] = test['test']
        row['tests'] = []
        if test:
            row['tests'].append({'label': entry.get('test_label', 'Frozen test'), 'metrics': test['metrics'],
                                 'groups': test.get('source_groups')})
        for more in extra_tests:
            other = _load(Path(root) / RUNS.relative_to(ROOT) / entry['run'] / more['file'])
            if other:
                row['tests'].append({'label': more['label'], 'metrics': other['metrics'], 'groups': other.get('source_groups')})
        if row['tests']:
            # the headline shows the weakest frozen test, and the status follows the worst test
            weakest = min(row['tests'], key=lambda t: t['metrics']['f1'] or 0)
            row['test'], row['test_groups'], row['test_label'] = weakest['metrics'], weakest['groups'], weakest['label']
        order = ['Not measured', 'Below 80% floor', 'Below 90% target', 'Meets 90% target']
        statuses = [status_of(t['metrics']) for t in row['tests']] or ['Not measured']
        row['status'] = min(statuses, key=order.index)
        out.append(row)
    return out


def headline(rows):
    """Current candidate per anomaly for the one-line summary. Chosen by the 'current' flag (set when a model is
    selected on validation), never by comparing frozen-test scores, which would turn the test into a selector."""
    best = {}
    for row in rows:
        if 'test' in row and row.get('current'):
            best[row['anomaly']] = row
    for row in rows:  # anomalies with no flagged candidate: latest non-superseded scored model
        if 'test' in row and row['role'] != 'Superseded' and row['anomaly'] not in best:
            best[row['anomaly']] = row
    return best


def test_reuse_counts(root=ROOT):
    """Count existing result files only; never evaluate or choose a model."""
    counts = {'Street fight': 0, 'Traffic-camera accident': 0, 'Street accident': 0}
    for path in (Path(root) / RUNS.relative_to(ROOT)).glob('*/test-*.json'):
        saved = _load(path)
        if not isinstance(saved, dict) or not isinstance(saved.get('metrics'), dict):
            continue
        name = str(saved.get('test', '')).replace('\\', '/').rsplit('/', 1)[-1]
        if name == 'road-fight-test.json':
            counts['Street fight'] += 1
        elif name == 'road-accident-street-test.json':
            counts['Street accident'] += 1
        elif name in ('road-accident-test.json', 'road-accident-test.context4.json'):
            counts['Traffic-camera accident'] += 1
    return counts


WEAPON_RUNS = ROOT / 'artifacts/models/weapon'
VIDEO_NOTES = {}  # filled from <run>/video-review.json (Claude's visual notes on the three example videos)


def weapon_status(root=ROOT):
    """Latest experimental possible-weapon run: validation numbers and the three example-video checks."""
    runs = sorted(p.parent for p in (Path(root) / WEAPON_RUNS.relative_to(ROOT)).glob('*/report.json'))
    if not runs:
        return None
    run = runs[-1]
    report, selection = _load(run / 'report.json'), _load(run / 'threshold-selection.json')
    if not report or not selection:
        return None
    checks = _load(run / 'video-check.json') or {'videos': []}
    review = _load(run / 'video-review.json') or {}
    notes = review.get('videos', {})
    videos = []
    for v in checks['videos']:
        name = Path(v['video']).stem
        found = (f"boxes in {v['samples_with_box']} of {v['samples']} samples, candidates at "
                 + (', '.join(f'{t:.1f}s' for t in v['candidates_at']) or 'none'))
        videos.append({'name': name, 'summary': found + (' — ' + notes[name] if name in notes else ''),
                       'sheet': run / v['sheet']})
    return {'run': run, 'threshold': selection['selected_threshold'], 'validation': selection['selected'],
            'val_images': selection['val_images'], 'val_empty': selection['val_empty_images'],
            'limits': report['limits'], 'videos': videos,
            'key_frames': run / review['sheet'] if review.get('sheet') else None}
