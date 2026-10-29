"""Bounded local MP4 replay for the guided zone workflow, without opening a camera."""
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
import threading
import time

import cv2

from edge.live_monitor import LiveModels,TemporalWindow,encode_preview
from edge.live_zone_check import LiveZoneCheck,ZoneOnlyModels,ZONE
from shared.alert_policy import LiveAlertGate
from shared.evaluation import ROOT,MANIFEST
from shared.incidents import sha256_file
from shared.scene_events import SceneEventRecorder
from shared.scene_rules import SceneRules

DIRECTORY=ROOT/'storage/integration/video-zone-check'
UPLOADS=ROOT/'data/guided-uploads'
CAMERA='VIDEO-ZONE-CHECK'
MAX_BYTES=100*1024*1024
MAX_SECONDS=300
REPLAY_API_VERSION=5


def existing_videos(root=ROOT):
    root=Path(root).resolve()
    manifest=root/MANIFEST.relative_to(ROOT)
    clips=json.loads(manifest.read_text(encoding='utf-8'))['clips']
    result={}
    for clip in clips:
        path=(root/clip['path']).resolve()
        if path.is_relative_to(root/'data/evaluation') and path.suffix.lower()=='.mp4' and path.is_file():
            result[clip['id']]=path
    return dict(sorted(result.items(),key=lambda item:(item[0]!='walking-review',item[0])))


def store_upload(name,content,directory=UPLOADS):
    if Path(name).suffix.lower()!='.mp4':raise ValueError('Choose an MP4 video.')
    if not 0<len(content)<=MAX_BYTES:raise ValueError('Choose a nonempty MP4 no larger than 100 MiB.')
    directory=Path(directory).resolve()
    directory.mkdir(parents=True,exist_ok=True)
    path=directory/(hashlib.sha256(content).hexdigest()+'.mp4')
    if not path.resolve().is_relative_to(directory):raise ValueError('Upload path escaped its input folder.')
    if path.exists():
        if sha256_file(path)!=path.stem:raise ValueError('Existing uploaded input differs from its fingerprint.')
    else:path.write_bytes(content)
    return path


def validate_input(path,root=ROOT,uploads=UPLOADS):
    path=Path(path).resolve()
    allowed=set(existing_videos(root).values())
    from shared.street_video_library import street_videos
    allowed.update(item['absolute_path'] for item in street_videos(root).values())
    upload_root=Path(uploads).resolve()
    if path not in allowed and not (path.is_relative_to(upload_root) and path.suffix.lower()=='.mp4' and len(path.stem)==64):
        raise ValueError('Choose an existing project clip or upload an MP4 through the guided check.')
    if not path.is_file() or not 0<path.stat().st_size<=MAX_BYTES:
        raise ValueError('Input video is missing, empty or larger than 100 MiB.')
    digest=sha256_file(path)
    if path not in allowed and digest!=path.stem:raise ValueError('Uploaded video fingerprint differs.')
    return path,digest


