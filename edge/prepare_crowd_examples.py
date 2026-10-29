"""Pinned university crowd-demo excerpts for development; never stampede labels."""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import ssl
import subprocess
import urllib.request

import certifi

from edge.prepare_detrac import write_json
from edge.prepare_video_previews import probe
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from shared.traffic_evaluation import MANIFEST, prepare_manifest, save_manifest
from shared.traffic_rules import validate_traffic_config

URL='https://mha.cs.umn.edu/Movies/Crowd-Activity-All.avi'
SOURCE_SHA256='9ca315dc099a98ada2fb5b34138f354768ff3fed440f7c18bf81c7759668def7'
SOURCE_BYTES=24821310
SOURCE_GROUP='UMN-Crowd-Activity-All-'+SOURCE_SHA256
DIRECTORY=ROOT/'data/evaluation/umn-sources'
PLANS=(
    ('umn-lawn-normal','lawn',0.,12.,None),
    ('umn-lawn-escape','lawn',12.,20.5,(16.,17.)),
    ('umn-hall-normal','hall',52.,57.5,None),
    ('umn-hall-escape','hall',57.5,66.5,(58.5,60.)),
    ('umn-plaza-normal','plaza',214.,223.,None),
    ('umn-plaza-escape','plaza',223.,231.5,(227.,228.)),
)


def download_source(path, opener=urllib.request.urlopen):
    path=Path(path)
    if path.is_file():
        if sha256_file(path)!=SOURCE_SHA256:
            raise ValueError('Cached university source fingerprint changed; refusing to replace it.')
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix('.part')
    request=urllib.request.Request(URL,headers={'User-Agent':'RoadWatch-research/1.0'})
    # A current CA bundle supplies the university issuer; TLS remains verified.
    with opener(request,context=ssl.create_default_context(cafile=certifi.where()),timeout=30) as response:
        if int(response.headers.get('Content-Length','0'))!=SOURCE_BYTES:
            raise ValueError('Unexpected source size; bounded download refused.')
        total=0
        with temporary.open('wb') as output:
            while True:
                data=response.read(min(1024*1024,SOURCE_BYTES-total+1))
                if not data:break
                total+=len(data)
                if total>SOURCE_BYTES:raise ValueError('Source response exceeded its bound.')
                output.write(data)
    if total!=SOURCE_BYTES or sha256_file(temporary)!=SOURCE_SHA256:
        raise ValueError('University source is truncated or differs from the pinned fingerprint.')
    temporary.replace(path)


def entry(plan,video,digest,root=ROOT):
    identifier,scene,start,end,onset=plan
    cfg=validate_traffic_config({'fixed_camera':True,'crowd_enabled':True,'crowd_zone':[0,0,1,1]})
    return {'id':identifier,'path':Path(video).relative_to(root).as_posix(),
        'source_sha256':digest,'source_group':SOURCE_GROUP,'source_url':URL,
        'parent_source_sha256':SOURCE_SHA256,'source_window_seconds':[start,end],
        'source_crop_pixels':[0,24,320,240],'split':'development',
        'training_overlap':'Unknown for pretrained object detector; no RoadWatch training on these inputs.',
        'publisher_behaviour':'Staged group escape' if onset else 'Normal walking in crowd demonstration',
        'display_name':'Crowd '+scene+' — '+('escape' if onset else 'normal walking'),
        'config':cfg,'config_reviewed':True,
        'labels':dict(stalled=None,wrong_way=None,crowd=bool(onset)),
        'label_basis':('AI-assisted source/visual review by Codex of the University of Minnesota demonstration. '
                      'Staged group running/escape occurs in this interval; not a confirmed stampede.' if onset else
                      'AI-assisted source/visual review by Codex: ordinary walking throughout this selected interval, before group escape.'),
        'configuration_basis':'Fixed camera; whole visible area. Uniform top-24-pixel crop removes publisher warning text from both normal and escape inputs.',
        'review_method':'AI-assisted source-demonstration and visual interval review; no detector output used for labels',
        'reviewed_at_utc':datetime.now(timezone.utc).isoformat(),
        'crowd_onset_bounds':{'earliest':onset[0]-start,'latest':onset[1]-start,'end':end-start} if onset else None,
        'label_limitations':'Compiled annotated research demonstration. Coarse onset bounds from visual review; staged escape is not crowd-crush ground truth.'}


