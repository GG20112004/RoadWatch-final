"""Development-library inference only; never opens a frozen test manifest."""
from pathlib import Path
import sys,json,time
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import cv2,torch
from edge.rules_fight import FightDemoScorer
from shared.incidents import sha256_file

def main():
    torch.set_num_threads(2);out=ROOT/'work/demo_rules';model=FightDemoScorer()
    library=json.loads((ROOT/'data/road_demo/manifest.json').read_text())['clips']
    ids=['street-fight-incident','street-fight-normal','street-accident-normal','street-mugging-normal']
    results=[]
    for ident in ids:
        clip=next(c for c in library if c['id']==ident);p=ROOT/clip['path'];assert sha256_file(p)==clip['sha256']
        cap=cv2.VideoCapture(str(p));fps=cap.get(5);index=0;rows=[];model.reset();began=time.monotonic()
        try:
            while True:
                ok,frame=cap.read()
                if not ok:break
                result=model.update(frame,index/fps)
                if result:rows.append(result)
                index+=1
        finally:cap.release()
        r=dict(id=ident,path=clip['path'],sha256=clip['sha256'],source_group=clip['source_group'],purpose='initial tuning pair' if ident.startswith('street-fight-') else 'predeclared extra development control, not tuned on',model=model.version,threshold=.5,alarm_seconds=[x['seconds'] for x in rows if x['alarm']],maximum_score=max((x['score'] for x in rows),default=None),samples=rows,processing_seconds=time.monotonic()-began)
        (out/(ident+'-own-fight.json')).write_text(json.dumps(r,indent=2));results.append(r);print(ident,'alarms',r['alarm_seconds'],'peak',r['maximum_score'],flush=True)
    (out/'fight-summary.json').write_text(json.dumps(results,indent=2))
    with (ROOT/'CODEX_WORKLOG.md').open('a',encoding='utf-8') as f:f.write('\n22 October 2026 — Step1 own-model fight demo: pinned run20261020T090129666898Z, hash verified, unchanged0.50 threshold; causal2s/16frame preprocessing,0.5s score cadence,two high samples confirm. Inferred only consumed development clips: '+str([(r['id'],r['alarm_seconds']) for r in results])+'. Reports work/demo_rules/fight-summary.json; no frozen test read/scored, no model changes.\n')
if __name__=='__main__':main()
