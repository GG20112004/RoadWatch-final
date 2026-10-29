"""SHA and sampled-frame duplicate screen only; frozen sources never inferred."""
from pathlib import Path
import sys,json,hashlib
import cv2,numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'work/tad_review'))
from screen_street_pedestrians import fingerprint
OUT=ROOT/'work/demo_rules/clip_refresh'


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def read(p):return json.loads(p.read_text())


def main():
    frozen=read(OUT/'frozen-reference-manifests.json');paths=set(frozen['media'])
    # Read additional frozen plans/manifests, retaining byte digests.
    def walk(v):
        if isinstance(v,dict):
            for x in v.values():walk(x)
        elif isinstance(v,list):
            for x in v:walk(x)
        elif isinstance(v,str) and v.lower().endswith(('.mp4','.avi','.mov','.mkv')) and (ROOT/v).is_file():paths.add(v)
    for p in (ROOT/'data/evaluation').rglob('*.json'):
        if 'frozen' in p.name or 'test' in p.name:
            frozen['manifests'][p.relative_to(ROOT).as_posix()]=sha(p);walk(read(p))
    queries=[ROOT/'data/external/mot20_street_pedestrians/raw/MOT20-04-raw.mp4',ROOT/'data/external/mot17_street_pedestrians/raw/MOT17-04-DPM-raw.mp4']
    queries.extend((OUT/'weapon_candidates').glob('*.webm'))
    # Prior 21 Oct reference cache includes held media and consumed-source references.
    references=read(ROOT/'work/tad_review/source_research/weapon_metadata/reference-fingerprints.json')
    bypath={r['path']:r for r in references};frozen_refs=[]
    for path in sorted(paths):
        p=ROOT/path;digest=sha(p);row=bypath.get(path)
        if row is None or row['sha256']!=digest:row=fingerprint(path,digest,count=32)
        frozen_refs.append({**row,'frozen':True});bypath[path]={**row,'frozen':True}
    references=list(bypath.values())
    # Also cover previous weapon acquisitions (outside that cache by design).
    for directory in (ROOT/'data/external').glob('weapon_*'):
        p=directory/'media-fingerprints.json'
        if p.is_file():references.extend(read(p))
    descriptors=[];lookup=[]
    for r in references:
        for s in r.get('samples',[]):
            if s.get('gray_std',99)>=12:descriptors.append(s['ahash']);lookup.append((r,s))
    matrix=np.asarray(descriptors,np.uint8);matcher=cv2.BFMatcher(cv2.NORM_HAMMING)
    reports=[]
    for p in queries:
        query=fingerprint(p.relative_to(ROOT).as_posix(),sha(p),count=48)
        exact=[r['path'] for r in references if r['sha256']==query['sha256']]
        frozen_exact=[r['path'] for r in frozen_refs if r['sha256']==query['sha256']]
        samples=[s for s in query['samples'] if s['gray_std']>=12];hits=[]
        if samples:
            nn=matcher.radiusMatch(np.asarray([s['ahash'] for s in samples],np.uint8),matrix,maxDistance=8.01)
            for i,matches in enumerate(nn):
                for hit in matches:
                    ref,s=lookup[hit.trainIdx]
                    if ref['path']==query['path']:continue
                    ph=sum((a^b).bit_count() for a,b in zip(samples[i]['phash'],s['phash']))
                    if ph<=12 and not any(h['reference']==ref['path'] for h in hits):
                        hits.append(dict(reference=ref['path'],frozen=ref.get('frozen',False),ahash=int(hit.distance),phash=ph,
                                         candidate_seconds=samples[i]['seconds'],reference_seconds=s.get('seconds'),
                                         reference_sha256=ref['sha256'],reference_current_sha256=sha(ROOT/ref['path']) if (ROOT/ref['path']).is_file() else None))
        row=dict(path=query['path'],sha256=query['sha256'],samples=len(query['samples']),exact_matches=exact,
                 frozen_exact_matches=frozen_exact,perceptual_hits=hits,
                 no_frozen_match=not frozen_exact and not any(h['frozen'] for h in hits),
                 cache_caveat='Full existing-media cache from21Oct, plus fresh-SHA-checked frozen references and freshly checked potential-hit references. Sparse hashes cannot prove independence.')
        reports.append(row);print(json.dumps({k:v for k,v in row.items() if k!='perceptual_hits'}), 'perceptual_hits',len(hits),flush=True)
    assert all(sha(ROOT/p)==h for p,h in frozen['manifests'].items())
    report=dict(method='Exact SHA256 plus48 sampled full/border-trim aHash<=8 AND pHash<=12, low-texture samples omitted. No detector on frozen media.',
                reference_records=len(references),reference_descriptors=len(matrix),frozen_reference_count=len(frozen_refs),
                frozen_manifest_sha256=frozen['manifests'],frozen_manifests_unchanged=True,queries=reports)
    (OUT/'dedup-report.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':main()
