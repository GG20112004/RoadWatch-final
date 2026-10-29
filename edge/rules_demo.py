"""Opt-in numeric-only demonstration rules, independent of existing alarm policy.

Every output is labelled 'rule-based, demo-tuned, not measured'. Crowd indices
are not stampede probabilities; mugging is only a weak motion sequence proxy.
No model, database, source frame or dashboard is loaded by this module.
"""
from collections import deque
from itertools import combinations
import math
from statistics import median

LABEL = 'rule-based, demo-tuned, not measured'
DEFAULT_POLYGON = ((.30, .40), (.65, .40), (.65, .95), (.30, .95))
VEHICLES = {'car', 'truck', 'bus', 'motorcycle', 'bicycle'}


def inside_polygon(point, polygon):
    x, y = point; inside = False
    for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1]):
        if min(ax,bx) <= x <= max(ax,bx) and min(ay,by) <= y <= max(ay,by) and abs((bx-ax)*(y-ay)-(by-ay)*(x-ax)) < 1e-9:
            return True
        if (ay > y) != (by > y) and x < (bx-ax)*(y-ay)/(by-ay) + ax:
            inside = not inside
    return inside


def body_geometry(obj, width, height):
    p = obj.get('keypoints')
    if not p or len(p) != 17 or any(len(k) != 3 or not all(math.isfinite(v) for v in k) for k in p):
        return None
    if any(p[i][2] < .30 for i in (5,6,11,12)) or sum(k[2] >= .30 for k in p[5:]) < 6:
        return None
    shoulder = ((p[5][0]+p[6][0])/2, (p[5][1]+p[6][1])/2)
    hip = ((p[11][0]+p[12][0])/2, (p[11][1]+p[12][1])/2)
    dx, dy = abs(hip[0]-shoulder[0])*width, abs(hip[1]-shoulder[1])*height
    if math.hypot(dx,dy) < 4:
        return None
    return math.degrees(math.atan2(dx,dy)), hip[1]


