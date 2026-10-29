"""Image-border hints for numeric tracked people; not pose or accuracy scores."""
import math


def person_border_coverage(boxes,margin=.01):
    if not math.isfinite(margin) or not 0<=margin<.5: raise ValueError('Invalid border margin.')
    people=[b for b in boxes if b.get('class_name')=='person' and b.get('track_id')]
    clipped=[];unavailable=[]
    for obj in people:
        box=obj.get('box')
        if (not isinstance(box,(list,tuple)) or len(box)!=4
                or any(not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=1 for v in box)
                or box[2]<=box[0] or box[3]<=box[1]):
            unavailable.append(obj['track_id']);continue
        if min(box[0],box[1])<=margin or max(box[2],box[3])>=1-margin:
            clipped.append(obj['track_id'])
    return {'tracked_people':len(people),'border_tracks':clipped,'unavailable_tracks':unavailable,
            'meaning':'A box touches the image border; full-body visibility is uncertain. This is not pose quality or accuracy.'}
