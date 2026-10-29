"""Read saved numeric traces for presentation. Never infer missing scores."""
import json
import math
from pathlib import Path
from shared.incidents import sha256_file

ROOT = Path(__file__).resolve().parents[1]


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def safe_local_file(relative, root=ROOT, allowed=None):
    """Stored references must remain inside the explicitly allowed local folder."""
    root = Path(root).resolve()
    path = (root / str(relative).replace('\\', '/')).resolve()
    boundary = (root / allowed).resolve() if allowed else root
    return path if path.is_relative_to(boundary) and path.is_file() else None


def numeric_series(rows, time_key, score_key):
    result = []
    for row in rows:
        t, score = row.get(time_key), row.get(score_key)
        if not isinstance(t, (float, int)) or not math.isfinite(t) or t < 0:
            continue
        if score is not None and (not isinstance(score, (float, int)) or not math.isfinite(score) or not 0 <= score <= 1):
            continue
        result.append({'Seconds': float(t), 'Model score': score})
    return result


def alert_series(event, root=ROOT, workers=()):
    """Match actual session/source and model; a peak alone is never a timeline."""
    kind = {'Suspected accident': 'accident', 'Suspected fight': 'fight'}.get(event.get('incident_type'))
    if kind is None:
        return [], 'This rule alert has no retained model-score trace.'
    for worker in workers:
        recorder = getattr(worker, 'recorder', None)
        if (event.get('tracker_session') and event['tracker_session'] == getattr(recorder, 'session_id', None)
                and event.get('camera_id') == getattr(worker, 'name', None)
                and event.get('model_version') == getattr(getattr(worker, 'models', None), 'versions', {}).get(kind)):
            rows = numeric_series(worker.snapshot().get('history', []), 'elapsed_seconds', kind + '_score')
            if rows:
                return rows, 'Retained samples from this camera session; bounded history may omit older samples.'
    # Legacy imported alerts have an original saved smoke report, not per-alert traces.
    path = safe_local_file(event.get('source', ''), root)
    report = read_json(Path(root) / f'storage/evidence/{kind}_smoke.json')
    if not path or not isinstance(report, dict) or not event.get('source_sha256'):
        return [], 'Score-over-time samples were not retained for this alert. Its peak is not a timeline.'
    summary = report.get('summary', {})
    report_source = safe_local_file(summary.get('source', ''), root)
    digest = summary.get('model_sha256')
    model_matches = bool(digest and digest in event.get('model_version', ''))
    if report_source != path or not model_matches or sha256_file(path) != event['source_sha256']:
        return [], 'No saved trace with a matching source fingerprint and model identifier was found.'
    rows = numeric_series(report.get('frames' if kind == 'accident' else 'windows', []),
                          'time_seconds', 'max_score' if kind == 'accident' else 'fight_score')
    return rows, 'Original saved source trace; covers the whole smoke run, not just the selected alert.'


def saved_demo_trace(digest, versions, root=ROOT):
    """Read a previously completed replay, matching source AND recorded model versions."""
    folder = Path(root) / 'storage/integration/road-video-check'
    for path in sorted(folder.glob('*/report.json'), reverse=True):
        report = read_json(path)
        if (isinstance(report, dict) and report.get('status') == 'Replay complete'
                and report.get('source_sha256') == digest and report.get('model_versions') == versions):
            return report.get('model_score_samples', []), path
    return [], None
