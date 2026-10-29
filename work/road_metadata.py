import concurrent.futures
import json
from pathlib import Path
import urllib.parse
import urllib.request

OUT=Path('work/road-source-probe')
urls={
 'uca-annotation':'https://api.github.com/repos/Xuange923/Surveillance-Video-Understanding/contents/UCF%20Annotation',
 'fall-zenodo':'https://zenodo.org/api/records/18375218',
 'njit-stopped-times':'https://web.njit.edu/~cliu/NJDOT/stopped-veh/stopped-veh.txt',
 'njit-wrong-times':'https://web.njit.edu/~cliu/NJDOT/wrong-way/wrong-way.txt',
}
def get(item):
    key,url=item
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'RoadWatch-research/1.0'}),timeout=25) as response:data=response.read(4_000_001)
        if len(data)>4_000_000:raise ValueError('Metadata too large')
        text=data.decode();(OUT/(key+'.txt')).write_text(text,encoding='utf-8')
        if key=='fall-zenodo':
            obj=json.loads(text)
            return key,{'license':obj['metadata'].get('license'),'files':[{k:f.get(k) for k in ('key','size','links')}for f in obj['files']]}
        if key=='uca-annotation':return key,[(x['name'],x['url'])for x in json.loads(text)]
        return key,text[:1800]
    except Exception as error:return key,str(error)
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    for result in pool.map(get,urls.items()):print(json.dumps(result))
