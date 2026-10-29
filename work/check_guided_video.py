"""Real downloaded-video integration QA. No webcam or browser audio is opened."""
import json
import time
from pathlib import Path

from edge.video_zone_check import VideoZoneCheck,existing_videos,ROOT

check=VideoZoneCheck()
started=time.monotonic()
check.start_video(existing_videos()['walking-review'],realtime=False)
worker=next(iter(check.workers.values()))
worker.thread.join(timeout=120)
if check.running():
    check.stop()
    raise RuntimeError('Guided video QA timed out.')
snapshot=worker.snapshot()
if snapshot['status']!='Replay complete':raise RuntimeError(snapshot['record_error'] or snapshot['status'])
events=check.events()
assert events,'No actual zone candidate was saved.'
assert all(e['mode']=='offline video replay' for e in events)
assert len(check.alarm_alerts())>0
for event in events:check.evidence(event)
report=check.save_report(False,False,None)
summary={'test':'Real downloaded walking MP4 through existing models, tracker, zone rule and isolated evidence store',
         'run_root':str(check.run_root.relative_to(ROOT)),'video':worker.report(),
         'candidate_count':len(events),'verified_evidence_count':len(events),
         'first_confirmation_seconds':min(e['end_seconds'] for e in events),
         'retained_alarm_packets':len(check.alarm_alerts()),'report':str(report.relative_to(ROOT)),
         'elapsed_seconds':time.monotonic()-started,'camera_opened':False,
         'physical_sound_tested':False,'accuracy_evaluation':False,'production_database_modified':False,
         'models_trained_or_replaced':False}
out=ROOT/'work/guided-video-actual.json'
out.write_text(json.dumps(summary,indent=2,allow_nan=False),encoding='utf-8')
print(json.dumps(summary,indent=2,allow_nan=False))
