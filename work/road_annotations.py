import concurrent.futures
import io
import json
from pathlib import Path
import re
import urllib.request
import zipfile

OUT=Path('work/road-source-probe')
def fetch(url,limit=16_000_000):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'RoadWatch-research/1.0'}),timeout=30) as response:data=response.read(limit+1)
    if len(data)>limit:raise ValueError('Response bound exceeded')
    return data

def annotations():
    listing=json.loads(fetch('https://api.github.com/repos/Xuange923/Surveillance-Video-Understanding/contents/UCF%20Annotation/json'))
    print('UCA_FILES',[(x['name'],x['size'])for x in listing])
    combined={}
    for item in listing:
        if item['name'].endswith('.json'):
            data=fetch(item['download_url']);(OUT/item['name']).write_bytes(data)
            obj=json.loads(data);combined.update(obj)
    (OUT/'uca-combined.json').write_text(json.dumps(combined),encoding='utf-8')
    for key,item in combined.items():
        sentences=item.get('sentences',[]);whole=' '.join(sentences).lower()
        if (key.lower().startswith(('fighting','robbery','burglary')) or '/Fighting/' in key or '/Robbery/' in key) and any(term in whole for term in ('street','road','sidewalk','pavement','fence')):
            selected=[(time,sentence)for time,sentence in zip(item['timestamps'],sentences)if any(word in sentence.lower()for word in ('street','sidewalk','road','fell','fall','fence','crowd'))]
            print('MATCH',key,json.dumps(selected[:9]))

class RemoteZip(io.RawIOBase):
    def __init__(self,url,size):self.url,self.size,self.pos,self.used=url,size,0,0
    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.pos
    def seek(self,offset,whence=0):
        self.pos=offset if whence==0 else self.pos+offset if whence==1 else self.size+offset
        return self.pos
    def read(self,n=-1):
        n=self.size-self.pos if n<0 else min(n,self.size-self.pos)
        if not n:return b''
        if n>3_000_000 or self.used+n>6_000_000:raise ValueError('ZIP metadata download bound exceeded')
        start,end=self.pos,self.pos+n-1
        req=urllib.request.Request(self.url+f'?rw_start={start}&rw_end={end}',headers={'Range':f'bytes={start}-{end}','User-Agent':'RoadWatch-research/1.0'})
        with urllib.request.urlopen(req,timeout=30) as response:
            if response.status!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/'):raise ValueError('Server did not honor bounded ZIP range')
            data=response.read(n+1)
        if len(data)!=n:raise ValueError('Invalid ZIP range length')
        self.used+=n;self.pos+=n;return data

def fall_zip():
    meta=json.loads((OUT/'fall-zenodo.txt').read_text());file=meta['files'][0]
    remote=RemoteZip(file['links']['self'],file['size'])
    with zipfile.ZipFile(remote) as archive:
        listing=[{'name':x.filename,'compressed_bytes':x.compress_size,'bytes':x.file_size,'offset':x.header_offset,'method':x.compress_type,'crc':x.CRC}for x in archive.infolist()]
    (OUT/'fall-zip-members.json').write_text(json.dumps(listing,indent=2),encoding='utf-8')
    print('FALL_MEMBERS',json.dumps(listing[:50]),'metadata_bytes',remote.used)

with concurrent.futures.ThreadPoolExecutor(2) as pool:
    futures=[pool.submit(annotations),pool.submit(fall_zip)]
    for f in futures:
        try:f.result()
        except Exception as e:print('ERROR',type(e).__name__,str(e))
