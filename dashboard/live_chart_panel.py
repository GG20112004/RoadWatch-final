"""Front-screen real-time chart: each live model's score over the last 30 s (Claude, 22 Oct 2026).
Shows only the scores and a red marker where an alarm was actually detected. Reads the running workers' existing
history; it never runs or changes a model."""
import time
import altair as alt
import pandas as pd
import streamlit as st

WINDOW = 30
# Rule indices (0–100) are drawn divided by 100 so every line shares the 0–1 axis.
SERIES = [('accident_score', 'Accident score', '#d9480f', 1.),
          ('fight_score', 'Fight score', '#7048e8', 1.),
          ('possible_weapon_score', 'Possible weapon score (experimental)', '#862e9c', 1.),
          ('wrong_way_index', 'Wrong-way index ÷ 100', '#1971c2', .01),
          ('stalled_index', 'Stationary timer ÷ 100', '#2b8a3e', .01),
          ('crowd_index', 'Crowd index ÷ 100', '#0c8599', .01),
          # Uploaded-video extras (demo detectors from Codex's handover).
          ('own_fight_score', 'Own fight model score', '#9c36b5', 1.),
          ('restricted_zone_rule_index', 'Zone rule index ÷ 100', '#e8590c', .01),
          ('fall_rule_index', 'Fall rule index ÷ 100', '#c2255c', .01),
          ('crowd_risk_rule_index', 'Crowd-surge rule index ÷ 100', '#1098ad', .01)]
RULES = {key for key, _, _, scale in SERIES if scale != 1.}


def live_chart_data(snapshot, now=None, window=WINDOW):
    """(scores, alarms) for the last `window` seconds; x is seconds before now (≤ 0)."""
    now = time.monotonic() if now is None else now
    recent = [h for h in snapshot.get('history') or [] if 0 <= now - h['clock'] <= window]
    scores = []
    for key, label, color, scale in SERIES:
        values = [(h['clock'] - now, h.get(key)) for h in recent if h.get(key) is not None]
        if not values or (key in RULES and not any(v > 0 for _, v in values)):
            continue
        scores += [{'Seconds': round(t, 2), 'Model': label, 'Score': round(v * scale, 4)} for t, v in values]
    alarms = [{'Seconds': round(a['clock'] - now, 2), 'Alarm': a.get('category', 'Candidate')}
              for a in snapshot.get('alerts') or [] if 0 <= now - a['clock'] <= window]
    return pd.DataFrame(scores, columns=['Seconds', 'Model', 'Score']), pd.DataFrame(alarms, columns=['Seconds', 'Alarm'])


def live_chart(scores, alarms, window=WINDOW):
    color = alt.Color('Model:N', scale=alt.Scale(domain=[s[1] for s in SERIES], range=[s[2] for s in SERIES]),
                      legend=alt.Legend(orient='bottom', title=None))
    x = alt.X('Seconds:Q', scale=alt.Scale(domain=[-window, 0]), title='Seconds before now')
    y = alt.Y('Score:Q', scale=alt.Scale(domain=[0, 1.05]), title='Score (0–1)')
    layers = [alt.Chart(scores).mark_line(strokeWidth=2).encode(x=x, y=y, color=color)]
    if not alarms.empty:
        marks = alt.Chart(alarms).encode(x=alt.X('Seconds:Q', scale=alt.Scale(domain=[-window, 0])))
        layers += [marks.mark_rule(color='#c92a2a', strokeWidth=2.5),
                   marks.mark_point(shape='triangle-down', size=120, filled=True, color='#c92a2a').encode(y=alt.value(6)),
                   marks.mark_text(align='left', dx=6, dy=4, color='#c92a2a', fontWeight='bold').encode(y=alt.value(16), text='Alarm:N')]
    return alt.layer(*layers).properties(height=230)


def render_worker_chart(snapshot, now=None):
    scores, alarms = live_chart_data(snapshot, now)
    if scores.empty:
        st.caption('Waiting for the first scores…')
        return
    st.altair_chart(live_chart(scores, alarms), width='stretch')
    st.caption('Last 30 s. Red markers: alarms actually detected. Scores and indices are model output, not accuracy.')


def render_live_chart(hub):
    show = st.toggle('Show chart', value=True, key='front_show_chart',
                     help='Live model scores over the last 30 s, with a red marker where an alarm was detected.')
    if show:
        live_chart_fragment(hub)


@st.fragment(run_every=1)
def live_chart_fragment(hub):
    workers = [(name, w) for name, w in (getattr(hub, 'workers', None) or {}).items()
               if getattr(getattr(w, 'thread', None), 'is_alive', lambda: False)()]
    if not workers:
        st.caption('Live score chart: no camera is running. Start a camera or an uploaded video under Live monitor, or use Demo mode.')
        return
    now = time.monotonic()
    for name, worker in workers:
        st.write(f'**{name}: live scores, last {WINDOW} s**')
        render_worker_chart(worker.snapshot(), now)
