"""Rule candidates use coordinate-only evidence and the existing incident store."""
import hashlib
import json
from pathlib import Path
import uuid

from shared.incidents import persist_events
from shared.live_incidents import render_evidence
from shared.traffic_rules import TYPES


class SceneEventRecorder:
    def __init__(self, root, database, camera, versions, location=None, config=None, mode='live camera'):
        self.root, self.database = Path(root), Path(database)
        self.camera, self.versions = camera, dict(versions)
        self.location, self.config = location, config
        if mode not in {'live camera', 'generated numeric replay', 'offline video replay'}:
            raise ValueError('Unknown scene evidence mode.')
        self.mode = mode
        self.session = uuid.uuid4().hex
        self.saved_count = 0

    def save(self, candidate, observed_at, source_size):
        policy = candidate.get('policy', 'scene-rules-v1')
        identity = {'policy': policy, 'session': self.session, 'camera': self.camera,
            'kind':candidate['kind'], 'track':candidate['track_id'], 'start':candidate['start']}
        identifier = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        # No source image is accepted. This is a single numeric observation at
        # confirmation, not a recording of the start frame or a pre/post clip.
        sample = {'time_seconds':candidate['end'], 'source_size':source_size,
            'boxes':[{'box':obj['box'], 'kind':'Tracked object'} for obj in candidate.get('objects', [candidate['object']])]}
        content = render_evidence([sample])
        path = self.root/'storage/evidence'/f'scene_{identifier}.gif'
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.read_bytes() != content:
            raise ValueError('Existing scene evidence differs; refusing overwrite.')
        if not path.exists():
            path.write_bytes(content)
        event = {'event_id':identifier, 'incident_type':{**TYPES, 'intrusion':'Suspected restricted-zone intrusion', 'fall':'Possible fall', 'fight':'Suspected fight'}[candidate['kind']],
            'camera_id':self.camera, 'mode':self.mode, 'start_seconds':candidate['start'], 'end_seconds':candidate['end'],
            'sample_count':candidate.get('sample_count', 2), 'maximum_model_score':1.0, 'score_meaning':'Rule satisfied (binary), not a model confidence or incident probability',
            'status':'Candidate - needs review', 'track_id':candidate['track_id'], 'rule_reason':candidate['reason'],
            'model_version':self.versions.get('objects','unknown')+';'+(self.versions.get('pose','unknown')+';' if candidate['kind']=='fall' else '')+policy, 'scene_config':self.config,
            'location':self.location, 'observed_start_utc':None, 'observed_end_utc':observed_at,
            'time_meaning':{'live camera': 'Relative camera session time', 'generated numeric replay': 'Relative generated sequence time', 'offline video replay': 'Relative source video time'}[self.mode]+'; UTC timestamp records processing at confirmation, not event onset',
            'evidence':{'path':str(path.relative_to(self.root)), 'sha256':hashlib.sha256(content).hexdigest(),
                'kind':'Blank-canvas object boxes at rule confirmation', 'coverage':'One coordinate-only confirmation observation; no source pixels or pre/post footage'},
            'ledger_status':'Not recorded on blockchain', 'emergency_request_status':'Not submitted'}
        if 'risk_index' in candidate:
            event['risk_index'] = candidate['risk_index']
            event['risk_meaning'] = 'Unvalidated prototype index (0–100), not a probability or measured accuracy.'
            event['tracked_objects'] = [[obj['track_id'], obj['class_name']] for obj in candidate['objects']]
            event['tracking_context_meaning'] = 'Objects observed at rule confirmation; identities and incident are unverified.'
        if policy == 'teammate-movenet-cnn-lstm-v1':
            event['maximum_model_score'] = candidate['model_score']
            event['score_meaning'] = 'Uncalibrated teammate CNN–LSTM softmax score; not measured accuracy or incident probability'
            event['class_scores'] = candidate['class_scores']
            event['model_version'] = self.versions.get('teammate', 'unknown') + ';' + policy
            event['rule_reason'] = candidate['reason']
            event['evidence']['kind'] = 'Blank-canvas tracked person box at model confirmation'
        inserted, _ = persist_events(self.database,[event])
        self.saved_count += inserted
        return event
