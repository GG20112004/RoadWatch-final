"""Real saved-video scene inference plus local service routing in a temporary DB."""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile

import cv2

from edge.live_monitor import LiveModels, TemporalWindow
from shared.evaluation import ROOT
from shared.scene_rules import SceneRules, scene_context
from shared.scene_events import SceneEventRecorder
from shared.review import acknowledge
from shared.simulated_response import create_simulated_request, list_simulated_requests


def main():
    models = LiveModels()
    sources = [('Walking',ROOT/'data/evaluation/walking-review.mp4',True),
               ('Road vehicles',ROOT/'data/evaluation/accident-gallery-02.mp4',False)]
    summaries = []
    with tempfile.TemporaryDirectory(prefix='road-scene-check-') as directory:
        root = Path(directory)
        database = root/'storage/incidents.sqlite3'
        for name, source, fall_enabled in sources:
            capture = cv2.VideoCapture(str(source))
            window = TemporalWindow(); window.fall_enabled = fall_enabled
            rules = SceneRules(zone={'rectangle':[0.,0.,1.,1.],'classes':['person','car','bus','truck','bicycle','motorcycle']},fall_enabled=fall_enabled)
            recorder = SceneEventRecorder(root,database,name,models.versions,{'label':'Scene test location'}, {'zone':rules.zone,'fall_enabled':fall_enabled})
            observed = datetime.now(timezone.utc).isoformat()
            peak_people = peak_vehicles = overlap_observations = pose_people = processed = 0
            ids = set(); seen = {}; repeated = 0
            try:
                if not capture.isOpened(): raise RuntimeError('Test source unavailable.')
                fps = capture.get(cv2.CAP_PROP_FPS)
                stride = max(1,round(fps/3.2))
                for index in range(stride*30):
                    ok, frame = capture.read()
                    if not ok: break
                    if index % stride:
                        del frame
                        continue
                    timestamp = index/fps
                    accident, fight, boxes = models.infer(frame,window,timestamp)
                    objects = [obj for obj in boxes if obj.get('track_id')]
                    context = scene_context(objects)
                    candidates = rules.update(timestamp,objects,(frame.shape[1],frame.shape[0]))
                    source_size = (frame.shape[1],frame.shape[0])
                    del frame
                    peak_people = max(peak_people,context['people']); peak_vehicles = max(peak_vehicles,context['vehicles'])
                    overlap_observations += bool(context['overlap_pairs'])
                    pose_people += sum(bool(obj.get('keypoints')) for obj in objects)
                    for obj in objects:
                        ids.add(obj['track_id'])
                        repeated += obj['track_id'] in seen
                        seen[obj['track_id']] = timestamp
                    for candidate in candidates:
                        event = recorder.save(candidate,observed,source_size)
                        acknowledge(database,event['event_id'],'Scene test reviewer')
                        create_simulated_request(database,event['event_id'],'Scene test reviewer',request_type='police' if candidate['kind']=='intrusion' else 'ambulance')
                    processed += 1
            finally:
                capture.release()
            summaries.append({'source':name,'sampled_frames':processed,'peak_people':peak_people,'peak_vehicles':peak_vehicles,
                'distinct_track_ids':len(ids),'repeated_id_observations':repeated,'frames_with_overlapping_tracks':overlap_observations,
                'pose_person_observations':pose_people,'scene_candidates':recorder.saved_count})
            print(name, summaries[-1],flush=True)
        requests = list_simulated_requests(database)
        result = {'test':'Actual pretrained object/pose inference on saved videos; local zone rule and simulated routing',
            'fixture_selection':'Initial head-on clip first 30 samples yielded zero tracked vehicles; the rear-end clip was selected after a visibility probe for this integration check. This is not a randomly sampled accuracy benchmark.',
            'model_versions':models.versions,'sources':summaries,'temporary_police_alerts':sum(r['request_type']=='police' for r in requests),
            'temporary_ambulance_requests':sum(r['request_type']=='ambulance' for r in requests),
            'production_database_modified':False,'external_contacted':False,'source_frames_saved':False,
            'limitations':'Full-image zone is an artificial integration fixture, not a real restricted road area. No person/vehicle, tracking, fall, intrusion or collision accuracy measured. Repeated IDs do not establish correct identity; overlap cannot prove physical contact.'}
        assert summaries[0]['peak_people'] >= 2 and summaries[1]['peak_vehicles'] >= 2
        assert summaries[0]['pose_person_observations'] > 0
        assert all(not r['external_contacted'] for r in requests)
    output = ROOT/'storage/scene_pipeline_check.json'
    output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2),flush=True)
    print('Results:',output)


if __name__ == '__main__':
    main()
