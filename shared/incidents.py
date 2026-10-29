"""Group candidate samples into replay events and persist them idempotently."""
import hashlib
import json
import math
from pathlib import Path
import sqlite3
from contextlib import closing


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def group_candidates(samples, threshold, expected_interval, strict=False):
    """Group adjacent above-threshold samples; negative/unknown samples end events.

    These are detection groups, not confirmed physical incidents. A gap greater
    than 1.5 sampling intervals ends the group, even if both samples are positive.
    """
    if not 0 < threshold <= 1 or not math.isfinite(expected_interval) or expected_interval <= 0:
        raise ValueError('Invalid threshold or sample interval')
    groups = []
    current = []
    previous_time = None
    for sample in samples:
        timestamp = sample['time_seconds']
        score = sample['score']
        if not math.isfinite(timestamp) or timestamp < 0 or (previous_time is not None and timestamp <= previous_time):
            raise ValueError('Sample times must be finite, nonnegative and strictly increasing')
        if score is not None and (not math.isfinite(score) or not 0 <= score <= 1):
            raise ValueError('Scores must be finite values between zero and one, or missing')
        positive = score is not None and (score > threshold if strict else score >= threshold)
        gap = previous_time is not None and timestamp - previous_time > expected_interval * 1.5 + 1e-8
        if current and (not positive or gap):
            groups.append(current)
            current = []
        if positive:
            current.append(sample)
        previous_time = timestamp
    if current:
        groups.append(current)
    return groups


def make_events(samples, *, incident_type, source, source_sha256, camera_id, model_version,
                threshold, expected_interval, evidence, strict=False):
    events = []
    for group in group_candidates(samples, threshold, expected_interval, strict):
        identity = {'policy_version': 'consecutive-samples-v1', 'incident_type': incident_type,
                    'camera_id': camera_id, 'source_sha256': source_sha256,
                    'model_version': model_version, 'threshold': threshold,
                    'strict_threshold': strict, 'expected_interval': expected_interval,
                    'start_seconds': group[0]['time_seconds'], 'end_seconds': group[-1]['time_seconds']}
        event_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        events.append({'event_id': event_id, **identity, 'source': source,
                       'sample_count': len(group), 'maximum_model_score': max(row['score'] for row in group),
                       'score_meaning': 'Uncalibrated model score; not a confirmed incident probability',
                       'status': 'Candidate - needs review', 'mode': 'offline replay',
                       'location': None, 'location_status': 'Camera location not configured',
                       'time_meaning': 'Times relative to source video; actual occurrence time unknown',
                       'evidence': evidence, 'ledger_status': 'Not recorded on blockchain',
                       'emergency_request_status': 'Not submitted'})
    return events


def incident_schema(connection):
    connection.execute('CREATE TABLE IF NOT EXISTS incidents (event_id TEXT PRIMARY KEY, created_at_utc TEXT NOT NULL DEFAULT (strftime(\'%Y-%m-%dT%H:%M:%fZ\',\'now\')), payload_json TEXT NOT NULL)')


def persist_events(path, events):
    """Return newly inserted count. Existing rows and creation times are preserved."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    inserted = 0
    with closing(sqlite3.connect(path)) as connection, connection:
        incident_schema(connection)
        for event in events:
            cursor = connection.execute('INSERT OR IGNORE INTO incidents (event_id, payload_json) VALUES (?, ?)',
                                        (event['event_id'], json.dumps(event, sort_keys=True)))
            inserted += cursor.rowcount
        total = connection.execute('SELECT count(*) FROM incidents').fetchone()[0]
    return inserted, total
