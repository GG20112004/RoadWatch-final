"""Verified demo metadata and browser-only previews. No detector imports."""
import json
from pathlib import Path
import subprocess
from functools import lru_cache
from shared.incidents import sha256_file
from shared.dashboard_evidence import safe_local_file

ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=32)
def _hash(path, size, mtime):
    return sha256_file(path)


def demo_catalog(root=ROOT):
    root = Path(root).resolve()
    data = json.loads((root / 'DEMO_VIDEOS/verification.json').read_text(encoding='utf-8'))
    result = []
    for row in data['results']:
        path = safe_local_file(row['file'], root / 'DEMO_VIDEOS')
        if not path or path.suffix.lower() not in ('.mp4', '.avi'):
            raise ValueError('A demo clip is missing or outside DEMO_VIDEOS.')
        stat = path.stat()
        if _hash(str(path), stat.st_size, stat.st_mtime_ns) != row['sha256']:
            raise ValueError('A demo clip differs from its verified fingerprint. Playback is disabled.')
        result.append({**row, 'absolute_path': path, 'verified_at': data['checked_at_utc'],
                       'model_versions': data['model_versions'], 'capture_clock': capture_clock(path)})
    return result


def capture_clock(path):
    """Original camera clock for a video whose detection uses capture timestamps (OTA wrong-way clip).
    Returns per-frame seconds from a '*-timestamps.json' sidecar in the same folder whose length equals the
    video's frame count, else None (then detection time and playback time are the same)."""
    import cv2
    cap = cv2.VideoCapture(str(path)); frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); cap.release()
    for sidecar in sorted(Path(path).parent.glob('*-timestamps.json')):
        stamps = json.loads(sidecar.read_text(encoding='utf-8')).get('source_timestamps_ms') or []
        if len(stamps) == frames:
            return [(t - stamps[0]) / 1000 for t in stamps]
    return None


def playback_seconds(clip, detection_seconds):
    """Where the player will be when an alarm fires. Replay reports alarms on the detection clock; for a clip with a
    capture-clock sidecar that differs from playback time, map back to frame index / fps."""
    clock = clip.get('capture_clock')
    if not clock:
        return detection_seconds
    # nearest frame: stored alarm times are rounded to 0.01 s
    index = min(range(len(clock)), key=lambda i: abs(clock[i] - detection_seconds))
    return index * clip['duration_seconds'] / len(clock)


def expected_alarm_label(clip):
    alarms = clip.get('alarms', [])
    if not alarms:
        return 'No alarm — experimental flag only' if clip['role'] == 'experimental' else 'No alarm expected'
    parts = []
    for a in alarms:
        shown = playback_seconds(clip, a['seconds'])
        note = f" (camera clock {a['seconds']:.2f} s)" if abs(shown - a['seconds']) > .05 else ''
        parts.append(f"{shown:.1f} s on the video · {a['category']}{note}")
    return '; '.join(parts)


def demo_preview(clip, root=ROOT, prepare=False):
    """AVI gets a separate H.264 viewing copy; originals and detection inputs stay intact."""
    root = Path(root).resolve()
    source = safe_local_file(clip['absolute_path'], root, 'DEMO_VIDEOS')
    if not source or sha256_file(source) != clip['sha256']:
        raise ValueError('Demo source is missing or changed.')
    if source.suffix.lower() == '.mp4':
        return source
    directory = root / 'storage/dashboard_demo_previews'
    target = directory / (clip['sha256'] + '.mp4')
    receipt = directory / (clip['sha256'] + '.json')
    if target.is_file() and receipt.is_file():
        data = json.loads(receipt.read_text(encoding='utf-8'))
        if data.get('source_sha256') == clip['sha256'] and data.get('preview_sha256') == sha256_file(target):
            return target
        raise ValueError('Derived browser preview differs from its receipt.')
    if not prepare:
        return None
    binaries = list((root / 'tools/video-runtime/imageio_ffmpeg/binaries').glob('ffmpeg*.exe'))
    if len(binaries) != 1:
        raise ValueError('Bundled FFmpeg is unavailable; download the original for local playback.')
    directory.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix('.building.mp4')
    subprocess.run([str(binaries[0]), '-nostdin', '-hide_banner', '-loglevel', 'error', '-y',
                    '-i', str(source), '-map', '0:v:0', '-an', '-c:v', 'libx264', '-preset', 'fast',
                    '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(temporary)],
                   check=True, timeout=60)
    if sha256_file(source) != clip['sha256']:
        raise ValueError('Demo source changed while preparing its browser preview.')
    temporary.replace(target)
    receipt.write_text(json.dumps({'source_sha256': clip['sha256'], 'preview_sha256': sha256_file(target),
        'purpose': 'Browser playback only; not an inference or evaluation input', 'codec': 'H264/yuv420p'}, indent=2))
    return target
