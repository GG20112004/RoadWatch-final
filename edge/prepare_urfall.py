"""Four predetermined academic RGB sequences from the official URFD site."""
import csv
from datetime import datetime, timezone
import io
import json
import math
import re
import subprocess
import urllib.request
import zipfile

import cv2
import numpy as np

from edge.prepare_detrac import write_json
from shared.evaluation import ROOT
from shared.incidents import sha256_file

PAGE = 'https://fenix.ur.edu.pl/~mkepski/ds/uf.html'
BASE = 'https://fenix.ur.edu.pl/~mkepski/ds/data/'
DIRECTORY = ROOT/'data/evaluation/urfall'
MANIFEST = DIRECTORY/'manifest.json'
PLAN = ('fall-01', 'fall-02', 'adl-01', 'adl-02')
MAX_TOTAL_BYTES = 272 * 1024 * 1024
PNG_NUMBER = re.compile(r'^(fall|adl)-\d{2}-cam0-rgb-(\d+)\.png$')


def download(name, limit):
    """Bounded streaming; cached first-download fingerprints cannot be changed."""
    path = DIRECTORY/name
    receipt_path = DIRECTORY/(name+'.receipt.json')
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
        if not path.is_file() or path.stat().st_size != receipt['bytes'] or sha256_file(path) != receipt['sha256']:
            raise ValueError('Cached URFD source differs from its receipt: '+name)
        if receipt['url'] != BASE+name or receipt['bytes'] > limit:
            raise ValueError('URFD source provenance/bound differs: '+name)
        return receipt
    if path.exists():
        raise ValueError('Unverified URFD file exists; refusing to adopt or overwrite: '+name)
    request = urllib.request.Request(BASE+name, headers={'User-Agent': 'RoadWatch-academic-development-check/1.0'})
    partial = path.with_suffix(path.suffix+'.partial')
    count = 0
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.geturl() != BASE+name:
            raise ValueError('Unexpected official-source redirect.')
        expected = int(response.headers.get('Content-Length', '0'))
        if expected <= 0 or expected > limit:
            raise ValueError('Source size unavailable or exceeds the bounded subset.')
        with partial.open('wb') as output:
            while True:
                block = response.read(min(256*1024, limit-count+1))
                if not block:
                    break
                count += len(block)
                if count > limit:
                    raise ValueError('Source response exceeded its bound.')
                output.write(block)
        if count != expected:
            raise ValueError('Official source is truncated.')
        metadata = {'last_modified':response.headers.get('Last-Modified'), 'etag':response.headers.get('ETag')}
    partial.replace(path)
    receipt = {'url':BASE+name, 'bytes':count, 'sha256':sha256_file(path),
               'downloaded_at_utc':datetime.now(timezone.utc).isoformat(), **metadata}
    write_json(receipt_path, receipt)
    print(f'Cached {name}: {count/1e6:.1f} MB', flush=True)
    return receipt


def source_clock(text):
    result = {}
    previous = -1
    previous_number = 0
    for row in csv.reader(io.StringIO(text)):
        if not row:
            continue
        number, milliseconds = int(row[0]), float(row[1])
        if number <= previous_number or not math.isfinite(milliseconds) or milliseconds <= previous:
            raise ValueError('URFD source clock must have unique frames and increasing timestamps.')
        result[number] = milliseconds/1000
        previous = milliseconds
        previous_number = number
    if not result:
        raise ValueError('Empty URFD source clock.')
    return result


def image_entries(archive, sequence):
    entries = []
    for entry in archive.infolist():
        if entry.is_dir():
            continue
        # No extraction: only exact expected basenames inside an optional source folder.
        name = entry.filename.rsplit('/', 1)[-1]
        match = PNG_NUMBER.fullmatch(name)
        if not match or not name.startswith(sequence+'-cam0-rgb-') or '..' in entry.filename.split('/'):
            raise ValueError('Unexpected URFD RGB archive member: '+entry.filename)
        if not 0 < entry.file_size <= 3*1024*1024:
            raise ValueError('URFD PNG exceeds the bounded frame size.')
        entries.append((int(match[2]), entry))
    entries.sort(key=lambda pair:pair[0])
    if not 31 <= len(entries) <= 1500 or [number for number, _ in entries] != list(range(1,len(entries)+1)):
        raise ValueError('RGB archive requires a complete unique consecutive frame sequence.')
    return entries


