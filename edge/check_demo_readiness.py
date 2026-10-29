"""Non-invasive local-file preflight; never opens a camera or loads a model."""
from datetime import datetime,timezone
import json

from edge.prepare_detrac import write_json
from shared.demo_readiness import collect_readiness
from shared.evaluation import ROOT

OUTPUT=ROOT/'storage/demo-readiness/latest.json'


def main():
    result=collect_readiness(ROOT)
    result.update(test='Local file preflight only; camera/browser session states are not inspected by this CLI',
        checked_at_utc=datetime.now(timezone.utc).isoformat(),models_loaded=False,camera_started=False,
        training_performed=False,checkpoint_modified=False,production_database_modified=False,
        external_alerts='disabled',speakers_played=False)
    write_json(OUTPUT,result)
    print(json.dumps(result,indent=2),flush=True)
    print('Saved file preflight: '+str(OUTPUT),flush=True)


if __name__=='__main__':main()
