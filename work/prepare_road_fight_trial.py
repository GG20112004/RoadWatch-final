"""Bounded local research download; candidate windows require visual review."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import threading
import urllib.request

import cv2
from PIL import Image,ImageDraw,ImageOps

ROOT=Path.cwd();BASE=ROOT/'data/training/videos/road_fight_trial';BASE.mkdir(parents=True,exist_ok=True)
info=json.loads((ROOT/'work/road-source-probe/ucf-info.txt').read_text())
names=[item['rfilename'] for item in info['siblings']]
annotations=json.loads((ROOT/'work/road-source-probe/uca-combined.json').read_text())
PLAN=[('Fighting017_x264','train',True,[20,28]),('Fighting020_x264','train',True,[10,17]),
      ('Fighting036_x264','train',True,[0,5]),('Fighting039_x264','val',True,[120,130]),
      ('Fighting048_x264','val',True,[65,68]),('Normal_Videos572_x264','train',False,[0,8]),
      ('Normal_Videos575_x264','train',False,[65.5,69]),('Normal_Videos580_x264','train',False,[35.5,44]),
      ('Normal_Videos581_x264','val',False,[0,6]),('Normal_Videos582_x264','val',False,[37.5,45])]
lock=threading.Lock();reserved=0

def download(item):
    global reserved
    key,split,label,starts=item
    remote=next(name for name in names if name.endswith('/'+key+'.mp4'))
    url=f'https://huggingface.co/datasets/mteb/ucf-crime/resolve/{info["sha"]}/{remote}'
    path=BASE/(key+'.mp4');receipt=path.with_suffix('.receipt.json')
    if not(path.exists() and receipt.exists()):
        with urllib.request.urlopen(url,timeout=45) as response:
            length=int(response.headers.get('Content-Length','0'))
            if not 0<length<75*1024**2:raise ValueError('Missing or excessive source length')
            with lock:
                reserved+=length
                if reserved>500*1024**2:raise ValueError('Aggregate 500 MiB bound exceeded')
            temp=path.with_suffix('.mp4.part');size=0
            with temp.open('wb') as target:
                while block:=response.read(1024**2):
                    size+=len(block)
                    if size>length:raise ValueError('Source size changed')
                    target.write(block)
            if size!=length:raise ValueError('Truncated source')
            temp.replace(path)
        receipt.write_text(json.dumps(dict(url=url,bytes=size,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),revision=info['sha']),indent=2))
    saved=json.loads(receipt.read_text());actual=hashlib.sha256(path.read_bytes()).hexdigest()
    if actual!=saved['sha256']:raise ValueError('Cached source changed')
    # Every proposed six-second window is shown at four temporal positions.
    sheet=Image.new('RGB',(1280,440),'white');draw=ImageDraw.Draw(sheet);cap=cv2.VideoCapture(str(path))
    for row,start in enumerate(starts):
        for col,delta in enumerate((0,1.9,3.8,5.8)):
            cap.set(cv2.CAP_PROP_POS_MSEC,(start+delta)*1000);ok,frame=cap.read()
            if not ok:raise ValueError('Training window cannot decode')
            image=ImageOps.contain(Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)),(320,190))
            sheet.paste(image,(col*320,row*220));draw.text((col*320+3,row*220+193),f'{key} {start+delta:.1f}s',fill='black')
    cap.release();sheet.save(ROOT/'work/road-source-probe'/f'trial-{key}.jpg')
    print(f'Downloaded and sampled {key}: {saved["bytes"]/1024**2:.1f} MiB',flush=True)
    return dict(id=key,split=split,label=label,starts=starts,path=path.relative_to(ROOT).as_posix(),
                source_group='ucf:'+key,source_sha256=actual,source_url=url,publisher_annotation=annotations[key])

with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:result=list(pool.map(download,PLAN))
(ROOT/'work/road-fight-trial-proposals.json').write_text(json.dumps(result,indent=2))
print('Proposals only. Review contact sheets before constructing labelled training manifest.',flush=True)
