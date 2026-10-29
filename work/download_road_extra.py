import concurrent.futures
import hashlib
import json
from pathlib import Path
import urllib.request
import cv2
from PIL import Image,ImageDraw,ImageOps

OUT=Path('data/road_demo/sources');revision=json.loads(Path('work/road-source-probe/ucf-info.txt').read_text())['sha']
items={
 'Burglary039_x264.mp4':f'https://huggingface.co/datasets/mteb/ucf-crime/resolve/{revision}/videos/Burglary/Burglary039_x264.mp4',
 'njit-stopped-road.mp4':'https://web.njit.edu/~cliu/NJDOT/stopped-veh/CCTV_1-2014-9-4-11-0.mp4',
}
def get(pair):
    name,url=pair;path=OUT/name;receipt=path.with_suffix('.receipt.json')
    if not (path.is_file() and receipt.is_file()):
        used=0;digest=hashlib.sha256();temporary=path.with_suffix('.mp4.part')
        with urllib.request.urlopen(url,timeout=30) as response,temporary.open('wb') as output:
            if int(response.headers.get('Content-Length','0'))>90*1024**2:raise ValueError('Source exceeds 90 MiB bound')
            while chunk:=response.read(1024**2):
                used+=len(chunk)
                if used>90*1024**2:raise ValueError('Source exceeds 90 MiB bound')
                output.write(chunk);digest.update(chunk)
        temporary.replace(path)
        receipt.write_text(json.dumps({'url':url,'sha256':digest.hexdigest(),'bytes':used,
            'reuse':'Educational local research demonstration; source-video redistribution rights not established'},indent=2),encoding='utf-8')
    capture=cv2.VideoCapture(str(path));fps=capture.get(cv2.CAP_PROP_FPS);count=capture.get(cv2.CAP_PROP_FRAME_COUNT)
    duration=count/fps
    times=[0,10,20,30,35,40,50,60,70,80,100,120]if name.startswith('njit')else[0,10,30,60,90,130,160,180,200,230,260,300]
    canvas=Image.new('RGB',(960,820),'white');draw=ImageDraw.Draw(canvas)
    for index,t in enumerate(times):
        if t>=duration:continue
        capture.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,frame=capture.read()
        if ok:
            image=ImageOps.contain(Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)),(320,180))
            x,y=index%3*320,index//3*205;canvas.paste(image,(x,y));draw.text((x+4,y+182),f'{name[:17]} {t}s',fill='black')
    capture.release();canvas.save(Path('work/road-source-probe')/(name+'.jpg'))
    print(name,{'fps':fps,'frames':count,'duration':duration},flush=True)
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    for result in pool.map(get,items.items()):pass