def decode_image(archive, entry):
    image = cv2.imdecode(np.frombuffer(archive.read(entry),dtype=np.uint8),cv2.IMREAD_COLOR)
    if image is None or image.shape[0] > 2048 or image.shape[1] > 2048:
        raise ValueError('Invalid or oversized RGB source frame.')
    return image


def posture_rows(text, sequence):
    rows = []
    for row in csv.reader(io.StringIO(text)):
        if row and row[0] == sequence:
            number, label = int(row[1]), int(row[2])
            if number <= 0 or label not in (-1,0,1):
                raise ValueError('Invalid published depth-posture label.')
            rows.append({'frame_number':number, 'depth_posture':label})
    if not rows:
        raise ValueError('No publisher posture references for selected sequence.')
    return rows


def prepare():
    DIRECTORY.mkdir(parents=True,exist_ok=True)
    if MANIFEST.exists():
        manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
        if manifest['plan'] != list(PLAN):
            raise ValueError('Predetermined URFD subset changed.')
        for relative, digest in manifest['file_sha256'].items():
            if sha256_file(ROOT/relative) != digest:
                raise ValueError('Prepared URFD input differs: '+relative)
        print('Verified cached four-sequence URFD preparation.',flush=True)
        return manifest
    files = {}
    for sequence in PLAN:
        files[sequence+'-cam0-rgb.zip'] = 100*1024*1024
        files[sequence+'-data.csv'] = 1024*1024
    files.update({'urfall-cam0-falls.csv':5*1024*1024,'urfall-cam0-adls.csv':5*1024*1024})
    receipts = {}
    for name, limit in files.items():
        receipts[name] = download(name,min(limit,MAX_TOTAL_BYTES-sum(r['bytes'] for r in receipts.values())))
    clips = []
    for sequence in PLAN:
        archive_path = DIRECTORY/(sequence+'-cam0-rgb.zip')
        clock = source_clock((DIRECTORY/(sequence+'-data.csv')).read_text(encoding='utf-8'))
        reference_file = DIRECTORY/('urfall-cam0-falls.csv' if sequence.startswith('fall') else 'urfall-cam0-adls.csv')
        postures = posture_rows(reference_file.read_text(encoding='utf-8'),sequence)
        with zipfile.ZipFile(archive_path) as archive:
            entries = image_entries(archive, sequence)
            if any(number not in clock for number,_ in entries):
                raise ValueError('RGB frame has no published timestamp.')
            size = None
            # Lossless original PNGs remain the inference input; no frame folders are extracted.
            for _,entry in entries:
                image = decode_image(archive,entry)
                if size is None:
                    size = list(image.shape[:2])
                elif list(image.shape[:2]) != size:
                    raise ValueError('Source dimensions changed within a sequence.')
            if any(row['frame_number'] > len(entries) for row in postures):
                raise ValueError('Depth reference does not fit selected RGB frame numbers.')
        clips.append({'id':'urfd-'+sequence, 'sequence':sequence,
                      'source_group':'URFD:'+sequence, 'split':'development',
                      'path':archive_path.relative_to(ROOT).as_posix(),
                      'source_sha256':receipts[archive_path.name]['sha256'],
                      'frame_count':len(entries), 'size_hw':size,
                      'source_times_seconds':[clock[number] for number,_ in entries],
                      'labels':{'fall':sequence.startswith('fall'), 'fight':None},
                      'label_basis':'Official fall-versus-ADL sequence category; fighting is not annotated.',
                      'depth_posture_reference':postures,
                      'reference_scope':'Depth posture frame references provide context, not an exact verified RGB fall-onset annotation.'})
    manifest = {'dataset':'UR Fall Detection Dataset', 'source_page':PAGE,
                'license':'CC BY-NC-SA 4.0; non-commercial academic use',
                'citation':'Kwolek and Kepski, Human fall detection on embedded platform using depth maps and wireless accelerometer, Computer Methods and Programs in Biomedicine 117(3), 2014, 489–501.',
                'prepared_at_utc':datetime.now(timezone.utc).isoformat(), 'plan':list(PLAN),
                'selection':'First two camera-0 fall sequences and first two camera-0 ADL sequences, fixed before inference.',
                'downloaded_bytes':sum(r['bytes'] for r in receipts.values()),
                'file_sha256':{(DIRECTORY/name).relative_to(ROOT).as_posix():r['sha256'] for name,r in receipts.items()},
                'clips':clips,
                'limitations':['Staged indoor research sequences do not validate road/street generalization.',
                               'Checkpoint training overlap and subject independence are unknown.',
                               'Both sampling policies are development diagnostics; no accuracy target is claimed.']}
    write_json(MANIFEST, manifest)
    print(json.dumps({'downloaded_bytes':manifest['downloaded_bytes'],
                      'clips':[{k:c[k] for k in ('id','frame_count','size_hw','labels')} for c in clips]},indent=2),flush=True)
    return manifest


