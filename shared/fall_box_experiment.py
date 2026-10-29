"""Offline hypothesis only: recent person-box collapse, with explicit clipping."""
from collections import deque
import math


def pose_angle(obj,size):
    pose=obj.get('keypoints')
    if (not pose or len(pose)!=17 or any(len(p)!=3 or not all(math.isfinite(v) for v in p) for p in pose)
            or sum(p[2]>=.3 for p in pose[5:])<8 or any(pose[i][2]<.3 for i in (5,6,11,12))):
        return None
    shoulder=[(pose[5][j]+pose[6][j])/2 for j in (0,1)]
    hip=[(pose[11][j]+pose[12][j])/2 for j in (0,1)]
    width,height=size
    return math.degrees(math.atan2(abs(hip[0]-shoulder[0])*width,abs(hip[1]-shoulder[1])*height))


class BoxCollapseExperiment:
    def __init__(self,allow_clipped_anchor=False):
        self.allow_clipped_anchor=allow_clipped_anchor
        self.tracks={}
        self.last_time=None

    def update(self,timestamp,objects,size):
        if not math.isfinite(timestamp) or timestamp<0 or self.last_time is not None and timestamp<=self.last_time:
            raise ValueError('Experimental timestamps must increase.')
        width,height=size
        if not math.isfinite(width) or not math.isfinite(height) or width<=0 or height<=0:
            raise ValueError('Positive source dimensions required.')
        if self.last_time is not None and timestamp-self.last_time>.7:
            self.tracks.clear()
        self.last_time=timestamp
        people=[o for o in objects if o['class_name']=='person']
        visible={o['track_id'] for o in people}
        if len(visible)!=len(people): raise ValueError('Duplicate person-session IDs are ambiguous.')
        self.tracks={k:s for k,s in self.tracks.items() if k in visible}
        if len(self.tracks)>128: self.tracks.clear()
        events=[]
        for obj in people:
            box=obj['box']
            if len(box)!=4 or any(not math.isfinite(v) or not 0<=v<=1 for v in box):
                raise ValueError('Finite normalized source boxes required.')
            x1,y1,x2,y2=box
            if x2<=x1 or y2<=y1: raise ValueError('Positive box dimensions required.')
            state=self.tracks.setdefault(obj['track_id'],{'anchors':deque(maxlen=64),'run':0,'sent':False})
            anchors=state['anchors']
            while anchors and timestamp-anchors[0]['time']>1.5: anchors.popleft()
            h=y2-y1
            aspect=(x2-x1)*width/(h*height)
            angle=pose_angle(obj,size)
            old=max(anchors,key=lambda a:a['height']) if len(anchors)>=2 else None
            high=old is not None and angle is not None and h/old['height']<=.55 and aspect>1.1
            state['run']=state['run']+1 if high else 0
            if high and state['run']==1: state['start']=timestamp
            if state['run']>=2 and not state['sent']:
                state['sent']=True
                events.append({'kind':'fall','track_id':obj['track_id'],'start':state['start'],'end':timestamp,
                    'anchor_clipped':old['clipped'],'anchor_seconds':old['time'],
                    'height_ratio':h/old['height'],'box_pixel_aspect':aspect,
                    'policy':'offline-box-collapse-loose-v1' if self.allow_clipped_anchor else 'offline-box-collapse-border-guard-v1'})
            clipped=min(x1,y1)<=.01 or max(x2,y2)>=.99
            if angle is not None and angle<35 and aspect<.8 and h>=.15 and (self.allow_clipped_anchor or not clipped):
                anchors.append({'time':timestamp,'height':h,'clipped':clipped})
                state['sent']=False
        return events
