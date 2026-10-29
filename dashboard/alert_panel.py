"""Present available evidence without inventing a model trace."""
import pandas as pd
import streamlit as st
from shared.dashboard_evidence import alert_series


def render_alert_trace(event, root, hub=None):
    st.write('**Score over time**')
    rows, meaning = alert_series(event, root, getattr(hub, 'workers', {}).values())
    if not rows:
        st.info(meaning)
        st.caption('Peak model score: ' + str(event.get('maximum_model_score', 'not retained')))
        return
    table = pd.DataFrame(rows).set_index('Seconds')
    if event.get('threshold') is not None:
        table['Recorded alert threshold'] = event['threshold']
    st.line_chart(table, height=240)
    st.caption(meaning)
    st.caption(f"Selected alert: {event['start_seconds']:.2f}–{event['end_seconds']:.2f} s. Missing scores stay blank; scores are not accuracy.")
