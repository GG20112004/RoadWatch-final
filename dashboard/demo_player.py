"""Demo mode player synced to a saved-score chart, with a beep and red banner at the expected alarm time (Claude, 22 Oct 2026).
Plays saved verification results only: no detector runs and nothing is scored here."""
import json
from pathlib import Path
import subprocess
import streamlit as st
import streamlit.components.v1 as components
from shared.demo_catalog import ROOT, playback_seconds
from shared.incidents import sha256_file
from dashboard.anomaly_banner import anomaly_type

demo_player_component = components.declare_component('roadwatch_demo_player', path=Path(__file__).parent/'demo_player_component')

# Unchanged alarm settings, shown as dashed lines. Rule indices are drawn divided by 100 so a rule fires at 1.0.
SERIES = [('accident', 'Accident score', '#d9480f', .60, 1., '0.60 twice in a row'),
          ('fight', 'Fight score', '#7048e8', .80, 1., 'above 0.80'),
          ('possible_weapon', 'Possible weapon (experimental, never alarms)', '#868e96', .30, 1., '0.30, flag only'),
          ('wrong_way', 'Wrong-way index ÷ 100', '#1971c2', 1., .01, '100'),
          ('stalled', 'Stationary timer ÷ 100', '#2b8a3e', 1., .01, '100'),
          ('crowd', 'Crowd index ÷ 100', '#0c8599', 1., .01, '100')]
RULES = {'wrong_way', 'stalled', 'crowd'}


def demo_payload(clip, rows, url=''):
    """Everything the browser player needs, on the video player's clock (not the camera clock)."""
    times = [round(playback_seconds(clip, r['video_seconds']), 3) for r in rows]
    series = []
    for key, label, color, threshold, scale, threshold_label in SERIES:
        values = [r.get(key) for r in rows]
        present = [v for v in values if v is not None]
        if not present or (key in RULES and not any(v > 0 for v in present)):
            continue
        series.append({'key': key, 'label': label, 'color': color, 'threshold': threshold, 'thresholdLabel': threshold_label,
                       'points': [[t, None if v is None else round(v * scale, 4)] for t, v in zip(times, values)]})
    alarms = [{'t': round(playback_seconds(clip, a['seconds']), 3), 'label': a['category'], 'type': anomaly_type(a['category'])}
              for a in clip.get('alarms', [])]
    coverage = ''
    if times and times[-1] < clip['duration_seconds'] - 1:
        coverage = (f'The saved trace covers the first {times[-1]:.0f} s of this {clip["duration_seconds"]:.0f} s clip; '
                    'the full clip was checked separately (verification.json).')
    return {'url': url, 'duration': clip['duration_seconds'], 'alarms': alarms, 'series': series, 'coverage': coverage,
            'flags': list(clip.get('possible_weapon_candidates_seconds') or []) if clip['role'] == 'experimental' else []}


RULE_TYPES = {'fight': 'Fight (own trained model)', 'restricted_zone': 'Restricted zone', 'fall': 'Fall',
              'crowd_risk': 'Crowd surge'}
RULE_COLORS = {'fight': '#7048e8', 'restricted_zone': '#e8590c', 'fall': '#c2255c', 'crowd_risk': '#0c8599'}


def rule_payload(result, alerts, duration, url=''):
    """Codex's recorded demo trace (edge.rules_runner.run_case) on the player clock. The fight model's score and a
    rule's 0–100 index are labelled separately; None gaps are kept. Alarms are the recorded alarm rows (stable IDs from
    playback_alerts), never 'index reached 100'."""
    rows = result['samples']; kind = rows[0]['kind'] if rows else result.get('kind', 'fight')
    if kind == 'fight':
        label, key, scale, threshold, threshold_label = 'Own fight model score (0–1)', 'score', 1., .50, '0.50 twice in a row'
    else:
        name = {'restricted_zone': 'Virtual zone', 'fall': 'Fall', 'crowd_risk': 'Possible crowd surge'}.get(kind, kind)
        label, key, scale, threshold, threshold_label = f'{name} rule index ÷ 100', 'index', .01, 1., '100 (rule condition)'
    points = [[r['seconds'], None if r.get(key) is None else round(r[key] * scale, 4)] for r in rows]
    series = [{'key': kind, 'label': label, 'color': RULE_COLORS.get(kind, '#1971c2'), 'threshold': threshold,
               'thresholdLabel': threshold_label, 'points': points}] if any(v is not None for _, v in points) else []
    alarms = [{'id': a['id'], 't': a['seconds'], 'label': a['label'][:1].upper() + a['label'][1:],
               'type': RULE_TYPES.get(a['kind'], a['kind'])} for a in alerts]
    coverage = ''
    if rows and rows[-1]['seconds'] < duration - 1:
        coverage = f'The recorded trace covers the first {rows[-1]["seconds"]:.0f} s of this {duration:.0f} s clip.'
    return {'url': url, 'duration': duration, 'alarms': alarms, 'series': series, 'coverage': coverage, 'flags': []}


def media_url(path):
    """Serve the verified file through Streamlit's media manager, as st.video does. Empty outside a running server."""
    from streamlit import runtime
    if not runtime.exists():
        return ''
    return runtime.get_instance().media_file_mgr.add(str(path), 'video/mp4', 'roadwatch_demo_player')


def browser_codec(path):
    import cv2
    capture = cv2.VideoCapture(str(path)); code = int(capture.get(cv2.CAP_PROP_FOURCC)); capture.release()
    return ''.join(chr(code >> 8 * i & 255) for i in range(4)).lower()


