import json,time
from pathlib import Path
from edge.anomaly_video_check import AnomalyVideoCheck
from shared.street_video_library import street_videos
from edge.live_monitor import LiveModels
out={};models=LiveModels();clips=street_videos()
for key in ('street-fight-incident','street-fight-normal'):
 check=AnomalyVideoCheck(Path('storage/integration/street-pair-check').resolve())
 check.start_video(clips[key]['absolute_path'],models_factory=lambda:models,show_camera=False,realtime=False)
 worker=next(iter(check.workers.values()))
 worker.thread.join(180)
 if worker.thread.is_alive():check.stop();raise RuntimeError('Bounded replay timed out')
 report=json.loads(check.save_report().read_text())
 out[key]={'status':report['status'],'saved_candidates':report['saved_candidate_count'],'confirmations':report['confirmations'],'maximum_fight_score':max((r['fight'] for r in report['model_score_samples'] if r['fight'] is not None),default=None),'report':str(check.run_root/'report.json')}
 print(key,json.dumps(out[key]),flush=True)
Path('work/street-fight-pair-qa.json').write_text(json.dumps(out,indent=2))
