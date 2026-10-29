"""All available road-video checks, with explicit unavailable/unsupported states.

Reference anomaly labels never enter inference. Scene configuration describes
the camera geometry, not the expected result. Model/rule thresholds are unchanged.
"""
from datetime import datetime,timezone
import json
import math
from pathlib import Path

from edge.anomaly_video_check import AnomalyVideoWorker,AnomalyVideoCheck,CAMERA
from edge.live_monitor import LiveModels
from edge.video_zone_check import ROOT,validate_input
from shared.live_incidents import LiveIncidentRecorder
from shared.scene_events import SceneEventRecorder
from shared.scene_rules import SceneRules,scene_context
from shared.traffic_rules import TrafficRules,validate_traffic_config
from shared.incidents import sha256_file

DIRECTORY=ROOT/'storage/integration/road-video-check'
MAX_SOURCE_BYTES=4*1024**3


def road_profile(clip,root=ROOT):
    """Known camera geometry only; defaults never assert restriction or direction."""
    config={'traffic':validate_traffic_config({'fixed_camera':True,'crowd_enabled':True}),
            'fall_enabled':True,'zone':None,'teammate_enabled':False,'video_accident_enabled':False,'weapon_enabled':False,
            'basis':'Full image crowd monitoring and experimental pose falls. Direction, moving lane and genuine restriction are unknown.',
            'source_clock':None}
    source=clip.get('source_path','')
    manifest=json.loads((root/'data/evaluation/traffic_rules_manifest.json').read_text())
    match=next((r for r in manifest['clips'] if r['path']==source and r.get('config_reviewed')),None)
    if match:
        config['traffic']=validate_traffic_config({**match['config'],'crowd_enabled':True})
        config['basis']=match.get('configuration_basis','Previously reviewed fixed-camera geometry.')
        if match.get('source_clock_path'):
            clock=root/match['source_clock_path']
            if sha256_file(clock)!=match['source_clock_sha256']:raise ValueError('Original capture clock changed.')
            # The viewing MP4 was re-encoded at 30fps. Map its elapsed frame
            # time back to the original camera timestamps before motion rules.
            import cv2
            capture=cv2.VideoCapture(str(root/source));original_fps=capture.get(cv2.CAP_PROP_FPS);capture.release()
            times=json.loads(clock.read_text())['source_timestamps_ms']
            config['source_clock']={'timestamps':[(t-times[0])/1000 for t in times],
                                    'fps':original_fps,'sha256':match['source_clock_sha256']}
    elif source.endswith('njit-stopped-road.mp4'):
        # Far carriageway strip; excludes near moving lane and roadside land.
        config['traffic']=validate_traffic_config({'fixed_camera':True,'crowd_enabled':True,
            'stalled_enabled':True,'lane':[.03,.23,.68,.72]})
        config['basis']='AI-assisted highway carriageway region; 10s stationary rule. Publisher overlays retained; not breakdown proof.'
    interval=clip.get('source_interval_seconds')
    if source and clip.get('source_sha256') and interval and (root/source).is_file():
        # Library clips are re-encoded viewing excerpts. Re-encoding degraded tracking enough
        # to lose the OTA wrong-way confirmation, so detection reads the original source over
        # the excerpt's interval; the viewing copy is still what the dashboard plays.
        config['detection_source']={'path':source,'sha256':clip['source_sha256'],
                                    'interval':[float(interval[0]),float(interval[1])]}
    return config


def detection_input(path,digest,profile,root=ROOT):
    """Resolve the file actually analysed: the verified original source, else the viewing copy."""
    source=profile.get('detection_source')
    if not source:return path,digest,None,'Viewing copy (no original source recorded)'
    original=(Path(root)/source['path']).resolve()
    if not original.is_relative_to(Path(root).resolve()/'data') or original.suffix.lower() not in {'.mp4','.mov'}:
        raise ValueError('Original source path escaped the project data folder.')
    if not original.is_file() or not 0<original.stat().st_size<=MAX_SOURCE_BYTES:
        return path,digest,None,'Viewing copy (original source missing or too large)'
    if sha256_file(original)!=source['sha256']:raise ValueError('Original source differs from its recorded fingerprint.')
    start,end=source['interval']
    if not 0<=start<end:raise ValueError('Invalid original source interval.')
    return original,source['sha256'],(start,end),'Original source over the viewing excerpt interval'


def current_verdict(status,rows,alerts):
    if status=='Video check failed':return 'Analysis failed — no reliable verdict'
    if alerts:return 'Possible anomaly detected — needs review'
    if status=='Replay complete':return 'No anomaly detected by enabled checks — misses remain possible'
    if status=='Stopped before completion':return 'Analysis stopped — incomplete verdict'
    if not rows:return 'Waiting for detection samples'
    return 'No confirmed anomaly detected so far — analysis running'


