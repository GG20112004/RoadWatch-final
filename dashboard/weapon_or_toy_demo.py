"""Demo mode entry 'Possible weapon or toy' (Claude, 28 Oct 2026).

Plays a family water-gun clip (Pexels 8747604) with the EXPERIMENTAL possible-weapon detector's ACTUAL recorded output:
the boxed copy and score chart from work/weapon/demo_traces/<sha256>.json, made by the unchanged work/weapon/demo_trace.py
(current weights, conf 0.30, existing two-in-a-row rule). Nothing is re-detected here and no box is drawn by hand.
Siren setting for this entry (Gowri, 28 Oct): NO siren and NO red chart marker. Each candidate of the existing rule only
shows the orange experimental banner (alarm entries carry siren=False, marker=False). The system cannot tell a weapon
from a toy; the wording never claims either.
"""
import json
from pathlib import Path

import streamlit as st

from shared.demo_catalog import ROOT
from shared.incidents import sha256_file
from dashboard.demo_player import demo_player_component, media_url

TOY_KEY = 'WEAPON_OR_TOY_REVIEW'
TITLE = 'Possible weapon or toy (experimental) · family walk outdoors, actual detector output'
MANIFEST = 'DEMO_VIDEOS/EXPERIMENTAL_weapon_or_toy/manifest.json'
CAPTION = 'Possible weapon or toy: cannot tell, human review needed'
BANNER_PREFIX = '⚠️ EXPERIMENTAL — '
BANNER_NOTE = ''  # 29 Oct 2026: no small line under the banner title (display tidy-up); the siren stays off
# Team-staged clips (29 Oct 2026): one Demo mode entry per record in this manifest; same checks, payload and no siren.
STAGED_MANIFEST = 'DEMO_VIDEOS/EXPERIMENTAL_weapon_or_toy/staged_manifest.json'
STAGED_KEY_PREFIX = 'WEAPON_OR_TOY_STAGED_'


def staged_entries(root=ROOT):
    """Manifest records of the team-staged clips, each with its Demo mode key and title; [] if there is no manifest."""
    path = Path(root) / STAGED_MANIFEST
    if not path.is_file():
        return []
    return [{**e, 'key': STAGED_KEY_PREFIX + e['id'],
             'title': f"Possible weapon or toy (experimental) · staged, fixed camera, own footage ({e['id']}), actual detector output"}
            for e in json.loads(path.read_text(encoding='utf-8'))['entries']]


def toy_record(root=ROOT, manifest=None):
    """(manifest, trace, source path, boxed preview path or None). Raises ValueError if the clip or trace changed.
    manifest=None is the original family-walk entry (manifest.json); a staged entry passes its own record."""
    root = Path(root)
    manifest = manifest or json.loads((root / MANIFEST).read_text(encoding='utf-8'))
    source = root / 'DEMO_VIDEOS' / manifest['file']
    trace_path = root / manifest['recorded']['trace']
    if not (source.is_file() and trace_path.is_file()):
        raise ValueError('The clip or its recorded detector trace is missing (DEMO_VIDEOS / work/weapon/demo_traces).')
    if sha256_file(source) != manifest['sha256']:
        raise ValueError('The demo clip differs from its recorded fingerprint. Playback is disabled.')
    trace = json.loads(trace_path.read_text(encoding='utf-8'))
    if trace['source_sha256'] != manifest['sha256'] or trace['model'] != manifest['recorded']['model'] \
            or abs(trace['threshold'] - manifest['recorded']['threshold']) > 1e-9:
        raise ValueError('The recorded trace does not match this clip, model or threshold.')
    preview = root / 'storage/dashboard_demo_previews' / f"{manifest['sha256']}-weapon-boxes.mp4"
    receipt = preview.with_suffix('.json')
    if not (preview.is_file() and receipt.is_file()):
        return manifest, trace, source, None
    data = json.loads(receipt.read_text(encoding='utf-8'))
    if data.get('trace_sha256') != sha256_file(trace_path) or data.get('preview_sha256') != sha256_file(preview):
        raise ValueError('The boxed preview differs from its receipt.')
    return manifest, trace, source, preview


