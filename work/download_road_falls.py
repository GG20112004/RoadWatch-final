"""Download only two selected ZIP members, never the 10 GB archive."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import shutil
import struct
import urllib.request
import zlib

ROOT=Path.cwd();OUT=ROOT/'data/road_demo/sources';OUT.mkdir(parents=True,exist_ok=True)
metadata=json.loads((ROOT/'work/road-source-probe/fall-zenodo.txt').read_text())
url=metadata['files'][0]['links']['self']
members=json.loads((ROOT/'work/road-source-probe/fall-zip-members.json').read_text())
selected=[m for m in members if m['name'].endswith(('RSU_3_no_fall.MOV','RSU_3_with_fall.MOV'))]
assert len(selected)==2 and sum(m['compressed_bytes'] for m in selected)<750*1024**2
if shutil.disk_usage(ROOT).free<3*1024**3:raise RuntimeError('Need 3 GiB free space for bounded source extraction.')

def range_bytes(start,end):
    request=urllib.request.Request(url+f'?rw_start={start}&rw_end={end}',headers={'Range':f'bytes={start}-{end}','User-Agent':'RoadWatch-research/1.0'})
    with urllib.request.urlopen(request,timeout=40) as response:
        if response.status!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/'):
            raise ValueError('ZIP server ignored exact byte range; refusing full archive')
        data=response.read(end-start+2)
    if len(data)!=end-start+1:raise ValueError('Truncated or oversized byte range')
    return data

def prepare(member):
    name=Path(member['name']).name
    target=OUT/name
    receipt=target.with_suffix('.receipt.json')
    if target.is_file() and receipt.is_file():
        data=json.loads(receipt.read_text())
        if hashlib.sha256(target.read_bytes()).hexdigest()==data['sha256']:
            print('CACHED',name,flush=True);return
        raise ValueError('Cached fall source differs')
    header=range_bytes(member['offset'],member['offset']+29)
    if header[:4]!=b'PK\x03\x04' or member['method']!=8:raise ValueError('Unsupported ZIP entry')
    filename_len,extra_len=struct.unpack_from('<HH',header,26)
    start=member['offset']+30+filename_len+extra_len
    chunk_size=8*1024**2
    ranges=[(n,min(member['compressed_bytes'],n+chunk_size))for n in range(0,member['compressed_bytes'],chunk_size)]
    chunks=OUT/(name+'.chunks');chunks.mkdir(exist_ok=True)
    def download(pair):
        a,b=pair;part=chunks/f'{a:012d}.part'
        if not part.is_file() or part.stat().st_size!=b-a:
            data=range_bytes(start+a,start+b-1);part.write_bytes(data)
        print('RANGE',name,b,'/',member['compressed_bytes'],flush=True)
        return part
    with concurrent.futures.ThreadPoolExecutor(4) as pool:parts=list(pool.map(download,ranges))
    decoder=zlib.decompressobj(-15);crc=0;size=0;digest=hashlib.sha256();temporary=target.with_suffix('.MOV.part')
    with temporary.open('wb') as output:
        for part in parts:
            data=decoder.decompress(part.read_bytes());size+=len(data)
            if size>member['bytes']:raise ValueError('ZIP output exceeds declared size')
            crc=zlib.crc32(data,crc);digest.update(data);output.write(data)
        data=decoder.flush();output.write(data);crc=zlib.crc32(data,crc);digest.update(data);size+=len(data)
    if size!=member['bytes'] or crc!=member['crc'] or not decoder.eof:raise ValueError('Selected fall ZIP member failed size/CRC integrity')
    temporary.replace(target)
    receipt.write_text(json.dumps({'source_url':url,'record':'https://zenodo.org/records/18375218',
        'zip_member':member,'sha256':digest.hexdigest(),'extracted_bytes':size,
        'downloaded_compressed_bytes':member['compressed_bytes'],'whole_archive_downloaded':False,
        'license':'CC BY 4.0; retain author attribution','staged_fall_dataset':True},indent=2),encoding='utf-8')
    for part in parts:part.unlink()
    chunks.rmdir()
    print('VERIFIED',name,size,flush=True)

for member in selected:prepare(member)
