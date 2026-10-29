"""Persistent browser component: audio requires an explicit user click."""
from pathlib import Path
import time
import streamlit.components.v1 as components

alarm_component = components.declare_component('roadwatch_alarm', path=Path(__file__).parent/'alarm_component')


def fresh_alerts(hub, now=None):
    now = time.monotonic() if now is None else now
    alerts = []
    for worker in hub.workers.values():
        snapshot = worker.snapshot()
        if snapshot['status'] != 'Monitoring' or snapshot['updated_at'] is None or now-snapshot['updated_at'] > 3:
            continue
        alerts.extend(alert for alert in snapshot.get('alerts', []) if 0 <= now-alert['clock'] <= 3)
    return alerts


def render_alarm(hub):
    # Stable key keeps the iframe and AudioContext alive across fragment updates.
    alarm_component(alerts=fresh_alerts(hub), key='live_alarm', default=None)