def toy_payload(trace, url=''):
    samples = trace['samples']
    duration = trace['decoded_frames'] / trace['fps'] if trace.get('fps') else (samples[-1]['seconds'] if samples else 0.)
    # Banner only: no siren, no latch, no red marker. One entry per candidate of the existing rule.
    alarms = [{'id': f"weapon-or-toy:{c['clock']:.3f}", 't': c['clock'], 'label': CAPTION, 'type': CAPTION,
               'siren': False, 'marker': False} for c in trace['candidates']]
    return {'url': url, 'duration': duration, 'alarms': alarms, 'flags': [], 'coverage': '',
            'bannerPrefix': BANNER_PREFIX, 'bannerNote': BANNER_NOTE,
            'series': [{'key': 'possible_weapon', 'label': 'Possible weapon score (experimental; 0 = no box at conf 0.30)',
                        'color': '#868e96', 'threshold': trace['threshold'], 'thresholdLabel': '0.30',
                        'points': [[s['seconds'], s['score']] for s in samples]}]}


def observed(trace):
    """Plain description of what the detector actually produced (computed from the trace)."""
    boxed = [s for s in trace['samples'] if s['boxes']]
    if not boxed:
        return 'The detector missed it: no boxes were drawn on this clip at conf 0.30.'
    peak = max(s['score'] for s in boxed)
    return (f"Observed: boxes in {len(boxed)} of {len(trace['samples'])} samples (first at {boxed[0]['seconds']:.2f} s, "
            f"peak score {peak:.2f}); the two-in-a-row rule produced {len(trace['candidates'])} candidate(s).")


def observed_detail(trace):
    """Extra line for the staged entries: last box and the range of box confidences (computed from the trace)."""
    boxed = [s for s in trace['samples'] if s['boxes']]
    if not boxed:
        return ''
    scores = [b['score'] for s in boxed for b in s['boxes']]
    return (f"{len(scores)} box(es) in total; last at {boxed[-1]['seconds']:.2f} s; confidence {min(scores):.2f}–{max(scores):.2f}; "
            f"{sum(s['confirmed'] for s in trace['samples'])} sample(s) confirmed by the two-in-a-row rule.")


def render_toy_demo(manifest=None):
    try:
        manifest, trace, source, preview = toy_record(manifest=manifest)
    except (OSError, ValueError, KeyError) as error:
        st.error(f'This demo is unavailable (not quiet): {error}')
        return
    player, notes = st.columns([1.65, 1], gap='large')
    with notes:
        st.warning('EXPERIMENTAL — boxes and banner only, no siren. This is the detector\'s actual output, not a verified '
                   'detection. The system does not understand context and cannot tell a weapon from a toy.')
        st.markdown(f'**{CAPTION}**')
        st.write(observed(trace))
        if 'id' in manifest:  # staged entry
            st.write(observed_detail(trace))
        if manifest.get('visual_review'):
            st.caption(manifest['visual_review'])
        if 'uploader' in manifest['source']:
            source_text = f"Pexels {manifest['source']['uploader']} ({manifest['source']['license']}); shown as benign family play."
        else:
            source_text = f"{manifest['source']['description']} Licence: {manifest['source']['license']}."
        st.caption(f"Model {trace['model'][:40]}… · confidence {trace['threshold']:.2f} · "
                   f"{trace['sample_rate_per_second']:g} samples/s · source: {source_text}")
    with player:
        if preview is None:
            st.info('The boxed viewing copy is not on this computer yet. It is drawn from the recorded trace only '
                    '(no detector runs).')
            if st.button('Prepare boxed playback', key='prepare_toy_preview' + ('_' + manifest['id'] if 'id' in manifest else '')):
                from work.weapon.demo_trace import draw  # draws the recorded boxes; never re-detects
                with st.spinner('Drawing the recorded boxes into a local viewing copy…'):
                    draw(source, trace, ROOT / manifest['recorded']['trace'])
                st.rerun()
            return
        url = media_url(preview)
        if url:
            demo_player_component(payload=toy_payload(trace, url), key='demo_player', default=None)
        else:
            st.video(str(preview))
        st.caption(CAPTION + '. Thin yellow box = unconfirmed, thick red = confirmed by the two-in-a-row rule. '
                   'No siren and no alarm marker on this clip.')
