"""Paired numeric replay of existing and torso-scaled fall rules."""
from datetime import datetime,timezone
import json
import statistics

from edge.compare_teammate_cadence import sampling_stride
from edge.check_pose_falls import OUTPUT as BASELINE
from edge.prepare_urfall import MANIFEST
from edge.prepare_detrac import write_json
from shared.evaluation import ROOT
from shared.experimental_fall_rules import TorsoFallRules
from shared.incidents import sha256_file
from shared.scene_rules import SceneRules

OUTPUT = ROOT/'storage/teammate_evaluation/pose-fall-comparison.json'
CODE = ('edge/compare_pose_falls.py','shared/experimental_fall_rules.py','shared/scene_rules.py')


def validate_pose_cache(row,clip):
    times = clip['source_times_seconds']
    stride = sampling_stride(1/statistics.median(b-a for a,b in zip(times,times[1:])),row['policy'])
    expected = [(i+1,times[i]) for i in range(0,len(times),stride)]
    actual = [(s['frame_number'],s['time_seconds']) for s in row['samples']]
    if (row['decoded_frames']!=clip['frame_count'] or row['sampled_frames']!=len(expected)
            or actual!=expected or row['fall_reference']!=clip['labels']['fall']):
        raise ValueError('Pose cache is incomplete or differs from source clocks/reference labels.')


def paired_replay(row,size):
    baseline,experiment = SceneRules(fall_enabled=True),TorsoFallRules()
    events = {'baseline':[],'torso_experiment':[]}
    trace = []
    for sample in row['samples']:
        objects = [{'track_id':p['track_id'],'box':p['box'],'class_name':'person',
                    'keypoints':p.get('keypoints')} for p in sample['people']]
        timestamp = sample['time_seconds']
        for name,rules in (('baseline',baseline),('torso_experiment',experiment)):
            candidates = rules.update(timestamp,objects,size)
            events[name].extend({key:e[key] for key in ('kind','track_id','start','end','reason')} for e in candidates)
        trace.append({'time_seconds':timestamp,
            'baseline_horizontal_run':max((s['fall_run'] for s in baseline.tracks.values()),default=0),
            'experimental_horizontal_run':max((s['fall_run'] for s in experiment.tracks.values()),default=0)})
    if events['baseline'] != row['events']:
        raise ValueError('Numeric pose cache failed to reproduce the existing rule.')
    result = {key:row[key] for key in ('id','policy','fall_reference','source_sha256','usable_person_observations','no_usable_pose_samples')}
    result.update(events=events,trace=trace)
    return result
    

def compare():
    baseline = json.loads(BASELINE.read_text(encoding='utf-8'))
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if sha256_file(MANIFEST)!=baseline['manifest_sha256']:
        raise ValueError('Fall source manifest differs.')
    for name,digest in {**baseline['model_file_hashes'],**baseline['code_sha256'],**manifest['file_sha256']}.items():
        if sha256_file(ROOT/name)!=digest:
            raise ValueError('Source/model/code differs from pose cache.')
    rows = []
    for row in baseline['clips']:
        clip = next(c for c in manifest['clips'] if c['id']==row['id'])
        if row['source_sha256'] != clip['source_sha256']:
            raise ValueError('Paired source fingerprints differ.')
        validate_pose_cache(row,clip)
        height,width = clip['size_hw']
        result = paired_replay(row,(width,height))
        rows.append(result)
        print(json.dumps({'id':row['id'],'rate':row['policy'],
                          'baseline':result['events']['baseline'],'experiment':result['events']['torso_experiment']}),flush=True)
    result = {'test':'Offline paired torso-scale comparison on already-consumed pose development observations',
              'checked_at_utc':datetime.now(timezone.utc).isoformat(),'manifest_sha256':sha256_file(MANIFEST),
              'baseline_report_sha256':sha256_file(BASELINE),'code_sha256':{p:sha256_file(ROOT/p) for p in CODE},
              'parameters':{'scale':'Shoulder-midpoint to hip-midpoint Euclidean pixel length, converted to source-height units.',
                            'minimum_torso_pixels':12,'drop_ratio':.35,'upright_angle_below':35,'horizontal_angle_above':60,
                            'confirmation_observations':2,'maximum_sample_gap':.7,'anchor_maximum_age':1.5},
              'clips':rows,'baseline_reproduced':True,'live_settings_modified':False,'checkpoint_modified':False,
              'training_performed':False,'external_alerts':'disabled',
              'limitations':['The changed normalization increases sensitivity; the same numeric 0.35 is not the same physical threshold.',
                             'The experiment is motivated and tested on these four reused development inputs, not independently validated.',
                             'Normal lying, bending, exercise, occlusion, camera motion and crowded identities need separate controls.',
                             'Both rules still depend on camera-session IDs and reliable poses; faster sampling is offline.']}
    write_json(OUTPUT,result)
    return result


if __name__=='__main__':
    compare()
