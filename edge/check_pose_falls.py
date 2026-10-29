"""Measure the existing optional fall rule on cached publisher RGB sequences."""
from datetime import datetime,timezone
import json
import math
import statistics
import zipfile

from edge.compare_teammate_cadence import sampling_stride
from edge.evaluate_teammate_videos import model_hashes
from edge.live_monitor import LiveModels,TemporalWindow
from edge.prepare_detrac import write_json
from edge.prepare_urfall import MANIFEST,prepare,image_entries,decode_image
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from shared.scene_rules import SceneRules

OUTPUT = ROOT/'storage/teammate_evaluation/pose-fall-rule.json'
CODE = ('edge/check_pose_falls.py','edge/prepare_urfall.py','edge/live_monitor.py',
        'edge/scene_tracker.py','shared/scene_rules.py','edge/compare_teammate_cadence.py')
POLICIES = ('current-3.2fps','script-default-stride3')


def usable_pose(obj):
    pose = obj.get('keypoints')
    return bool(obj['class_name']=='person' and pose and len(pose)==17
                and sum(p[2]>=.3 for p in pose[5:])>=8
                and all(pose[i][2]>=.3 for i in (5,6,11,12)))


def observe(obj,size):
    row = {'track_id':obj['track_id'],'box':obj['box'],'usable_pose':usable_pose(obj)}
    if row['usable_pose']:
        pose = obj['keypoints']
        shoulder = [(pose[5][j]+pose[6][j])/2 for j in (0,1)]
        hip = [(pose[11][j]+pose[12][j])/2 for j in (0,1)]
        width,height = size
        row.update(torso_angle_from_vertical=math.degrees(math.atan2(abs(hip[0]-shoulder[0])*width,
                    abs(hip[1]-shoulder[1])*height)),hip_y=hip[1],keypoints=pose)
    return row


def replay(clip,models,policy):
    times = clip['source_times_seconds']
    stride = sampling_stride(1/statistics.median(b-a for a,b in zip(times,times[1:])),policy)
    window = TemporalWindow()
    window.fall_enabled = True
    rules = SceneRules(fall_enabled=True)
    samples,events = [],[]
    height,width = clip['size_hw']
    with zipfile.ZipFile(ROOT/clip['path']) as archive:
        entries = image_entries(archive,clip['sequence'])
        if len(entries)!=clip['frame_count'] or len(entries)!=len(times):
            raise ValueError('Prepared source frame count differs.')
        for index,(number,entry) in enumerate(entries):
            image = decode_image(archive,entry)
            if index%stride:
                continue
            timestamp = times[index]
            _,_,boxes = models.infer(image,window,timestamp)
            objects = [obj for obj in boxes if obj.get('track_id')]
            candidates = rules.update(timestamp,objects,(width,height))
            people = [observe(obj,(width,height)) for obj in objects if obj['class_name']=='person']
            for row in people:
                state = rules.tracks[row['track_id']]
                row.update(upright_anchor=state['upright'],horizontal_run=state['fall_run'])
            samples.append({'frame_number':number,'time_seconds':timestamp,'people':people})
            events.extend({key:e[key] for key in ('kind','track_id','start','end','reason')} for e in candidates)
            del image
    return {'id':clip['id'],'policy':policy,'source_sha256':clip['source_sha256'],
            'fall_reference':clip['labels']['fall'],'decoded_frames':len(entries),'sampled_frames':len(samples),
            'usable_person_observations':sum(p['usable_pose'] for s in samples for p in s['people']),
            'no_usable_pose_samples':sum(not any(p['usable_pose'] for p in s['people']) for s in samples),
            'fall_candidate':bool(events),'events':events,'samples':samples}


def check():
    import torch
    torch.set_num_threads(2)
    manifest = prepare()
    source_digest = sha256_file(MANIFEST)
    models_before = model_hashes()
    models_before['artifacts/models/road_pose_yolov8n.pt'] = sha256_file(ROOT/'artifacts/models/road_pose_yolov8n.pt')
    code = {p:sha256_file(ROOT/p) for p in CODE}
    models = LiveModels()
    rows = []
    for policy in POLICIES:
        for clip in manifest['clips']:
            print('Existing pose fall rule: '+clip['id']+' | '+policy,flush=True)
            row = replay(clip,models,policy)
            rows.append(row)
            print(json.dumps({k:row[k] for k in ('id','policy','usable_person_observations','no_usable_pose_samples','fall_candidate','events')}),flush=True)
    for p,digest in {**models_before,**code,**manifest['file_sha256']}.items():
        if sha256_file(ROOT/p)!=digest:
            raise ValueError('Model/code/source changed during pose-rule check.')
    if sha256_file(MANIFEST)!=source_digest:
        raise ValueError('Source manifest changed.')
    result = {'test':'Existing optional YOLO pose fall rule on reused academic development inputs',
              'checked_at_utc':datetime.now(timezone.utc).isoformat(),
              'manifest_sha256':source_digest,'model_file_hashes':models_before,'code_sha256':code,
              'clips':rows,'decoded_frames':sum(r['decoded_frames'] for r in rows),
              'sampled_frames':sum(r['sampled_frames'] for r in rows),
              'live_settings_modified':False,'training_performed':False,'camera_started':False,
              'production_database_modified':False,'external_alerts':'disabled',
              'limitations':['Same four already-consumed development sequences, not independent validation.',
                             'No candidate does not imply normal activity when usable poses are missing.',
                             'Person-session IDs are not verified identities; no street-generalization accuracy is claimed.']}
    write_json(OUTPUT,result)
    return result


if __name__=='__main__':
    check()
