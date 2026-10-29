"""Fresh positive and normal video replay; no webcam or physical audio claim."""
import json
from time import perf_counter

from edge.anomaly_video_check import AnomalyVideoCheck,ROOT
from edge.video_zone_check import existing_videos

results=[]
models=None
for identifier in ('accident-gallery-05','walking-review'):
    check=AnomalyVideoCheck();check.models=models
    started=perf_counter()
    check.start_video(existing_videos()[identifier],realtime=False,show_camera=False)
    models=check.models
    worker=next(iter(check.workers.values()))
    worker.thread.join(timeout=120)
    if check.running():check.stop();raise RuntimeError('Video inference timed out.')
    if worker.snapshot()['status']!='Replay complete':raise RuntimeError(worker.snapshot()['record_error'])
    events=check.events()
    for event in events:check.evidence(event)
    if identifier=='accident-gallery-05':
        assert any(event['incident_type']=='Suspected accident' for event in events)
        assert any(alert['category']=='Suspected accident' for alert in check.alarm_alerts())
    else:assert not events and not check.alarm_alerts()
    report=check.save_report()
    data=json.loads(report.read_text())
    results.append({'clip':identifier,'run_root':str(check.run_root.relative_to(ROOT)),
        'report':str(report.relative_to(ROOT)),'decoded_frames':data['decoded_frames'],
        'sampled_frames':data['sampled_frames'],'confirmed_candidates':data['confirmations'],
        'saved_events':len(events),'verified_evidence':len(events),'elapsed_seconds':perf_counter()-started})
output={'test':'Fresh pretrained detector replay on a reused positive development clip and normal walking control',
        'results':results,'artificial_zones_enabled':False,'models_trained_or_replaced':False,
        'camera_opened':False,'physical_sound_tested':False,'production_database_modified':False,
        'external_alerts':'disabled','accuracy_evaluation':False}
(ROOT/'work/actual-anomaly-video-qa.json').write_text(json.dumps(output,indent=2,allow_nan=False),encoding='utf-8')
print(json.dumps(output,indent=2,allow_nan=False))
