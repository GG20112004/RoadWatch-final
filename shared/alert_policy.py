"""Fresh live alerts, independent of database replays and browser sound state."""
from collections import deque
import uuid


class LiveAlertGate:
    def __init__(self):
        self.session = uuid.uuid4().hex
        self.sequence = 0
        self.last_time = None
        self.runs = {'accident': 0, 'fight': 0}
        self.sent = {'accident': False, 'fight': False}
        self.alerts = deque(maxlen=12)

    def update(self, timestamp, camera, accident, fight, candidates):
        if self.last_time is not None and (timestamp <= self.last_time or timestamp-self.last_time > .7):
            self.runs = dict.fromkeys(self.runs, 0)
        self.last_time = timestamp
        categories = []
        for kind, score, threshold, strict in (('accident', accident, .6, False), ('fight', fight, .8, True)):
            high = score is not None and (score > threshold if strict else score >= threshold)
            self.runs[kind] = self.runs[kind]+1 if high else 0
            if score is not None and not high:
                self.sent[kind] = False
            if self.runs[kind] >= 2 and not self.sent[kind]:
                categories.append('Suspected '+kind)
                self.sent[kind] = True
        categories.extend(candidate['kind'].replace('_', ' ')+' candidate' for candidate in candidates)
        for category in categories:
            self.emit(timestamp, camera, category)
        return list(self.alerts)

    def emit(self, timestamp, camera, category):
        """Publish an already-confirmed external rule alarm through the same UI path."""
        self.sequence += 1
        alert = {'id': f'{self.session}:{self.sequence}', 'camera': camera,
                 'category': category, 'clock': timestamp}
        self.alerts.append(alert)
        return alert
