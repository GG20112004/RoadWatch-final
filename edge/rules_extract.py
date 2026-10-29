"""Numeric demo observations from existing object/pose weights; sources untouched."""
from pathlib import Path
import hashlib,json,math
import cv2,numpy as np
from shared.incidents import sha256_file
from shared.scene_rules import box_iou
from edge.scene_tracker import SceneTracker,CLASSES

ROOT=Path(__file__).resolve().parents[1]


class DemoObservations:
    def __init__(self):
        import torch
        from ultralytics import YOLO
        self.device=0 if torch.cuda.is_available() else 'cpu'
        paths={'objects':ROOT/'artifacts/models/road_objects_yolov8n.pt','pose':ROOT/'artifacts/models/road_pose_yolov8n.pt'}
        original=json.loads((ROOT/'DEMO_VIDEOS/verification.json').read_text())['model_versions']
        self.versions={k:sha256_file(p) for k,p in paths.items()}
        if any(not original[k].endswith(v) for k,v in self.versions.items()):raise ValueError('Pinned object/pose weights changed.')
        self.objects=YOLO(str(paths['objects']));self.pose=None;self.pose_path=paths['pose']

    def extract(self,path,*,pose=False,imgsz=640,fps=5.,max_seconds=None,roi=None):
        path=Path(path).resolve();digest=sha256_file(path)
        identity=dict(path=path.relative_to(ROOT).as_posix(),sha256=digest,models=self.versions,
                      pose=pose,imgsz=imgsz,sample_fps=fps,max_seconds=max_seconds,roi=roi,adapter_version=2)
        key=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
        folder=ROOT/'work/demo_rules/observations';folder.mkdir(exist_ok=True)
        cache=folder/(key+'.json')
        if cache.exists():
            result=json.loads(cache.read_text());assert result['identity']==identity;return result
        if pose and self.pose is None:
            from ultralytics import YOLO
            self.pose=YOLO(str(self.pose_path))
        cap=cv2.VideoCapture(str(path));source_fps=cap.get(5);n=int(cap.get(7));w,h=int(cap.get(3)),int(cap.get(4))
        if not cap.isOpened() or not math.isfinite(source_fps) or source_fps<=0:cap.release();raise ValueError('Unreadable demo source.')
        tracker=SceneTracker();stride=max(1,round(source_fps/fps));index=0;rows=[];last_gray=None;previous_time=None
        try:
            while True:
                ok,frame=cap.read()
                if not ok:break
                t=index/source_fps;index+=1
                if max_seconds is not None and t>=max_seconds:break
                if (index-1)%stride:continue
                source=frame
                if roi:
                    l,t0,rr,bb=roi;source=frame[round(t0*h):round(bb*h),round(l*w):round(rr*w)]
                detection=self.objects.predict(source,device=self.device,classes=list(CLASSES),conf=.1,max_det=100,imgsz=imgsz,
                    verbose=False,save=False,show=False,save_txt=False,save_crop=False)[0]
                if roi:
                    # Map original detections back into the full source; no scene pixels changed.
                    import torch
                    from ultralytics.engine.results import Boxes
                    data=detection.boxes.data.clone();data[:,[0,2]]+=round(roi[0]*w);data[:,[1,3]]+=round(roi[1]*h)
                    detection.boxes=Boxes(data,(h,w))
                objects=tracker.update(detection.boxes,t,(w,h))
                if pose:
                    detected=self.pose.predict(frame,device=self.device,conf=.1,imgsz=imgsz,verbose=False,save=False,show=False,save_txt=False,save_crop=False)[0]
                    if detected.keypoints is not None and detected.keypoints.conf is not None:
                        boxes=detected.boxes.xyxyn.cpu().tolist();points=detected.keypoints.xyn.cpu().tolist();confidence=detected.keypoints.conf.cpu().tolist();available=set(range(len(boxes)))
                        for obj in objects:
                            if obj['class_name']!='person' or not available:continue
                            best=max(available,key=lambda i:box_iou(obj['box'],boxes[i]))
                            if box_iou(obj['box'],boxes[best])>=.2:
                                obj['keypoints']=[[float(x),float(y),float(c)] for (x,y),c in zip(points[best],confidence[best])];available.remove(best)
                    del detected
                gray=cv2.resize(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),(160,90));camera_motion=0.
                if last_gray is not None:
                    flow=cv2.calcOpticalFlowFarneback(last_gray,gray,None,.5,2,11,2,5,1.1,0)
                    camera_motion=float(np.median(np.linalg.norm(flow,axis=2)))/160/(t-previous_time)
                rows.append(dict(seconds=t,frame_index=index-1,objects=objects,camera_motion=camera_motion))
                last_gray=gray;previous_time=t;del detection
        finally:
            cap.release()
            for model in [self.objects,self.pose]:
                if model is not None and model.predictor is not None:model.predictor.results=None;model.predictor.batch=None;model.predictor.dataset=None
        if not rows:raise ValueError('No decoded observations; cannot call this a quiet demo.')
        if max_seconds is None and index<n-2:raise ValueError('Demo decode ended early; cannot certify pair replay.')
        assert sha256_file(path)==digest
        result=dict(identity=identity,size=[w,h],source_fps=source_fps,decoded_frames=index,duration_seconds=n/source_fps,observations=rows)
        cache.write_text(json.dumps(result,indent=2,allow_nan=False));print('OBSERVATIONS',path.name,len(rows),'pose',pose,'imgsz',imgsz,flush=True)
        return result
