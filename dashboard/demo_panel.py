"""Play the verified demonstration pack without starting any detector."""
import json
from pathlib import Path
import subprocess
import streamlit as st
from shared.demo_catalog import ROOT, demo_catalog, demo_preview
from shared.dashboard_evidence import saved_demo_trace
from dashboard.demo_player import render_demo_player, render_rule_player
from dashboard.weapon_demo import SIMULATED_KEY, TITLES, WEAPON_KEY, render_simulated_test, render_weapon_demo
from dashboard.weapon_or_toy_demo import TITLE as TOY_TITLE, TOY_KEY, render_toy_demo  # 28 Oct 2026: banner only, no siren
from dashboard.weapon_or_toy_demo import staged_entries  # 29 Oct 2026: team-staged clips A/B/C, same no-siren entry
# Codex's recorded-demo replay (22 Oct 2026): reads hash-verified saved traces only; no inference unless recompute=True.
from edge.rules_runner import playback_alerts, run_case
from edge.rules_status import demo_rule_status

KIND_TITLES = {'accident': 'Accident', 'wrong_way': 'Wrong-way', 'EXPERIMENTAL_possible_weapon': 'Possible weapon (experimental)',
               'fight': 'Fight (own trained model)', 'restricted_zone': 'Restricted zone (rule)', 'fall': 'Fall (rule)',
               'crowd_risk': 'Crowd surge (rule)'}


def rule_cases(root=ROOT):
    """Codex's qualifying pairs from DEMO_VIDEOS/RULES_DEMOS.json, keyed by file. Kept apart from verification.json."""
    path = Path(root) / 'DEMO_VIDEOS/RULES_DEMOS.json'
    if not path.is_file():
        return {}
    return {c['file']: c for c in json.loads(path.read_text(encoding='utf-8'))['clips']}


def clip_title(file, role):
    return f"{KIND_TITLES.get(file.split('/')[0].replace('OWN_MODEL_', '').replace('RULES_', ''), file)} · {role}"


def render_demo_mode():
    st.subheader('Demo mode')
    st.caption('Play a prepared example. Alarms, banner and chart replay saved, hash-verified detections as the video plays; no detector or camera starts here.')
    try:
        clips = demo_catalog()
    except (OSError, ValueError, KeyError) as error:
        st.error(f'Demo pack unavailable: {error}')
        return
    cases = rule_cases()
    verified = {c['file']: c for c in clips}
    try:
        staged = {e['key']: e for e in staged_entries()}
    except (OSError, ValueError, KeyError) as error:
        staged = {}
        st.warning(f'Staged weapon-or-toy clips unavailable: {error}')
    # Accident and wrong-way first, then the new pairs, the experimental weapon clip last.
    # Street CCTV weapon output and the clearly labelled simulated alarm test come last (23 Oct 2026).
    order = [f for f, c in verified.items() if c['role'] != 'experimental'] + list(cases) + \
            [f for f, c in verified.items() if c['role'] == 'experimental'] + [WEAPON_KEY, TOY_KEY, *staged, SIMULATED_KEY]
    roles = {**{f: c['role'] for f, c in verified.items()}, **{f: c['role'] for f, c in cases.items()}}
    chosen = st.selectbox('Choose a demo clip', order, key='demo_pack_clip',
                          format_func=lambda f: TOY_TITLE if f == TOY_KEY else staged[f]['title'] if f in staged else
                          TITLES[f] if f in TITLES else clip_title(f, roles[f]))
    if chosen == WEAPON_KEY:
        render_weapon_demo()
    elif chosen == TOY_KEY:
        render_toy_demo()
    elif chosen in staged:
        render_toy_demo(staged[chosen])
    elif chosen == SIMULATED_KEY:
        render_simulated_test()
    elif chosen in cases:
        render_rule_case(cases[chosen])
    else:
        render_verified_clip(verified[chosen], clips)


def render_rule_case(case):
    try:
        result = run_case(case['id'])
        import cv2
        capture = cv2.VideoCapture(result['playback_file'])
        duration = capture.get(cv2.CAP_PROP_FRAME_COUNT) / capture.get(cv2.CAP_PROP_FPS)
        capture.release()
        alerts = playback_alerts(case['id'], duration + 1)  # every recorded alarm; the player fires each at its time
    except (OSError, ValueError, KeyError, ZeroDivisionError) as error:
        st.error(f'This demo is unavailable (not quiet): {error}')
        return
    player, notes = st.columns([1.65, 1], gap='large')
    with notes:
        st.caption(f'Video duration: {duration:.1f} s · **recorded demo**, not live inference.')
        st.caption('Status: ' + case['status'])
        limits = {r['Check'].lower().replace(' ', '_'): r['Limits'] for r in demo_rule_status()}
        st.caption(limits.get(case['kind'], ''))
    with player:
        try:
            render_rule_player(result, alerts, duration, case)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            st.warning(str(error))
        st.caption('Click Sound on, then press play. When an alarm is detected on playback, ANOMALY DETECTED shows beside the video '
                   'and the siren latches until Silence alarm. Recorded demo trace: no detector runs and no alert record is created.')


def render_verified_clip(clip, clips):
    rows, _ = saved_demo_trace(clip['sha256'], clip['model_versions'])
    player, notes = st.columns([1.65, 1], gap='large')
    with notes:
        st.caption(f"Video duration: {clip['duration_seconds']:.1f} s · saved replay, not a timing guarantee for live cameras.")
        if clip['role'] == 'experimental':
            st.warning('Experimental possible weapon — the live camera has an optional combined weapon-and-crowd review alarm. In Demo mode only, the recorded '
                       'confirmed boxes (2 in a row, conf 0.30) sound an experimental siren. Rifles are out of scope; false boxes occur.')
            st.caption('The video shows the detector\'s actual boxes: thin yellow = unconfirmed, thick red = confirmed. The alarm and '
                       'chart marker fire when the first confirmed box of an episode appears; some are false boxes on counter items.')
    with player:
        try:
            preview = demo_preview(clip)
            if preview is None:
                st.info('This original is AVI. Prepare a browser viewing copy to play it here; the source stays unchanged.')
                if st.button('Prepare browser playback', key='prepare_demo_preview'):
                    with st.spinner('Preparing a local viewing copy…'):
                        preview = demo_preview(clip, prepare=True)
            if preview:
                render_demo_player(clip, rows, preview)
                st.caption('Click Sound on, then press play. When an alarm is detected on playback, ANOMALY DETECTED shows beside the video '
                           'and the siren latches until Silence alarm. This replays the saved verification result: no detector runs and no alert record is created.')
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            st.warning(str(error))
    with st.expander('Verification details'):
        st.dataframe([{'Clip': Path(c['file']).name, 'Role': c['role'], 'Duration (s)': round(c['duration_seconds'], 2)}
                      for c in clips], hide_index=True, width='stretch')
        st.code(clip['sha256'])
        st.caption('Original file SHA-256 verified before playback. Saved verification: ' + clip['verified_at'])
        st.write('For the existing inference workflow or OBS instructions, open Details → Guided live check or DEMO_VIDEOS/README.md. Starting that separate workflow is an explicit action.')