class RoadVideoWorker(AnomalyVideoWorker):
    def __init__(self,*args,profile,rule_recorder,**kwargs):
        super().__init__(*args,**kwargs)
        self.profile=profile;self.rule_recorder=rule_recorder
        self.latest.update(rule_report={},scene_context={},coverage={},rule_candidates=0)
        self.pose_samples=0
        # Optional offline 4 s video accident candidate (edge.video_accident); never alarms.
        self.video_accident=None;self.video_candidates=[];self.video_run=0;self.video_peak=None
        # Optional EXPERIMENTAL possible-weapon detector (edge.weapon_detector); never alarms.
        self.weapon=None

    def configure_window(self,window):
        window.fall_enabled=self.profile['fall_enabled']
        window.teammate_enabled=self.profile['teammate_enabled']

    def source_timestamp(self,index,fps):
        clock=self.profile.get('source_clock')
        if not clock:return index/fps
        position=index/fps*clock['fps'];left=min(len(clock['timestamps'])-1,int(position))
        right=min(left+1,len(clock['timestamps'])-1)
        return clock['timestamps'][left]+(position-left)*(clock['timestamps'][right]-clock['timestamps'][left])

    def make_rules(self):
        return SceneRules(self.profile['zone'],self.profile['fall_enabled']),TrafficRules(self.profile['traffic'])

    def process_sample(self,frame,window,rules,gate,timestamp,observed):
        accident,fight,boxes=self.models.infer(frame,window,timestamp)
        size=(frame.shape[1],frame.shape[0]);objects=[b for b in boxes if b.get('track_id')]
        scene,traffic=rules
        candidates=scene.update(timestamp,objects,size)
        traffic_candidates,report=traffic.update(timestamp,objects,size)
        candidates.extend(traffic_candidates);candidates.extend(window.human_candidates)
        for candidate in candidates:self.rule_recorder.save(candidate,observed,size)
        self.scene_recorder.record(time_seconds=timestamp,observed_at_utc=observed,
            accident_score=accident,fight_score=fight,boxes=boxes,source_size=size)
        alerts=gate.update(timestamp,CAMERA,accident,fight,candidates)
        video=self.video_accident.update(frame,timestamp) if self.video_accident else None
        if video is not None:
            self.video_peak=video if self.video_peak is None else max(self.video_peak,video)
            self.video_run=self.video_run+1 if video>=self.video_accident.threshold else 0
            if self.video_run==2:  # same two-consecutive-sample rule as accident.pt; one per episode
                self.video_candidates.append({'clock':round(timestamp,3),'score':round(video,4)})
        weapon,weapon_boxes=self.weapon.update(frame,timestamp) if self.weapon else (None,[])
        boxes=list(boxes)+weapon_boxes  # drawn and saved as 'possible weapon'; not passed to the alarm gate
        usable=sum(bool(o.get('keypoints')) and len(o['keypoints'])==17 and
                   sum(p[2]>=.3 for p in o['keypoints'][5:])>=8 and
                   all(o['keypoints'][i][2]>=.3 for i in (5,6,11,12)) for o in objects if o['class_name']=='person')
        self.pose_samples+=bool(usable)
        coverage={'accident':'Scoring' if accident is not None else 'Unavailable',
            'fight':'Scoring' if fight is not None else 'Temporal warm-up / unavailable',
            'fall':'Experimental pose rule; reliable poses observed' if usable else 'Insufficient reliable poses in current sample',
            'stopped_vehicle':'Stationary timer in configured lane' if self.profile['traffic']['stalled_enabled'] else 'Not assessed — moving lane not configured',
            'wrong_way':'Trajectory rule in configured lane' if self.profile['traffic']['wrong_way_enabled'] else 'Not assessed — expected lane direction not configured',
            'crowd_risk':report['crowd']['status']+'; index is not stampede probability',
            'restricted_zone':'Configured boundary rule; permission not inferred' if self.profile['zone'] else 'Not assessed — no genuine restriction configured',
            'mugging':'Not assessed — no validated mugging classifier',
            'video_accident':'Offline 4 s video candidate scoring; not routed to alarms' if video is not None else 'Not run (offline option off)',
            'possible_weapon':'Experimental detector; boxes shown, never alarms' if weapon is not None else 'Not run (experimental option off)'}
        row={'video_seconds':timestamp,'accident':accident,'fight':fight,
             'stalled':report['stalled']['index'],'wrong_way':report['wrong_way']['index'],
             'crowd':report['crowd']['index'],'people':scene_context(objects)['people'],
             'usable_poses':usable,'video_accident':video,'possible_weapon':weapon}
        with self.lock:
            self.scores.append(row)
            self.latest.update(accident_score=accident,fight_score=fight,rule_report=report,
                scene_context=scene_context(objects),coverage=coverage,rule_candidates=self.rule_recorder.saved_count)
            for alert in alerts:
                if alert['id'] not in self.seen:self.confirmations.append(dict(alert));self.seen.add(alert['id'])
        return boxes,alerts

    def report(self):
        result=super().report();snap=self.snapshot()
        result.update(profile=self.profile,coverage=snap['coverage'],rule_report=snap['rule_report'],
            rule_candidate_count=self.rule_recorder.saved_count,pose_usable_samples=self.pose_samples,
            verdict=current_verdict(snap['status'],self.score_rows(),result['confirmations']),
            clock='Original capture sidecar interpolated onto the analysed frame clock' if self.profile.get('source_clock') else 'Decoded frame index divided by FPS',
            detection_input=self.profile.get('detection_input'),
            video_accident={'enabled':self.video_accident is not None,
                'model':self.video_accident.version if self.video_accident else None,
                'threshold':self.video_accident.threshold if self.video_accident else None,
                'peak':round(self.video_peak,4) if self.video_peak is not None else None,
                'candidates':list(self.video_candidates),
                'status':'Offline candidate, threshold 0.70 chosen on validation (frozen tests: street F1 .813, n=134; traffic cameras F1 .797, n=187); not approved for live alerts'},
            possible_weapon={'enabled':self.weapon is not None,'label':'possible weapon',
                'model':self.weapon.version if self.weapon else None,
                'threshold':self.weapon.threshold if self.weapon else None,
                'peak':round(self.weapon.peak,4) if self.weapon and self.weapon.peak is not None else None,
                'candidates':list(self.weapon.candidates) if self.weapon else [],
                'status':'EXPERIMENTAL: trained on staged university CCTV, validated on one held-out camera, no frozen test; never alarms'},
            mugging_classifier_available=False,universal_normal_or_safety_claim=False)
        return result