class DemoRules:
    def __init__(self, enabled=(), *, polygon=DEFAULT_POLYGON, stationary_seconds=8.,
                 stationary_radius=.008, fall_hold=.6, crowd_count=4, crowd_speed=.04, crowd_surge=1.5):
        if set(enabled) - {'restricted_zone','stopped_vehicle','fall','crowd_risk','mugging'}:
            raise ValueError('Unknown demo rule.')
        if (any(not math.isfinite(v) for v in (stationary_seconds,stationary_radius,fall_hold,crowd_count,crowd_speed,crowd_surge))
                or stationary_seconds < 5 or stationary_radius <= 0 or fall_hold < .4 or crowd_count < 3
                or crowd_speed<=0 or crowd_surge<=1):
            raise ValueError('Invalid demonstration rule configuration.')
        if len(polygon) < 3 or any(not all(math.isfinite(v) and 0 <= v <= 1 for v in p) or len(p)!=2 for p in polygon):
            raise ValueError('Polygon requires finite normalised points.')
        self.enabled = set(enabled); self.polygon = tuple(polygon)
        self.stationary_seconds = stationary_seconds; self.radius = stationary_radius
        self.fall_hold = fall_hold; self.crowd_count = crowd_count; self.crowd_speed = crowd_speed
        self.crowd_surge = crowd_surge
        self.last_time = None; self.tracks = {}; self.pairs = {}; self.motion = deque(); self.moving = deque()
        self.crowd_start = None; self.crowd_sent = False

    def update(self, seconds, objects, size, camera_motion=0.):
        if not math.isfinite(seconds) or seconds < 0 or self.last_time is not None and seconds <= self.last_time:
            raise ValueError('Demo clock must be finite and strictly increasing.')
        width, height = size
        if width <= 0 or height <= 0: raise ValueError('Invalid image size.')
        gap = self.last_time is not None and seconds-self.last_time > .7
        if gap or camera_motion > .06:
            self.tracks.clear(); self.pairs.clear(); self.motion.clear(); self.moving.clear(); self.crowd_start=None;self.crowd_sent=False
        self.last_time = seconds
        if camera_motion > .06:
            return [self.row(k, None, False, 'Camera motion too large; fixed-camera rule unavailable.') for k in sorted(self.enabled)]
        valid=[];seen=set()
        for obj in objects:
            b=obj.get('box',());key=obj.get('track_id')
            if (not key or key in seen or len(b)!=4 or not all(math.isfinite(v) and 0<=v<=1 for v in b)
                    or b[2]<=b[0] or b[3]<=b[1] or obj.get('class_name') not in VEHICLES|{'person'}):continue
            seen.add(key);point=((b[0]+b[2])/2,(b[1]+b[3])/2)
            state=self.tracks.get(key)
            if state is None or seconds-state['seen']>.6+1e-7 or state['class']!=obj['class_name']:
                state={'seen':seconds,'point':point,'class':obj['class_name'],'zone_start':None,'zone_sent':False,
                       'anchor':point,'still_start':seconds,'still_sent':False,'upright':None,'horizontal':None,'fall_sent':False}
            dt=seconds-state['seen'];velocity=((point[0]-state['point'][0])/dt,(point[1]-state['point'][1])/dt) if dt>0 else None
            state.update(seen=seconds,point=point,velocity=velocity)
            self.tracks[key]=state;valid.append((obj,state))
        # Missing tracks lose all temporal qualification; no ID stitching.
        self.tracks={k:v for k,v in self.tracks.items() if k in seen}
        people=[(o,s) for o,s in valid if o['class_name']=='person'];vehicles=[(o,s) for o,s in valid if o['class_name'] in VEHICLES]
        rows=[]
        if 'restricted_zone' in self.enabled:
            alarms=[];index=0.
            for o,s in people:
                b=o['box'];inside=inside_polygon(((b[0]+b[2])/2,b[3]),self.polygon)
                if inside:
                    if s['zone_start'] is None:s['zone_start']=seconds
                    dwell=seconds-s['zone_start'];index=max(index,min(100,dwell*100))
                    if dwell>=1-1e-7 and not s['zone_sent']:s['zone_sent']=True;alarms.append(o['track_id'])
                else:s.update(zone_start=None,zone_sent=False)
            rows.append(self.row('restricted_zone',index,bool(alarms),'Person footpoint inside the virtual demo polygon for 1 s. Restriction/permission is not inferred.',tracks=alarms))
        if 'stopped_vehicle' in self.enabled:
            # Require surrounding motion, reducing (not eliminating) queues/parking false alarms.
            for o,s in vehicles:
                if s['velocity'] and math.hypot(*s['velocity'])>.012:self.moving.append((seconds,o['track_id']))
            while self.moving and seconds-self.moving[0][0]>3:self.moving.popleft()
            flow={x[1] for x in self.moving};alarms=[];longest=0
            for o,s in vehicles:
                if math.dist(s['point'],s['anchor'])>self.radius:s.update(anchor=s['point'],still_start=seconds,still_sent=False)
                dwell=seconds-s['still_start'];longest=max(longest,dwell)
                if dwell>=self.stationary_seconds-1e-7 and len(flow-{o['track_id']})>=2 and not s['still_sent']:
                    s['still_sent']=True;alarms.append(o['track_id'])
            rows.append(self.row('stopped_vehicle',min(100,longest/self.stationary_seconds*100),bool(alarms),
                f'Same vehicle within fixed anchor radius for {self.stationary_seconds:g}s, with two other moving tracks; not breakdown proof.',tracks=alarms,moving_tracks=len(flow),longest_stationary_seconds=longest))
        if 'fall' in self.enabled:
            alarms=[];usable=0;index=None
            for o,s in people:
                geo=body_geometry(o,width,height)
                if geo is None:s['horizontal']=None;continue
                usable+=1;angle,hip=geo;b=o['box'];bh=b[3]-b[1];bw=b[2]-b[0]
                if angle<35 and bh*height>=20:
                    s.update(upright=(seconds,hip,bh),horizontal=None,fall_sent=False)
                upright=s['upright'];horizontal=angle>55 and bw*width>=bh*height*.85
                dropped=upright and seconds-upright[0]<=4 and hip-upright[1]>=upright[2]*.10
                if horizontal and dropped:
                    if s['horizontal'] is None:s['horizontal']=seconds
                    dwell=seconds-s['horizontal'];index=max(index or 0,min(100,dwell/self.fall_hold*100))
                    if dwell>=self.fall_hold-1e-7 and not s['fall_sent']:s['fall_sent']=True;alarms.append(o['track_id'])
                elif not horizontal:s['horizontal']=None
            rows.append(self.row('fall',index if usable else None,bool(alarms),'Reliable pose: recent upright posture, hip drop, horizontal torso and sustained horizontal pose. Missing poses reset horizontal dwell.',tracks=alarms,usable_poses=usable))
        if 'crowd_risk' in self.enabled:
            speeds=[math.hypot(*s['velocity']) for o,s in people if s['velocity'] is not None]
            speed=median(speeds) if len(speeds)>=3 else None
            baseline=[v for t,v in self.motion if seconds-t>=1]
            base=max(.01,median(baseline)) if baseline else None
            density=sum((o['box'][2]-o['box'][0])*(o['box'][3]-o['box'][1]) for o,s in people)
            ratio=speed/base if speed is not None and base else None
            condition=len(people)>=self.crowd_count and density>=.025 and speed is not None and speed>=self.crowd_speed and ratio is not None and ratio>=self.crowd_surge
            if condition:
                if self.crowd_start is None:self.crowd_start=seconds
            else:self.crowd_start=None;self.crowd_sent=False
            alarm=self.crowd_start is not None and seconds-self.crowd_start>=.4-1e-7 and not self.crowd_sent
            if alarm:self.crowd_sent=True
            if speed is not None:self.motion.append((seconds,speed))
            while self.motion and seconds-self.motion[0][0]>5:self.motion.popleft()
            index=None if speed is None or base is None else min(100,100*min(len(people)/self.crowd_count,density/.025,speed/self.crowd_speed,ratio/self.crowd_surge))
            rows.append(self.row('crowd_risk',index,alarm,'Count + image occupancy + sudden median person motion; possible crowd surge only, not stampede detection or probability.',people=len(people),occupancy=density,median_speed=speed,speed_ratio=ratio))
        if 'mugging' in self.enabled:
            alarms=[];stages=[];present=set()
            for (a,sa),(b,sb) in combinations(people,2):
                key=tuple(sorted((a['track_id'],b['track_id'])));present.add(key)
                scale=max(.025,((a['box'][3]-a['box'][1])+(b['box'][3]-b['box'][1]))/2)
                distance=math.dist(sa['point'],sb['point'])/scale
                pair=self.pairs.setdefault(key,dict(far=False,approach=None,near=None,struggle=None,sent=False,last=distance,seen=seconds))
                if seconds-pair['seen']>.6:pair.update(far=False,approach=None,near=None,struggle=None,sent=False)
                pair['seen']=seconds
                if distance>1.5 and pair['struggle'] is None:pair['far']=True
                if pair['far'] and distance<.9 and pair['approach'] is None:pair['approach']=seconds
                both_moving=all(s['velocity'] and math.hypot(*s['velocity'])>.01 for s in (sa,sb))
                if pair['approach'] is not None and distance<.9:
                    if pair['near'] is None:pair['near']=seconds
                    if seconds-pair['near']>=.4-1e-7 and both_moving:pair['struggle']=seconds
                elif pair['struggle'] is None:pair['near']=None
                flee=any(s['velocity'] and math.hypot(*s['velocity'])>.08 for s in (sa,sb))
                if pair['struggle'] is not None and seconds-pair['struggle']<=5 and distance>1.8 and flee and not pair['sent']:
                    pair['sent']=True;alarms.append(list(key))
                stages.append('flee' if pair['sent'] else 'close-motion proxy' if pair['struggle'] is not None else 'approach' if pair['approach'] is not None else 'none')
                pair['last']=distance
            self.pairs={k:v for k,v in self.pairs.items() if seconds-v['seen']<=5}
            rows.append(self.row('mugging',100 if alarms else 60 if 'close-motion proxy' in stages else 30 if 'approach' in stages else 0,bool(alarms),
                'WEAK: tracked pair approach, sustained close moving encounter, rapid separation. Does not establish theft/struggle/intent; ordinary interactions can trigger.',pairs=alarms,stages=stages))
        return rows

    @staticmethod
    def row(kind,index,alarm,reason,**details):
        return dict(kind=kind,index=index,alarm=bool(alarm),reason=reason,status=LABEL,**details)