def browser_copy(clip, preview, root=ROOT):
    """Browsers only play H.264 MP4. The wrong-way original is MPEG-4 Part 2, so it gets an H.264 viewing copy beside
    the AVI previews (same folder and receipt format). Frame times are kept; the original is never changed."""
    if browser_codec(preview) in ('h264', 'avc1'):
        return preview
    directory = Path(root) / 'storage/dashboard_demo_previews'
    target, receipt = directory / (clip['sha256'] + '.mp4'), directory / (clip['sha256'] + '.json')
    if target.is_file() and receipt.is_file():
        data = json.loads(receipt.read_text(encoding='utf-8'))
        if data.get('source_sha256') == clip['sha256'] and data.get('preview_sha256') == sha256_file(target):
            return target
        raise ValueError('Derived browser preview differs from its receipt.')
    binaries = list((Path(root) / 'tools/video-runtime/imageio_ffmpeg/binaries').glob('ffmpeg*.exe'))
    if len(binaries) != 1:
        raise ValueError('Bundled FFmpeg is unavailable; this clip cannot play in the browser.')
    directory.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix('.building.mp4')
    subprocess.run([str(binaries[0]), '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(preview),
                    '-map', '0:v:0', '-an', '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p',
                    '-movflags', '+faststart', str(temporary)], check=True, timeout=60)
    if sha256_file(preview) != clip['sha256']:
        raise ValueError('Demo source changed while preparing its browser preview.')
    temporary.replace(target)
    receipt.write_text(json.dumps({'source_sha256': clip['sha256'], 'preview_sha256': sha256_file(target),
        'purpose': 'Browser playback only; not an inference or evaluation input', 'codec': 'H264/yuv420p'}, indent=2))
    return target


def weapon_trace(clip, root=ROOT):
    """Recorded EXPERIMENTAL possible-weapon output for a demo clip (work/weapon/demo_trace.py), found by the clip's
    SHA-256 — no filenames or times are hard-coded. Returns (trace, boxed preview) or None; refuses changed files."""
    digest = clip['sha256']
    trace_path = Path(root) / 'work/weapon/demo_traces' / f'{digest}.json'
    preview = Path(root) / 'storage/dashboard_demo_previews' / f'{digest}-weapon-boxes.mp4'
    receipt_path = preview.with_suffix('.json')
    if not (trace_path.is_file() and preview.is_file() and receipt_path.is_file()):
        return None
    trace, receipt = (json.loads(p.read_text(encoding='utf-8')) for p in (trace_path, receipt_path))
    if (trace['source_sha256'] != digest or receipt.get('trace_sha256') != sha256_file(trace_path)
            or receipt.get('preview_sha256') != sha256_file(preview)):
        raise ValueError('Recorded weapon trace or its boxed preview differs from its receipt.')
    return trace, preview


def weapon_trace_payload(clip, trace, url=''):
    """Demo-mode only (approved 23 Oct): alarm, banner and chart marker at each candidate of the EXISTING rule in the
    recorded trace — i.e. exactly when the first confirmed box of an episode is on screen in the boxed copy. Replaces the
    saved flag times from verification.json, which came from a differently sampled replay. Live paths are unchanged."""
    payload = demo_payload(clip, [], url)
    alarms = [{'id': f"weapon-trace:{c['clock']:.3f}", 't': c['clock'], 'label': 'possible weapon, experimental',
               'type': 'EXPERIMENTAL, unverified'} for c in trace['candidates']]
    series = [{'key': 'possible_weapon', 'label': 'Possible weapon score (experimental; 0 = no box at conf 0.30)',
               'color': '#868e96', 'threshold': trace['threshold'], 'thresholdLabel': '0.30',
               'points': [[s['seconds'], s['score']] for s in trace['samples']]}]
    return {**payload, 'alarms': alarms, 'flags': [], 'series': series, 'coverage': '',
            'bannerPrefix': '⚠️ POSSIBLE WEAPON — ',
            'bannerNote': 'Demo-only experimental siren · recorded detector box, not a verified detection · false boxes occur'}


def render_demo_player(clip, rows, preview):
    found = weapon_trace(clip) if clip['role'] == 'experimental' else None
    if found:
        trace, boxed = found
        url = media_url(boxed)
        if not url:
            st.video(str(boxed), autoplay=False)
            return
        demo_player_component(payload=weapon_trace_payload(clip, trace, url), key='demo_player', default=None)
        return
    with st.spinner('Preparing browser playback…'):
        preview = browser_copy(clip, preview)
    url = media_url(preview)
    if not url:  # e.g. script tests without a server: plain player
        st.video(str(preview), autoplay=False)
        return
    demo_player_component(payload=demo_payload(clip, rows, url), key='demo_player', default=None)


def render_rule_player(result, alerts, duration, case):
    """Same siren, banner and chart as the other demo clips. Non-H.264 files (Codex's refreshed crowd pair is
    MPEG-4 Part 2) get the same frame-preserving H.264 viewing copy as the wrong-way clip."""
    with st.spinner('Preparing browser playback…'):
        playable = browser_copy(case, Path(result['playback_file']))
    url = media_url(playable)
    if not url:
        st.video(result['playback_file'], autoplay=False)
        return
    demo_player_component(payload=rule_payload(result, alerts, duration, url), key='demo_player', default=None)
