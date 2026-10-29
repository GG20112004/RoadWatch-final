"""Demo mode entries for 24 Oct (Claude, 23 Oct 2026).

1. Street CCTV robbery (Karachi, Wikimedia Commons): plays the video with the EXPERIMENTAL possible-weapon detector's
   ACTUAL recorded boxes, its score chart, and grey flags where the unchanged confirmation rule (2 consecutive samples
   with a box, conf 0.30) produced a candidate. DEMO-ONLY change approved by Gowri on 23 Oct: each recorded flag also
   triggers the latched siren and an orange "POSSIBLE WEAPON — EXPERIMENTAL, unverified" banner. This applies to this
   Demo mode entry only; the live-camera, road-video and uploaded-video paths still never alarm on weapon boxes.
2. SIMULATED ALARM TEST: a manual button that exercises the banner / siren / Silence workflow. Clearly labelled; no
   detector runs and it is never a weapon detection.
"""
import json
from pathlib import Path

import streamlit as st

from shared.demo_catalog import ROOT
from shared.incidents import sha256_file
from dashboard.demo_player import demo_player_component, media_url

WEAPON_KEY, SIMULATED_KEY = 'WEAPON_STREET_CCTV', 'SIMULATED_ALARM_TEST'
TITLES = {WEAPON_KEY: 'Possible weapon (experimental) · street CCTV robbery, actual detector output',
          SIMULATED_KEY: 'SIMULATED ALARM TEST · not a detection'}
INFERENCE = 'work/weapon/karachi/inference.json'
PREVIEW = 'storage/dashboard_demo_previews/karachi-weapon-boxes.mp4'
FLAG_LABEL = 'possible weapon, experimental'
BANNER_PREFIX = '⚠️ POSSIBLE WEAPON — '
BANNER_TYPE = 'EXPERIMENTAL, unverified'
BANNER_NOTE = 'Demo-only experimental siren · recorded detector flag, not a verified detection · most flags on this clip are false'


def weapon_record(root=ROOT):
    """(inference, preview path) after checking the preview's receipt; raises ValueError if anything is missing/changed."""
    root = Path(root)
    inference_path, preview = root / INFERENCE, root / PREVIEW
    receipt_path = preview.with_suffix('.json')
    if not (inference_path.is_file() and preview.is_file() and receipt_path.is_file()):
        raise ValueError('Street CCTV weapon demo files are missing (inference.json or the boxed preview).')
    receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
    if receipt.get('inference_sha256') != sha256_file(inference_path) or receipt.get('preview_sha256') != sha256_file(preview):
        raise ValueError('Street CCTV weapon demo files differ from their receipt.')
    return json.loads(inference_path.read_text(encoding='utf-8')), preview


def weapon_payload(inference, url=''):
    samples = inference['samples']
    duration = samples[-1]['seconds'] + 0.1 if samples else 0.
    flags = [c['clock'] for c in inference['candidates']]
    # Demo-only siren: one alarm per recorded flag (stable ids, no extra chart marker — the grey flag is the marker).
    alarms = [{'id': f'weapon-demo:{t:.3f}', 't': t, 'label': FLAG_LABEL, 'type': BANNER_TYPE, 'marker': False} for t in flags]
    return {'url': url, 'duration': duration, 'alarms': alarms, 'coverage': '', 'flagLabel': FLAG_LABEL, 'flags': flags,
            'bannerPrefix': BANNER_PREFIX, 'bannerNote': BANNER_NOTE,
            'series': [{'key': 'possible_weapon', 'label': 'Possible weapon score (experimental; 0 = no box at conf 0.30)',
                        'color': '#868e96', 'threshold': inference['threshold'], 'thresholdLabel': '0.30',
                        'points': [[s['seconds'], s['score']] for s in samples]}]}


def simulated_payload(url, duration):
    return {'url': url, 'duration': duration, 'alarms': [], 'flags': [], 'series': [], 'coverage': '', 'simulated': True}


def render_weapon_demo():
    try:
        inference, preview = weapon_record()
    except (OSError, ValueError, KeyError) as error:
        st.error(f'This demo is unavailable (not quiet): {error}')
        return
    candidates = inference['candidates']
    player, notes = st.columns([1.65, 1], gap='large')
    with notes:
        st.warning('EXPERIMENTAL — demo-only siren on each recorded flag. This is the detector\'s actual output, not a verified '
                   'detection; most flags on this clip are false. Live cameras never alarm on weapon boxes.')
        st.write(f"**Observed:** boxes in {inference['samples_with_box']} of {len(inference['samples'])} samples; "
                 f"the confirmation rule produced {len(candidates)} \"possible weapon\" flags (peak score {inference['peak_score']:.2f}).")
        st.caption('Visual review: the weapon in this clip is a long gun carried by a second man at about 32.5–33.5 s (the detector '
                   'was trained on handguns and knives only). One flag (32.1 s) sits on that man\'s hands; the flags checked '
                   'elsewhere are false boxes on phones, hands, bags and a jug, including 10 flags before any weapon appears.')
        st.caption(f"Model {inference['model'][:40]}… · confidence {inference['threshold']:.2f} · "
                   f"{inference['sample_rate_per_second']:.0f} samples/s · source: Wikimedia Commons (public-domain claim, provenance not certified).")
    with player:
        url = media_url(preview)
        if url:
            demo_player_component(payload=weapon_payload(inference, url), key='demo_player', default=None)
        else:
            st.video(str(preview))
        st.caption('Grey diamonds mark each flag as playback reaches it. With Sound on, each flag sounds the experimental siren '
                   'until Silence alarm (Demo mode only).')


def render_simulated_test():
    st.error('SIMULATED ALARM TEST — this is NOT a detection. No detector runs. It only shows the alarm workflow: '
             'banner, siren and Silence alarm.')
    clip = ROOT / 'DEMO_VIDEOS/accident/accident_NORMAL_traffic.mp4'  # neutral, normal footage as a backdrop only
    if not clip.is_file():
        st.warning('Backdrop clip missing (DEMO_VIDEOS). Unzip RoadWatch_DEMO_VIDEOS.zip.')
        return
    url = media_url(clip)
    if not url:
        st.caption('Player needs the running dashboard.')
        return
    demo_player_component(payload=simulated_payload(url, 21.5), key='demo_player', default=None)
    st.caption('Click Sound on, then "Trigger simulated alarm". Click Silence alarm to stop. '
               'Never present this as a weapon or anomaly detection.')
