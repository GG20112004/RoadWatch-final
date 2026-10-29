"""User-started webcam zone check with an isolated database and evidence folder."""
from datetime import datetime,timezone
import json
from pathlib import Path

from edge.live_monitor import CameraWorker,LiveModels
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from shared.review import acknowledge,list_incidents
from shared.scene_events import SceneEventRecorder

DIRECTORY=ROOT/'storage/integration/live-zone-check'
CAMERA='LIVE-ZONE-CHECK'
ZONE={'rectangle':[.05,0.,.95,1.],'classes':['person']}


class ZoneOnlyModels:
    """Reuse actual inference/tracks; route only the temporary zone rule into alerts."""
    def __init__(self,base):
        self.base=base
        self.versions=dict(base.versions)

    def infer(self,frame,window,timestamp):
        _,_,boxes=self.base.infer(frame,window,timestamp)
        return None,None,[box for box in boxes if box.get('track_id')]


class LiveZoneCheck:
    def __init__(self,directory=DIRECTORY):
        self.directory=Path(directory).resolve()
        self.run_root=None
        self.database=None
        self.workers={}
        self.models=None
        self.start_count=0
        self.capture_mode=None

    def running(self):
        return any(worker.thread.is_alive() for worker in self.workers.values())

    def start(self,main_hub=None,show_camera=False,models_factory=LiveModels,capture_factory=None):
        if self.running():raise ValueError('The zone-check camera is already running.')
        if any(worker.thread.is_alive() for worker in getattr(main_hub,'workers',{}).values()):
            raise ValueError('Stop the camera in Cameras before starting the guided check.')
        if self.models is None:
            self.models=getattr(main_hub,'models',None) or models_factory()
        if self.run_root is None:
            version=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
            self.run_root=self.directory/version
            self.database=self.run_root/'storage/incidents.sqlite3'
        if not self.database.resolve().is_relative_to(self.directory):
            raise ValueError('Guided test storage escaped its isolated directory.')
        config={'zone':ZONE,'fall_enabled':False,'teammate_enabled':False,
                'test_context':'User-started guided webcam check; central image area is a temporary test zone.'}
        self.capture_mode='webcam' if capture_factory is None else 'injected test capture'
        recorder=SceneEventRecorder(self.run_root,self.database,CAMERA,self.models.versions,config=config,
                                   mode='live camera' if capture_factory is None else 'generated numeric replay')
        worker=CameraWorker(CAMERA,0,ZoneOnlyModels(self.models),show_camera=show_camera,
                           scene_config=config,scene_recorder=recorder,capture_factory=capture_factory)
        # The rule remains configured above; do not draw a real-restriction
        # label onto an arbitrary demonstration area in the preview.
        worker.scene_config={**config,'zone':None}
        self.workers={CAMERA:worker}
        self.start_count+=1
        worker.start()

    def stop(self):
        for worker in self.workers.values():worker.stop()

    def events(self):
        return list_incidents(self.database) if self.database else []

    def evidence(self,event):
        if self.run_root is None:raise ValueError('No guided camera run exists.')
        path=(self.run_root/event['evidence']['path']).resolve()
        if not path.is_relative_to((self.run_root/'storage/evidence').resolve()):
            raise ValueError('Guided evidence escaped its test folder.')
        if sha256_file(path)!=event['evidence']['sha256']:
            raise ValueError('Guided evidence fingerprint differs.')
        return path

    def review(self,event_id,reviewer):
        if self.database is None:raise ValueError('No guided camera event exists.')
        return acknowledge(self.database,event_id,reviewer)

    def save_report(self,sound_heard=False,silence_worked=False,alarm_state=None):
        if self.running():raise ValueError('Stop the guided check before saving its final report.')
        if self.run_root is None:raise ValueError('Start a guided check first.')
        if type(sound_heard) is not bool or type(silence_worked) is not bool:
            raise ValueError('Sound checks require explicit true/false observations.')
        events=self.events()
        if not events:raise ValueError('No saved zone candidate yet; the candidate check is incomplete.')
        artifacts={}
        for event in events:
            path=self.evidence(event)
            artifacts[path.relative_to(self.run_root).as_posix()]=sha256_file(path)
        artifacts[self.database.relative_to(self.run_root).as_posix()]=sha256_file(self.database)
        video=self.capture_mode=='offline video replay'
        report={'test':'Guided zone workflow check; not anomaly accuracy or an independently observed sound test',
            'saved_at_utc':datetime.now(timezone.utc).isoformat(),'run_root':str(self.run_root),
            'camera_start_requested':self.capture_mode=='webcam','camera_start_count':self.start_count if self.capture_mode=='webcam' else 0,'capture_mode':self.capture_mode,
            'candidate_count':len(events),'acknowledged_count':sum(bool(e['acknowledgement']) for e in events),
            'verified_evidence_count':len(events),'artifact_sha256':artifacts,
            'sound_heard_self_report':sound_heard,'manual_silence_worked_self_report':silence_worked,
            'browser_alarm_state':alarm_state,'external_alerts':'disabled','production_database_modified':False,
            'demonstration_only':True,'real_restricted_zone_established':False,
            'source_frames_recorded':False,'models_trained':False,'live_rules_changed':False,
            'scope':'Temporary central image zone; only zone candidates drive the check. Accident/fight scores are not routed into its alarm. No fall/stampede/road accuracy or real emergency request is tested.'}
        if video:
            report['video_run']=next(iter(self.workers.values())).report()
            if report['video_run']['status']!='Replay complete':
                raise ValueError('Video replay did not finish successfully; finish a complete replay before saving its report.')
        report_path=self.run_root/'report.json'
        report_path.write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
        return report_path


class CameraStartGuard:
    """Keep ordinary camera starts from competing with this session's guided check."""
    def __init__(self,hub,check):
        self.hub=hub
        self.check=check

    def __getattr__(self,name):return getattr(self.hub,name)

    def start(self,name):
        if self.check.running():raise ValueError('Stop the guided check before starting ordinary cameras.')
        return self.hub.start(name)


class GuidedChecks:
    def __init__(self,checks):self.checks=[check for check in checks if check is not None]
    def running(self):return any(check.running() for check in self.checks)
