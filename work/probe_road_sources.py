import concurrent.futures
import json
from pathlib import Path
import re
import urllib.request

OUT=Path('work/road-source-probe');OUT.mkdir(exist_ok=True)
URLS={
 'ucf-tree':'https://huggingface.co/api/datasets/mteb/ucf-crime/tree/main/videos',
 'ucf-fighting':'https://huggingface.co/api/datasets/mteb/ucf-crime/tree/main/videos/Fighting',
 'ucf-robbery':'https://huggingface.co/api/datasets/mteb/ucf-crime/tree/main/videos/Robbery',
 'uca-github':'https://api.github.com/repos/Xuange923/Surveillance-Video-Understanding/contents',
 'njit':'https://web.njit.edu/~cliu/NJDOT/DEMOS.html',
 'fall-paper':'https://www.nature.com/articles/s41597-026-06907-y',
 'ucf-info':'https://huggingface.co/api/datasets/mteb/ucf-crime',
}
def fetch(item):
    key,url=item
    try:
        request=urllib.request.Request(url,headers={'User-Agent':'RoadWatch-educational-demo/1.0'})
        with urllib.request.urlopen(request,timeout=25) as response:data=response.read(2_000_001)
        if len(data)>2_000_000:raise ValueError('Metadata limit exceeded')
        text=data.decode('utf-8')
        (OUT/(key+'.txt')).write_text(text,encoding='utf-8')
        if key=='njit':return key,re.findall(r'(?:src|href)=["\']([^"\']+(?:mp4|csv|txt))',text)
        if key=='fall-paper':return key,re.findall(r'https?[^"<> ]+(?:figshare|zenodo|mendeley)[^"<> ]*',text)
        obj=json.loads(text)
        if key=='ucf-info':return key,{'sha':obj.get('sha'),'gated':obj.get('gated')}
        return key,[{'path':row.get('path') or row.get('name'),'size':row.get('size'),'download_url':row.get('download_url')}for row in obj][:80]
    except Exception as error:return key,str(error)
with concurrent.futures.ThreadPoolExecutor(5) as pool:
    for result in pool.map(fetch,URLS.items()):print(json.dumps(result))
