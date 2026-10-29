"""Separate status-table hook for Claude; no shared/dashboard edits required."""
from pathlib import Path
import json


def demo_rule_status(root=None):
    """Return honest demo readiness rows. No accuracy is inferred from chosen clips."""
    root=Path(root) if root is not None else Path(__file__).resolve().parents[1]
    path=root/'DEMO_VIDEOS/RULES_DEMOS.json'
    if not path.is_file():return []
    data=json.loads(path.read_text())
    return [{'Check':s['kind'].replace('_',' ').title(),
             'Status':s['status'],'Demo pair':'Qualifies' if s['demo_pair_passed'] else 'FAILED — do not present as working',
             'Incident alarm (player s)':s['incident_alarm_seconds'],'Normal alarm (player s)':s['normal_alarm_seconds'],
             'Accuracy / precision / recall / F1':'Not measured by this task',
             'Limits':s['notes']} for s in data['statuses']]