class RoadVideoCheck(AnomalyVideoCheck):
    def __init__(self,directory=DIRECTORY):
        super().__init__(directory)
        self.video_accident=None
        self.weapon=None

    def start_video(self,path,main_hub=None,show_camera=True,models_factory=LiveModels,realtime=True,profile=None,
                    video_accident_factory=None,weapon_factory=None):
        if self.running():raise ValueError('Stop the current road video first.')
        if any(w.thread.is_alive() for w in getattr(main_hub,'workers',{}).values()):raise ValueError('Stop cameras before replay.')
        path,digest=validate_input(path)  # the viewing copy must still be an allowed project clip
        viewing_digest=digest
        profile=profile or {'traffic':validate_traffic_config({'fixed_camera':True,'crowd_enabled':True}),
                           'fall_enabled':True,'zone':None,'teammate_enabled':False,'source_clock':None,
                           'basis':'Unconfigured fixed-camera road input; direction and restriction unknown.'}
        profile={**profile,'traffic':validate_traffic_config(profile['traffic'])}
        path,digest,segment,basis=detection_input(path,digest,profile)
        profile['detection_input']={'file':path.relative_to(ROOT).as_posix(),'sha256':digest,
                                    'segment_seconds':list(segment) if segment else None,'basis':basis}
        if self.models is None:self.models=getattr(main_hub,'models',None) or models_factory()
        if profile['teammate_enabled']:self.models.prepare_teammate()
        self.run_root=self.directory/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        self.database=self.run_root/'storage/incidents.sqlite3';self.capture_mode='offline video replay'
        recorder=LiveIncidentRecorder(self.run_root,self.database,CAMERA,self.models.versions,
            mode='offline video replay',source=path.relative_to(ROOT).as_posix(),source_sha256=digest)
        rule_recorder=SceneEventRecorder(self.run_root,self.database,CAMERA,self.models.versions,
            config=profile,mode='offline video replay')
        worker=RoadVideoWorker(path,digest,self.models,recorder,show_camera,realtime,
                               profile=profile,rule_recorder=rule_recorder)
        worker.segment=segment
        if profile.get('video_accident_enabled'):
            if self.video_accident is None:
                if video_accident_factory is None:
                    from edge.video_accident import VideoAccidentScorer as video_accident_factory
                self.video_accident=video_accident_factory()
            self.video_accident.reset();worker.video_accident=self.video_accident
        if profile.get('weapon_enabled'):
            if self.weapon is None:
                if weapon_factory is None:
                    from edge.weapon_detector import PossibleWeaponDetector as weapon_factory
                self.weapon=weapon_factory()
            self.weapon.reset();worker.weapon=self.weapon
        worker.display_digest=viewing_digest  # the dashboard matches results to the clip it shows
        self.workers={CAMERA:worker};self.start_count+=1;worker.start()

    def save_report(self,*args,**kwargs):
        path=super().save_report(*args,**kwargs)
        result=json.loads(path.read_text());result['test']='Actual road-video model and scene-rule replay; not an accuracy benchmark'
        path.write_text(json.dumps(result,indent=2,allow_nan=False));return path
