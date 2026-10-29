"""Compare a crowd-motion hypothesis using saved numeric tracks, never live alarms."""
import json
import cv2

from edge.prepare_detrac import write_json
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from shared.traffic_evaluation import REPORT,load_manifest,report_is_current
from shared.traffic_rules import TrafficRules
from shared.crowd_motion_experiment import AxialCrowdExperiment
from shared.crowd_reference import assess_crowd_events


def compare():
    manifest=load_manifest()
    report=json.loads(REPORT.read_text(encoding='utf-8'))
    if not report_is_current(report,manifest):
        raise ValueError('Rerun the video evaluation before this numeric comparison.')
    results=[]
    for clip in manifest['clips']:
        if not clip['config']['crowd_enabled']:
            continue
        row=next(c for c in report['clips'] if c['id']==clip['id'])
        if row['status']!='complete' or any('objects' not in s for s in row['samples']):
            raise ValueError('Complete saved numeric tracks are required.')
        capture=cv2.VideoCapture(str(ROOT/clip['path']))
        try:
            size=(capture.get(cv2.CAP_PROP_FRAME_WIDTH),capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        finally:
            capture.release()
        models={'current':TrafficRules(clip['config']),'axial_experiment':AxialCrowdExperiment(clip['config'])}
        events={name:[] for name in models};peaks=dict.fromkeys(models,0.);samples=[]
        for sample in row['samples']:
            indices={}
            for name,rules in models.items():
                candidates,status=rules.update(sample['time_seconds'],sample['objects'],size)
                events[name].extend({'confirmed_at':c['end'],'index':c['risk_index']} for c in candidates if c['kind']=='crowd')
                index=status['crowd']['index'];indices[name]=index
                if index is not None:peaks[name]=max(peaks[name],index)
            samples.append({'time':sample['time_seconds'],**indices})
        results.append({'id':clip['id'],'reference_label':clip['labels']['crowd'],
                        'source_group':clip['source_group'],'onset_bounds':clip.get('crowd_onset_bounds'),
                        'events':events,'timing':{name:assess_crowd_events(clip,found) for name,found in events.items()},
                        'peak_indices':peaks,'samples':samples})
    output={'test':'Offline saved-track crowd hypothesis comparison; not trained or validated',
        'source_report_sha256':sha256_file(REPORT),'source_manifest_sha256':report['manifest_sha256'],
        'changed_feature':'Directional vector cancellation replaced by doubled-angle axial dispersion.',
        'unchanged':'Count/growth weights, coverage checks, configured threshold and 2s confirmation.',
        'clips':results,'live_crowd_policy_changed':False,'browser_sound_played':False,'external_alerts':'disabled',
        'code_sha256':{p:sha256_file(ROOT/p) for p in ('edge/check_crowd_motion.py',
                       'shared/crowd_motion_experiment.py','shared/crowd_reference.py')},
        'summary':{name:{'escape_intervals':sum(c['reference_label'] is True for c in results),
                         'escape_windows_detected':sum(c['timing'][name]['escape_window_detected'] is True for c in results),
                         'escape_warnings_not_raised':sum(c['timing'][name]['escape_warning_not_raised'] for c in results),
                         'uncertain_onset_warnings':sum(c['timing'][name]['onset_uncertain_warning'] for c in results),
                         'early_or_normal_false_warnings':sum(c['timing'][name]['early_or_normal_false_warnings'] for c in results)}
                   for name in ('current','axial_experiment')},
        'limitations':['Staged escape examples are from one source compilation; reviewed developmental intervals are not a reserved test.',
                       'Opposed head-on streams also have low axial dispersion; this alternative can miss hazardous motion.',
                       'No ground calibration or crowd-crush probability is supplied.']}
    write_json(ROOT/'storage/traffic_diagnostics/crowd-motion-comparison.json',output)
    print(json.dumps(output['summary'],indent=2))
    return output


if __name__=='__main__':compare()
