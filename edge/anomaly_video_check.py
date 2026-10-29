"""Actual pretrained accident/fight replay; no artificial scene-rule alerts."""
from datetime import datetime,timezone
import json

from edge.live_monitor import LiveModels
from edge.live_zone_check import LiveZoneCheck
from edge.video_zone_check import VideoZoneWorker,validate_input,ROOT
from shared.incidents import sha256_file
from shared.live_incidents import LiveIncidentRecorder,THRESHOLDS,POLICY

DIRECTORY=ROOT/'storage/integration/anomaly-video-check'
CAMERA='VIDEO-ANOMALY-CHECK'


class AnomalyVideoWorker(VideoZoneWorker):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.scores=[]
        self.confirmations=[]
        self.seen=set()
        self.latest.update(accident_score=None,fight_score=None)

    def make_rules(self):return None

    def process_sample(self,frame,window,rules,gate,timestamp,observed):
        accident,fight,boxes=self.models.infer(frame,window,timestamp)
        self.scene_recorder.record(time_seconds=timestamp,observed_at_utc=observed,
            accident_score=accident,fight_score=fight,boxes=boxes,source_size=(frame.shape[1],frame.shape[0]))
        # Deliberately no scene candidates: object/vehicle overlap and presence
        # inside an arbitrary area can never trigger this anomaly replay.
        alerts=gate.update(timestamp,CAMERA,accident,fight,[])
        with self.lock:
            self.scores.append({'video_seconds':timestamp,'accident':accident,'fight':fight})
            self.latest.update(accident_score=accident,fight_score=fight)
            for alert in alerts:
                if alert['id'] not in self.seen:
                    self.confirmations.append(dict(alert));self.seen.add(alert['id'])
        return boxes,alerts

    def finish_recording(self,reason):self.scene_recorder.flush(reason)

    def score_rows(self):
        with self.lock:return [dict(row) for row in self.scores]

    def report(self):
        with self.lock:confirmations=[dict(row) for row in self.confirmations]
        return super().report()|{'model_score_samples':self.score_rows(),'confirmations':confirmations,
            'policy':POLICY,'thresholds':{kind:{'value':pair[0],'strict':pair[1]} for kind,pair in THRESHOLDS.items()},
            'minimum_consecutive_samples':2,'artificial_zone_enabled':False,
            'scores_are_accuracy_or_probabilities':False}


class AnomalyVideoCheck(LiveZoneCheck):
    def __init__(self,directory=DIRECTORY):super().__init__(directory)

    def start_video(self,path,main_hub=None,show_camera=True,models_factory=LiveModels,realtime=True):
        if self.running():raise ValueError('Stop the current anomaly video first.')
        if any(worker.thread.is_alive() for worker in getattr(main_hub,'workers',{}).values()):
            raise ValueError('Stop ordinary cameras before testing this video.')
        path,digest=validate_input(path)
        if self.models is None:self.models=getattr(main_hub,'models',None) or models_factory()
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        self.run_root=self.directory/stamp
        self.database=self.run_root/'storage/incidents.sqlite3'
        self.capture_mode='offline video replay'
        recorder=LiveIncidentRecorder(self.run_root,self.database,CAMERA,self.models.versions,
            mode='offline video replay',source=path.relative_to(ROOT).as_posix(),source_sha256=digest)
        worker=AnomalyVideoWorker(path,digest,self.models,recorder,show_camera,realtime)
        self.workers={CAMERA:worker};self.start_count+=1;worker.start()

    def alarm_alerts(self):
        return [alert for worker in self.workers.values() for alert in worker.snapshot()['alerts']]

    def save_report(self,sound_heard=False,silence_worked=False,alarm_state=None):
        if self.running() or not self.workers:raise ValueError('Complete the anomaly video before saving its report.')
        if type(sound_heard) is not bool or type(silence_worked) is not bool:raise ValueError('Sound observations must be true/false.')
        worker=next(iter(self.workers.values()))
        report=worker.report()
        if report['status']!='Replay complete':raise ValueError('Failed or interrupted replay is not a complete video check.')
        events=self.events()
        hashes={}
        for event in events:
            path=self.evidence(event);hashes[path.relative_to(self.run_root).as_posix()]=sha256_file(path)
        if self.database.is_file():hashes[self.database.relative_to(self.run_root).as_posix()]=sha256_file(self.database)
        report.update(test='Actual pretrained accident/fight video inference; not an accuracy evaluation',
            saved_at_utc=datetime.now(timezone.utc).isoformat(),model_versions=dict(self.models.versions),
            saved_candidate_count=len(events),verified_evidence_count=len(events),
            acknowledged_count=sum(bool(e['acknowledgement']) for e in events),artifact_sha256=hashes,
            sound_heard_self_report=sound_heard,manual_silence_worked_self_report=silence_worked,
            browser_alarm_state=alarm_state,camera_opened=False,production_database_modified=False,
            external_alerts='disabled',models_trained_or_replaced=False,source_frames_saved_as_evidence=False,
            limitation='Candidates remain unconfirmed. A quiet result may be a missed incident; one selected development example does not measure general accuracy.')
        path=self.run_root/'report.json'
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
        return path