def prepare_previews(manifest):
    """Derived research viewing copies; inference reads lossless ZIP frames instead."""
    from edge.prepare_video_previews import probe
    binaries = list((ROOT/'tools/video-runtime/imageio_ffmpeg/binaries').glob('ffmpeg*.exe'))
    if len(binaries) != 1:
        raise ValueError('The existing verified video runtime is required for URFD previews.')
    ffmpeg = binaries[0]
    for clip in manifest['clips']:
        if clip.get('preview_path'):
            if sha256_file(ROOT/clip['preview_path']) != clip['preview_sha256']:
                raise ValueError('URFD review preview changed.')
            continue
        path = DIRECTORY/(clip['sequence']+'-review.mp4')
        building = path.with_suffix('.building.mp4')
        times = clip['source_times_seconds']
        fps = (len(times)-1)/(times[-1]-times[0])
        height,width = clip['size_hw']
        process = subprocess.Popen([str(ffmpeg),'-hide_banner','-loglevel','error','-y',
            '-f','rawvideo','-pixel_format','bgr24','-video_size',f'{width}x{height}',
            '-framerate',str(fps),'-i','pipe:0','-an','-c:v','libx264','-preset','fast',
            '-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(building)],
            stdin=subprocess.PIPE,stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess,'CREATE_NO_WINDOW') else 0)
        try:
            with zipfile.ZipFile(ROOT/clip['path']) as archive:
                for _,entry in image_entries(archive,clip['sequence']):
                    process.stdin.write(decode_image(archive,entry).tobytes())
            process.stdin.close()
            process.stdin = None
            _,error = process.communicate(timeout=30)
            if process.returncode:
                raise RuntimeError('URFD preview encoding failed: '+error.decode('utf-8',errors='replace'))
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
        metadata = probe(building,decode=True)
        if (metadata['frames'] != clip['frame_count'] or metadata['width'] != width or metadata['height'] != height
                or metadata['fourcc'].lower() not in ('avc1','h264')
                or sha256_file(ROOT/clip['path']) != clip['source_sha256']):
            raise ValueError('URFD preview geometry/codec/source check failed.')
        building.replace(path)
        relative = path.relative_to(ROOT).as_posix()
        clip.update(preview_path=relative,preview_sha256=sha256_file(path),
                    preview_mean_fps=fps,
                    preview_max_clock_difference_seconds=max(abs((t-times[0])-i/fps) for i,t in enumerate(times)))
        manifest['file_sha256'][relative] = clip['preview_sha256']
        print(clip['id']+': H.264 research preview verified',flush=True)
    manifest['preview_purpose'] = 'Derived offline research viewing copies. Inference uses original ZIP pixels and exact published timestamps; source pixels never enter evidence.'
    manifest['preview_ffmpeg_sha256'] = sha256_file(ffmpeg)
    write_json(MANIFEST,manifest)
    return manifest


if __name__ == '__main__':
    prepare_previews(prepare())
