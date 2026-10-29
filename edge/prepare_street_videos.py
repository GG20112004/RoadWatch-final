"""Prepare bounded, attributed street MP4 pairs from already downloaded sources.

No network, training, threshold changes, or edits to the frozen evaluation set.
Run from the project root with the project's Python environment.
"""
from pathlib import Path
import hashlib
import json
import subprocess

import cv2

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'data/road_demo'
FFMPEG = ROOT / 'tools/video-runtime/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def prepare():
    original = json.loads((ROOT / 'data/evaluation/manifest.json').read_text())['clips']
    old = {item['id']: item for item in original}
    cases = []

    def pair(kind, title, source, ranges, basis, note='', status='reviewed example', events=None):
        for role, bounds in zip(('incident', 'normal'), ranges):
            source_id = source[0 if role == 'incident' else 1] if isinstance(source, tuple) else source
            metadata = old.get(source_id)
            path = ROOT / metadata['path'] if metadata else BASE / 'sources' / source_id
            receipt_path = path.with_suffix('.receipt.json')
            receipt = json.loads(receipt_path.read_text()) if receipt_path.exists() else {}
            relative = f'data/road_demo/clips/{kind}/{role}.mp4'
            output = ROOT / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            start, stop = bounds
            command = [str(FFMPEG), '-hide_banner', '-loglevel', 'error', '-nostdin', '-y',
                       '-ss', str(start), '-i', str(path), '-t', str(stop-start), '-an',
                       '-vf', "scale='min(960,iw)':-2", '-r', '30', '-c:v', 'libx264',
                       '-preset', 'fast', '-crf', '22', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(output)]
            subprocess.run(command, check=True)
            cap = cv2.VideoCapture(str(output)); fps = cap.get(cv2.CAP_PROP_FPS); count = 0
            while cap.read()[0]: count += 1
            width, height = int(cap.get(3)), int(cap.get(4)); cap.release()
            if count < 2 or fps <= 0 or output.stat().st_size > 100*1024**2:
                raise ValueError(f'Invalid output: {output}')
            labels = {kind: role == 'incident'}
            # These are target-specific negatives, not all-anomaly normal labels.
            case = dict(id=f'street-{kind}-{role}', anomaly=kind, title=title, role=role,
                        path=relative, sha256=digest(output), labels=labels,
                        reference_status=status if role == 'incident' else 'target-specific normal comparison',
                        label_basis=basis[0 if role == 'incident' else 1], limitation=note,
                        duration_seconds=count/fps, fps=fps, frames=count, size=[width,height],
                        bytes=output.stat().st_size, source_path=str(path.relative_to(ROOT)).replace('\\','/'),
                        source_sha256=digest(path), source_group=metadata['source_group'] if metadata else source_id,
                        source_url=metadata.get('source_url') if metadata else receipt.get('record',receipt.get('url',receipt.get('source_url'))),
                        source_interval_seconds=[start,stop], transcoding='H.264 MP4, audio removed, width at most 960; full scene retained; 30 FPS',
                        reviewer='AI-assisted sampled-frame visual review and publisher annotations; not a human adjudicated benchmark',
                        use='Curated development demonstration; training overlap unknown; not held-out evaluation',
                        detection_route='Actual anomaly video: accident and fight models' if kind in ('accident','fight') else 'Preview/reference only in this library; scene rules need camera-specific configuration',
                        receipt=receipt)
            if role == 'incident' and events: case['approximate_event_seconds'] = events
            cases.append(case)
            print(f'{case["id"]}: {count/fps:.1f}s, {output.stat().st_size/1024**2:.1f} MiB',flush=True)

    pair('accident','Road accident',('accident-gallery-05','traffic-review-01'),[(0,5.96),(0,20)],
         ['ACCIDENT authors label the street collision T-bone; previously reviewed development example.',
          'Previously human-reviewed ordinary road traffic; no collision observed in this excerpt.'])
    pair('fight','Street fight','Fighting027_x264.mp4',[(60,100),(10,35)],
         ['UCF-Crime Fighting027; UCA annotations and visual review show people fighting in the street.',
          'Pre-fight street excerpt: motorcycles and pedestrians; no fight observed.'],
         'Night footage, small people and occlusion. Fight training overlap is unknown. Shares a source with the crowd proxy.',events=[10,35])
    pair('fall','Pedestrian fall at a road crossing',('RSU_3_with_fall.MOV','RSU_3_no_fall.MOV'),[(24,55),(24,55)],
         ['Publisher with_fall scenario 3; person visibly falls on the marked road crossing around source 39–40s and gets up around 45s.',
          'Publisher matched no_fall scenario 3; pedestrians cross the same road without falling.'],
         'Staged research recordings, not spontaneous accident footage. Both recordings form one scenario group.',
         'staged positive',events=[15,21])
    for case in cases[-2:]:case['source_group']='zenodo:18375218:scenario-3'
    # OTA is intentionally kept outside the old accident/fight manifest.
    ota=ROOT/'data/evaluation/ota-roundabout-wrong-way-01.mp4'
    cap=cv2.VideoCapture(str(ota)); duration=cap.get(7)/cap.get(5);cap.release()
    old['ota-road']={'path':str(ota.relative_to(ROOT)), 'source_group':'starwit/overhead-traffic-anomalies:category22',
                     'source_url':'https://huggingface.co/datasets/starwit/overhead-traffic-anomalies'}
    pair('wrong_way','Wrong-way road travel',('ota-road','traffic-review-02'),[(0,duration),(0,20)],
         ['Publisher category 22 and prior original-clock review identify wrong-direction travel at the roundabout.',
          'Previously human-reviewed ordinary road traffic; no wrong-way vehicle observed.'],
         'Viewing MP4 uses a regular frame clock. Original OTA capture timestamps are irregular; use the original timestamp sidecar for rule evaluation.')
    pair('stopped_vehicle','Stopped highway vehicle','njit-stopped-road.mp4',[(25,70),(75,100)],
         ['NJIT/NJDOT publisher stopped-vehicle demonstration: highlighted vehicle remains at the same road position while surrounding traffic passes, source approximately 40–62s.',
          'Same highway after the highlighted stop; moving traffic without a highlighted stationary vehicle in this excerpt.'],
         'Publisher-processed footage includes burned-in detector boxes/text. Cause unknown: this does not prove a mechanical breakdown. Not a clean detection benchmark.',
         'publisher-highlighted stopped vehicle',events=[15,37])
    pair('crowd_risk','Street crowd fleeing / commotion proxy','Fighting027_x264.mp4',[(99,115),(35,58)],
         ['UCA describes people running down the road at source 105.5–111.5s; visual review shows crowd dispersal after a fight.',
          'People stand or walk dispersed in the street before the fight.'],
         'A fleeing/commotion proxy only: not verified crowd crush or stampede, and not a calibrated risk percentage. Shares the street fight source; not an independent sample.',
         'proxy only — not a stampede label',events=[6.5,12.5])
    pair('restricted_zone','Roadside gated boundary entry','Burglary039_x264.mp4',[(150,205),(0,20)],
         ['Publisher Burglary039; gate opens and a car crosses the roadside property boundary. The street is visible beyond the gate.',
          'Closed roadside gate; no crossing of this boundary observed.'],
         'Provisional boundary-entry proxy. The view includes a private courtyard, so it is not a street-only intrusion benchmark. Permission cannot be established from video; configure a genuinely restricted boundary before alerts.',
         'provisional roadside boundary proxy',events=[25,50])
    pair('mugging','Attempted roadside bag robbery','Robbery032_x264.mp4',[(28,50),(0,22)],
         ['UCF-Crime Robbery032; UCA describes roadside struggle for a backpack at 33.2–46.8s; visible attempted bag robbery.',
          'Pre-event roadside pedestrians and motorcycles; no bag-grabbing observed in this excerpt.'],
         'Manual-review example. There is no dedicated mugging classifier in the project. A fight alert cannot establish theft or motive.',events=[5.2,18.8])
    manifest=dict(schema_version=1, categories=8, clips=cases,
        policy='Local demonstration pairs only. Target-specific labels; shared source intervals are not independent tests. No training or accuracy claim.',
        attribution={'falls':'Ramon Sanchez-Iborra et al., Dataset for multi-perspective traffic video analysis, Zenodo 18375218, CC BY 4.0.',
                     'ucf':'UCF-Crime footage via mteb mirror; UCA temporal descriptions via Xuange923/Surveillance-Video-Understanding. Video redistribution rights not established.',
                     'stopped_vehicle':'NJIT/NJDOT public stopped-vehicle processed demonstration; educational local use.'},
        excluded=[{'source':'Burglary084_x264.mp4','reason':'Narrow property corridor, not a road/street scene.'}])
    (BASE/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')


if __name__=='__main__':prepare()
