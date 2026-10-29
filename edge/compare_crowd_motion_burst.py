"""Offline native-frame optical flow with thresholds fitted to normal clips only."""
from collections import deque
import json
import math
import cv2
import numpy as np

from edge.prepare_detrac import write_json
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from shared.traffic_evaluation import REPORT,load_manifest,report_is_current
from shared.traffic_rules import foot,in_area
from shared.crowd_reference import assess_crowd_events
from shared.motion_burst import MotionBurst


def features(clip,row):
    path=ROOT/clip['path']
    if sha256_file(path)!=clip['source_sha256']:raise ValueError('Source fingerprint changed.')
    capture=cv2.VideoCapture(str(path));fps=capture.get(5)
    output=[];previous=None;objects=[];counts=deque();frames=0
    try:
        if not capture.isOpened() or not math.isfinite(fps) or fps<=0:
            raise ValueError('A readable video and finite positive frame rate are required.')
        if row['status']!='complete' or any('objects' not in s for s in row['samples']):
            raise ValueError('Complete saved numeric observations are required.')
        if clip.get('source_clock_path'):
            raise ValueError('This experiment requires native constant-rate capture timestamps.')
        boxes_by_frame={round(s['time_seconds']*fps):s['objects'] for s in row['samples']}
        while True:
            ok,image=capture.read()
            if not ok:break
            time=frames/fps
            width=min(320,image.shape[1]);height=round(image.shape[0]*width/image.shape[1])
            gray=cv2.cvtColor(cv2.resize(image,(width,height)),cv2.COLOR_BGR2GRAY)
            speed=None
            people=[o for o in objects if o['class_name']=='person' and in_area(foot(o),clip['config']['crowd_zone'])]
            if previous is not None and len(people)>=3:
                flow=cv2.calcOpticalFlowFarneback(previous,gray,None,.5,3,15,3,5,1.2,0)
                rectangles=[];mask=np.zeros(gray.shape,np.uint8)
                for obj in people:
                    a,b,c,d=obj['box'];x1=max(0,int(a*width));x2=min(width,math.ceil(c*width))
                    y1=max(0,int(b*height));y2=min(height,math.ceil(d*height))
                    if x2>x1 and y2-y1>=6:
                        rectangles.append((x1,y1,x2,y2));mask[y1:y2,x1:x2]=1
                background=flow[mask==0]
                if len(background)>=gray.size*.2:
                    drift=np.median(background,axis=0)
                    # Large background displacement or a shot transition is
                    # unavailable data, never a crowd-motion reassurance.
                    if np.linalg.norm(drift)<=1 and np.mean(cv2.absdiff(previous,gray))<=30:
                        magnitude=np.linalg.norm(flow-drift,axis=2)
                        speeds=[float(np.quantile(magnitude[y1:y2,x1:x2],.9))*fps/(y2-y1)
                                for x1,y1,x2,y2 in rectangles]
                        if len(speeds)>=3:speed=float(np.median(speeds))
            if frames in boxes_by_frame:objects=boxes_by_frame[frames]
            count=sum(o['class_name']=='person' and in_area(foot(o),clip['config']['crowd_zone']) for o in objects)
            counts.append((time,count))
            while counts and time-counts[0][0]>.7:counts.popleft()
            output.append({'time':time,'speed':speed,'recent_people':max(n for _,n in counts)})
            previous=gray;frames+=1
    finally:capture.release()
    if frames!=row['decoded_frames'] or sha256_file(path)!=clip['source_sha256']:
        raise ValueError('Incomplete frame decoding or source changed during flow analysis.')
    return output


def compare():
    manifest=load_manifest();report=json.loads(REPORT.read_text())
    if not report_is_current(report,manifest):raise ValueError('Refresh the numeric-track report first.')
    clips=[c for c in manifest['clips'] if c['config']['crowd_enabled']]
    traces={c['id']:features(c,next(r for r in report['clips'] if r['id']==c['id'])) for c in clips}
    # Calibrate scene-specific motion from normal controls, never escape frames.
    thresholds={}
    for clip in clips:
        if clip['labels']['crowd'] is not False:continue
        key=clip.get('display_name','walking-review').split(' — ')[0]
        values=[s['speed'] for s in traces[clip['id']] if s['speed'] is not None]
        if not values:raise ValueError('Normal calibration lacks usable optical flow.')
        thresholds[key]={'threshold':max(.7,3*float(np.quantile(values,.9))),
                         'normal_clip':clip['id'],'normal_motion_p90':float(np.quantile(values,.9))}
    results=[]
    for clip in clips:
        key=clip.get('display_name','walking-review').split(' — ')[0]
        cfg=thresholds[key];rule=MotionBurst(cfg['threshold']);events=[]
        for sample in traces[clip['id']]:
            event=rule.update(sample['time'],sample['speed'],sample['recent_people'])
            if event:events.append(event)
        results.append({'id':clip['id'],'reference_label':clip['labels']['crowd'],'calibration':cfg,
            'timing':assess_crowd_events(clip,events),'samples':traces[clip['id']],
            'maximum_speed':max((s['speed'] for s in traces[clip['id']] if s['speed'] is not None),default=None)})
    output={'test':'Offline optical-flow motion-burst development experiment; not live stampede detection',
        'source_report_sha256':sha256_file(REPORT),'calibration_scope':'Normal controls only; scene-specific development thresholds.',
        'parameters':{'normal_quantile':.9,'motion_multiplier':3,'minimum_body_heights_per_second':.7,
                      'minimum_people_recently_visible':8,'recent_count_seconds':.7,'confirmation_seconds':.6},
        'summary':{'escape_intervals':sum(c['reference_label'] is True for c in results),
            'escape_windows_detected':sum(c['timing']['escape_window_detected'] is True for c in results),
            'escape_warnings_not_raised':sum(c['timing']['escape_warning_not_raised'] for c in results),
            'uncertain_onset_warnings':sum(c['timing']['onset_uncertain_warning'] for c in results),
            'early_or_normal_false_warnings':sum(c['timing']['early_or_normal_false_warnings'] for c in results)},
        'clips':results,'code_sha256':{p:sha256_file(ROOT/p) for p in ('edge/compare_crowd_motion_burst.py',
                                     'shared/motion_burst.py','shared/crowd_reference.py')},
        'live_policy_modified':False,'camera_started':False,'external_alerts':'disabled','browser_sound_played':False,
        'limitations':['Staged escape is not confirmed crowd crush or stampede risk.',
            'Normal controls used for calibration are not independent negatives.',
            'All UMN intervals are from one source montage and have coarse onset bounds.',
            'Body-height-normalised optical flow is not physical speed or calibrated probability.',
            'Crowd dance, sports, shadows, camera shake and lighting changes require further tests.']}
    write_json(ROOT/'storage/traffic_diagnostics/crowd-motion-burst-comparison.json',output)
    print(json.dumps(output['summary'],indent=2));return output


if __name__=='__main__':compare()
