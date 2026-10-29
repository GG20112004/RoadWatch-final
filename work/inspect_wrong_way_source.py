import json
import argparse
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge.prepare_traffic_positives import BoundedSource, BASE, API, DIRECTORY

parser=argparse.ArgumentParser()
parser.add_argument('--clip',default='ota-wrong-way-01')
parser.add_argument('--offset-ms',type=int,default=0)
parser.add_argument('--duration-ms',type=int)
args=parser.parse_args()
identifier=args.clip
clip=next(c for c in json.loads((DIRECTORY/'receipt.json').read_text())['clips'] if c['id']==identifier)
source=BoundedSource(budget=5*1024*1024)
files=json.loads(source.get(API+clip['scene']+'/testdata',limit=200000))
metadata=next(r for r in files if r['path'].endswith('object_detections.json'))
url=BASE+metadata['path']
target=clip['start_ms']+args.offset_ms
finish=target+args.duration_ms if args.duration_ms is not None else clip['end_ms']
if not 0<=args.offset_ms or not target<finish:
    raise ValueError('Requested source interval must be positive and ordered.')
pattern=re.compile(rb'\n  \{\s*"timestamp": \d+.*?\n  \}', re.S)
def records(data):
    return [json.loads(match.group()) for match in pattern.finditer(data)]
low, high=0,metadata['size']-1
for index in range(24):
    mid=(low+high)//2
    data=source.get(url, mid, min(metadata['size']-1,mid+65535))
    rows=records(data)
    if not rows or any(a['timestamp']>=b['timestamp'] for a,b in zip(rows,rows[1:])):
        raise ValueError('Metadata slice lacks sorted complete records')
    first,last=rows[0]['timestamp'],rows[-1]['timestamp']
    print(index,mid,first,last,flush=True)
    if first<=target<=last or high-low<131072:
        break
    if last<target: low=mid+65536
    else: high=mid
start=max(0,mid-131072)
data=source.get(url,start,min(metadata['size']-1,mid+524287))
rows=records(data)
while rows[-1]['timestamp']<finish-300:
    next_start=start+len(data)
    data+=source.get(url,next_start,min(metadata['size']-1,next_start+524287))
    rows=records(data)
selected=[row for row in rows if target<=row['timestamp']<=finish]
if not selected or selected[-1]['timestamp']<finish-300:
    raise ValueError('Bounded metadata interval does not cover clip')
suffix=('-offset-'+str(args.offset_ms)) if args.offset_ms else ''
path=DIRECTORY/(identifier+suffix+'-source-detections.json')
path.write_text(json.dumps({'revision':'a850526f75efb820361b552c1409c3dd0c78a75c',
    'path':metadata['path'],'range_start':start,'range_bytes':len(data),'downloaded_bytes':source.used,
    'frames':selected},indent=2))
key=clip['object_id']
matches=[(row['timestamp'],d) for row in selected for d in row['detections'] if d['object_id']==key]
print('Annotated object observations:',len(matches),flush=True)
for time,det in matches[::max(1,len(matches)//10)]:
    print(round((time-target)/1000,3),det,flush=True)
print('Source check saved:',path,'bounded transfer',source.used,flush=True)