class VideoZoneWorker:
    def __init__(self,path,digest,models,recorder,show_camera=False,realtime=True,capture_factory=cv2.VideoCapture):
        self.path,self.digest,self.models,self.scene_recorder=path,digest,models,recorder
        self.show_camera,self.realtime,self.capture_factory=show_camera,realtime,capture_factory
        self.stop_event=threading.Event()
        self.lock=threading.Lock()
        self.latest={'status':'Preparing video','preview':None,'updated_at':None,'fps':0.,
                     'alerts':[],'decoded_frames':0,'sampled_frames':0,'video_seconds':0.,'duration_seconds':None,'record_error':None}
        self.sample_times=[]
        self.source_fps=None
        self.expected_frames=None
        # Optional (start, end) seconds of the input to analyse; timestamps then start at 0 so they
        # line up with a viewing excerpt cut from that interval.
        self.segment=None
        self.thread=threading.Thread(target=self.run,daemon=True,name='guided-video')

    def start(self):self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread.ident is not None:self.thread.join(timeout=.3)

    def snapshot(self):
        with self.lock:return {**self.latest,'alerts':list(self.latest['alerts'])}

    def report(self):
        snapshot=self.snapshot()
        return {key:snapshot[key] for key in ('status','decoded_frames','sampled_frames','video_seconds','duration_seconds','record_error')}|{
            'source_name':self.path.name,'source_sha256':self.digest,'source_fps':self.source_fps,
            'expected_frames':self.expected_frames,'sample_times_seconds':list(self.sample_times),
            'clock':'Decoded frame index divided by source FPS','realtime_pacing':self.realtime,
            'source_segment_seconds':list(self.segment) if self.segment else None,
            'source_video_retained_as_local_input':True,'camera_opened':False}

    def make_rules(self):return SceneRules(ZONE,False)

    def configure_window(self,window):pass

    def source_timestamp(self,index,fps):return index/fps

    def process_sample(self,frame,window,rules,gate,timestamp,observed):
        _,_,objects=self.models.infer(frame,window,timestamp)
        candidates=rules.update(timestamp,objects,(frame.shape[1],frame.shape[0]))
        for candidate in candidates:self.scene_recorder.save(candidate,observed,(frame.shape[1],frame.shape[0]))
        return objects,gate.update(timestamp,CAMERA,None,None,candidates)

    def finish_recording(self,reason):pass

    def run(self):
        capture=None
        try:
            capture=self.capture_factory(str(self.path))
            if not capture.isOpened():raise ValueError('MP4 cannot be decoded. Choose another video.')
            fps=float(capture.get(cv2.CAP_PROP_FPS))
            count=float(capture.get(cv2.CAP_PROP_FRAME_COUNT))
            if not math.isfinite(fps) or not 2<=fps<=120 or not math.isfinite(count) or not 1<=count<=36000:
                raise ValueError('Video needs a readable frame count and 2–120 FPS.')
            total=round(count)
            first,last=0,total
            if self.segment:
                first,last=round(self.segment[0]*fps),min(total,round(self.segment[1]*fps))
                if not 0<=first<last:raise ValueError('Source interval lies outside the video.')
            if (last-first)/fps>MAX_SECONDS:raise ValueError('Choose a video no longer than five minutes.')
            self.source_fps,self.expected_frames=fps,last-first
            with self.lock:self.latest['duration_seconds']=(last-first)/fps
            offset=self.source_timestamp(first,fps) if first else 0.
            step=max(1,round(fps/3.2))
            window=TemporalWindow()
            self.configure_window(window)
            rules=self.make_rules()
            gate=LiveAlertGate()
            started=time.monotonic()
            index=0
            while not self.stop_event.is_set():
                ok,frame=capture.read()
                if not ok:break
                if index>=total+1:raise ValueError('Decoded video exceeds its reported frame count.')
                if frame is None or frame.shape[0]*frame.shape[1]>3840*2160:
                    raise ValueError('Choose a video with resolution at most 3840 × 2160 pixels.')
                if self.segment and index>=last:break
                timestamp=self.source_timestamp(index,fps)-offset
                index+=1
                with self.lock:self.latest['decoded_frames']=index
                if index-1<first or (index-1-first)%step:
                    del frame
                    continue
                if self.realtime and self.stop_event.wait(max(0.,started+timestamp-time.monotonic())):
                    del frame
                    break
                observed=datetime.now(timezone.utc).isoformat()
                objects,alerts=self.process_sample(frame,window,rules,gate,timestamp,observed)
                preview=encode_preview(frame,objects,self.show_camera)
                del frame
                # Retain this run's alerts through EOF. A fast replay must not lose
                # its confirmation before the browser's next fragment update.
                self.sample_times.append(timestamp)
                now=time.monotonic()
                with self.lock:self.latest.update(status='Processing video',preview=preview,updated_at=now,
                    fps=len(self.sample_times)/max(.001,now-started),sampled_frames=len(self.sample_times),
                    video_seconds=timestamp,alerts=alerts)
            if self.stop_event.is_set():status='Stopped before completion'
            elif abs(index-last)>1:raise ValueError('Video ended before its reported frame count; replay incomplete.')
            elif sha256_file(self.path)!=self.digest:raise ValueError('Input video changed during replay.')
            else:status='Replay complete'
            self.finish_recording(status)
            with self.lock:self.latest['status']=status
        except Exception as error:
            with self.lock:self.latest.update(status='Video check failed',record_error=str(error) if isinstance(error,ValueError) else 'Video inference or evidence saving failed; check local model/input files.')
        finally:
            if capture is not None:capture.release()


class VideoZoneCheck(LiveZoneCheck):
    def __init__(self,directory=DIRECTORY):super().__init__(directory)

    def start_video(self,path,main_hub=None,show_camera=False,models_factory=LiveModels,realtime=True):
        if self.running():raise ValueError('Stop the current guided replay first.')
        if any(w.thread.is_alive() for w in getattr(main_hub,'workers',{}).values()):
            raise ValueError('Stop ordinary cameras before this guided replay.')
        path,digest=validate_input(path)
        if self.models is None:self.models=getattr(main_hub,'models',None) or models_factory()
        version=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        self.run_root=self.directory/version
        self.database=self.run_root/'storage/incidents.sqlite3'
        self.capture_mode='offline video replay'
        config={'zone':ZONE,'fall_enabled':False,'teammate_enabled':False,'input_sha256':digest,
                'test_context':'Guided video replay with temporary central person test zone; not an anomaly-labelled test.'}
        recorder=SceneEventRecorder(self.run_root,self.database,CAMERA,self.models.versions,config=config,mode=self.capture_mode)
        worker=VideoZoneWorker(path,digest,ZoneOnlyModels(self.models),recorder,show_camera,realtime)
        self.workers={CAMERA:worker}
        self.start_count+=1
        worker.start()

    def alarm_alerts(self):
        return [alert for worker in self.workers.values() for alert in worker.snapshot()['alerts']]