def register(clips,path=MANIFEST,root=ROOT):
    manifest=prepare_manifest(path,root);before=deepcopy(manifest);added=[]
    for clip in clips:
        existing=next((c for c in manifest['clips'] if c['id']==clip['id']),None)
        if existing:
            if existing['source_sha256']!=clip['source_sha256'] or existing.get('parent_source_sha256')!=SOURCE_SHA256:
                raise ValueError('Existing crowd example differs; its review will not be replaced.')
            continue
        manifest['clips'].append(clip);added.append(clip['id'])
    if manifest!=before:save_manifest(manifest,path,root)
    return added


def prepare():
    DIRECTORY.mkdir(parents=True,exist_ok=True)
    source=DIRECTORY/'Crowd-Activity-All.avi';download_source(source)
    original=probe(source)
    if original!={'frames':7739,'fps':30.,'width':320,'height':240,'fourcc':original['fourcc']}:
        raise ValueError('Unexpected university source geometry or cadence.')
    binaries=list((ROOT/'tools/video-runtime/imageio_ffmpeg/binaries').glob('ffmpeg*.exe'))
    if len(binaries)!=1:raise ValueError('Install the project-local imageio-ffmpeg video runtime first.')
    clips=[]
    for plan in PLANS:
        identifier,_,start,end,_=plan
        serialized_plan=[identifier,plan[1],start,end,list(plan[4]) if plan[4] else None]
        video=ROOT/'data/evaluation'/(identifier+'.mp4');receipt_path=DIRECTORY/(identifier+'-receipt.json')
        first,last=round(start*30),round(end*30)
        if receipt_path.is_file():
            receipt=json.loads(receipt_path.read_text())
            if receipt['plan']!=serialized_plan or receipt['parent_sha256']!=SOURCE_SHA256 or sha256_file(video)!=receipt['clip_sha256']:
                raise ValueError('Cached excerpt/plan differs; refusing to overwrite it.')
        else:
            if video.exists():raise ValueError('Unreceipted crowd excerpt exists; refusing to overwrite it.')
            temporary=video.with_suffix('.building.mp4')
            subprocess.run([str(binaries[0]),'-nostdin','-hide_banner','-loglevel','error','-y',
                '-i',str(source),'-vf',f'trim=start_frame={first}:end_frame={last},setpts=N/(30*TB),crop=320:216:0:24',
                '-frames:v',str(last-first),'-an','-c:v','libx264','-preset','fast','-crf','18',
                '-r','30','-fps_mode','cfr','-pix_fmt','yuv420p','-movflags','+faststart',str(temporary)],check=True,timeout=60)
            metadata=probe(temporary,decode=True)
            if metadata['frames']!=last-first or metadata['fps']!=30 or (metadata['width'],metadata['height'])!=(320,216):
                raise ValueError('Excerpt geometry, cadence or full decoding check failed.')
            temporary.replace(video)
            write_json(receipt_path,{'plan':serialized_plan,
                'parent_sha256':SOURCE_SHA256,'clip_sha256':sha256_file(video),'source_frame_interval':[first,last],
                'crop_pixels':[0,24,320,240],'metadata':metadata,'ffmpeg_sha256':sha256_file(binaries[0])})
        clips.append(entry(plan,video,sha256_file(video)))
        print(identifier+': verified H.264 excerpt',flush=True)
    if sha256_file(source)!=SOURCE_SHA256:raise ValueError('Parent source changed during preparation.')
    print('Added crowd examples:',register(clips),flush=True)
    write_json(DIRECTORY/'preparation-receipt.json',{'schema_version':1,'source_url':URL,
        'source_bytes':SOURCE_BYTES,'source_sha256':SOURCE_SHA256,'clips':[c['id'] for c in clips],
        'scope':'Source-assisted development intervals from one montage; no held-out or stampede-accuracy claim.',
        'source_frames':7739,'source_fps':30.,'input_caption_removed':True,'training_performed':False,'live_models_modified':False})
    return clips


if __name__=='__main__':prepare()
