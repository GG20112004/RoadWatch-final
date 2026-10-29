import concurrent.futures
import hashlib
import json
from pathlib import Path
import urllib.request

OUT=Path('data/road_demo/sources');OUT.mkdir(parents=True,exist_ok=True)
revision=json.loads(Path('work/road-source-probe/ucf-info.txt').read_text())['sha']
items=[('Fighting','Fighting027_x264'),('Robbery','Robbery032_x264'),('Burglary','Burglary084_x264')]

def download(pair):
    kind,name=pair;path=OUT/(name+'.mp4');receipt=path.with_suffix('.receipt.json')
    if path.is_file() and receipt.is_file():return name,'cached'
    url=f'https://huggingface.co/datasets/mteb/ucf-crime/resolve/{revision}/videos/{kind}/{name}.mp4'
    request=urllib.request.Request(url,headers={'User-Agent':'RoadWatch-research/1.0'})
    digest=hashlib.sha256();used=0;temp=path.with_suffix('.mp4.part')
    with urllib.request.urlopen(request,timeout=40) as response,temp.open('wb') as output:
        size=response.headers.get('Content-Length')
        if size and int(size)>90*1024**2:raise ValueError('Source exceeds 90 MiB bound')
        while chunk:=response.read(1024**2):
            used+=len(chunk)
            if used>90*1024**2:raise ValueError('Source exceeds 90 MiB bound')
            output.write(chunk);digest.update(chunk)
    temp.replace(path)
    receipt.write_text(json.dumps({'url':url,'revision':revision,'sha256':digest.hexdigest(),'bytes':used,
        'source_dataset':'UCF-Crime; public mteb mirror','annotation_dataset':'UCA CVPR 2024',
        'reuse':'Educational local research copy; original heterogeneous source-video rights not inferred from mirror license'},indent=2),encoding='utf-8')
    return name,used
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    for result in pool.map(download,items):print(result,flush=True)

for name in ('Burglary083_x264','Burglary040_x264'):
    obj=json.loads(Path('work/road-source-probe/uca-combined.json').read_text())[name]
    print(name,json.dumps(obj))
