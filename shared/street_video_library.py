"""Separate curated viewing library; never substitutes for frozen evaluation data."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=Path('data/road_demo/manifest.json')


@lru_cache(maxsize=64)
def _fingerprint(path,size,mtime):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def street_videos(root=ROOT):
    root=Path(root).resolve();manifest=root/MANIFEST
    if not manifest.is_file():return {}
    data=json.loads(manifest.read_text(encoding='utf-8'))
    if data.get('schema_version')!=1:raise ValueError('Unsupported street library version.')
    result={}
    for entry in data['clips']:
        path=(root/entry['path']).resolve()
        if not path.is_relative_to(root/'data/road_demo/clips') or path.suffix.lower()!='.mp4':
            raise ValueError('Street video path escaped its library.')
        stat=path.stat()
        if not 0<stat.st_size<=100*1024**2:raise ValueError('Street video exceeds its size limit.')
        if _fingerprint(str(path),stat.st_size,stat.st_mtime_ns)!=entry['sha256']:
            raise ValueError('Street video differs from its reviewed fingerprint.')
        if entry['id'] in result:raise ValueError('Duplicate street video identifier.')
        result[entry['id']]={**entry,'absolute_path':path}
    for kind in {item['anomaly'] for item in result.values()}:
        roles=[item['role'] for item in result.values() if item['anomaly']==kind]
        if sorted(roles)!=['incident','normal']:raise ValueError('Street library pair is incomplete.')
    return result
