import hashlib
import itertools
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import numpy as np
import torch

from edge.road_video_check import RoadVideoCheck,road_profile
from edge.video_accident import DEFAULT_RUN,POSITIONS,VideoAccidentScorer,select_frames
from shared.street_video_library import street_videos


class ConstantModel(torch.nn.Module):
    def __init__(self,logit):
        super().__init__();self.logit=logit;self.shapes=[]
    def forward(self,x):
        self.shapes.append(tuple(x.shape));return torch.full((x.shape[0],1),self.logit)


def fake_run(root,classes=('accident',),tamper=False):
    torch.save({'classes':list(classes),'state_dict':{},'candidate_threshold':.5},root/'candidate.pt')
    digest=hashlib.sha256((root/'candidate.pt').read_bytes()).hexdigest()
    (root/'report.json').write_text(json.dumps({'checkpoint_sha256':'0'*64 if tamper else digest}))
    return root


class SequenceScorer:
    """Stands in for VideoAccidentScorer inside the road check."""
    def __init__(self,values):self.values=itertools.cycle(values);self.threshold=.5;self.version='fixture-video';self.resets=0
    def reset(self):self.resets+=1
    def update(self,frame,timestamp):return next(self.values)


class VideoAccidentTests(unittest.TestCase):
    def test_frames_are_causal_and_front_padded(self):
        times=[round(.3*i,2) for i in range(5)]           # 0.0 .. 1.2 s of history only
        picks=select_frames(times,1.2)
        self.assertEqual(len(picks),16)
        self.assertEqual(picks,sorted(picks))
        self.assertEqual(picks[0],0)                         # missing history -> earliest frame
        for offset,k in zip(POSITIONS,picks):
            self.assertLessEqual(times[k],max(1.2+offset,times[0]))  # never a future frame
        self.assertTrue(-4<POSITIONS[0]<POSITIONS[-1]<0)

    def test_scorer_verifies_checkpoint_and_shapes_input(self):
        with tempfile.TemporaryDirectory() as directory:
            model=ConstantModel(2.)
            scorer=VideoAccidentScorer(fake_run(Path(directory)),device='cpu',model=model)
            frame=np.zeros((90,160,3),dtype=np.uint8)
            score=scorer.update(frame,0.)
            self.assertAlmostEqual(score,float(torch.sigmoid(torch.tensor(2.))),places=5)
            self.assertEqual(model.shapes[-1],(1,3,16,112,112))
            for t in (.3,.6,5.,9.):scorer.update(frame,t)
            # bounded history: only frames a position can still select are kept
            self.assertTrue(all(t>9.-4.5 for t in list(scorer.times)[1:]))
            self.assertEqual(len(scorer.times),2)
            scorer.update(frame,1.)                              # clock went back -> reset
            self.assertEqual(list(scorer.times),[1.])
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError,'differs'):VideoAccidentScorer(fake_run(Path(directory),tamper=True),model=ConstantModel(0.))
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError,'classes'):VideoAccidentScorer(fake_run(Path(directory),('fight',)),model=ConstantModel(0.))

    def test_road_check_records_offline_candidates_without_alarming(self):
        clip=street_videos()['street-wrong_way-incident']
        with tempfile.TemporaryDirectory() as directory:
            models=Mock(versions={'accident':'fixture-accident','fight':'fixture-fight'})
            models.infer.return_value=(None,None,[])
            check=RoadVideoCheck(Path(directory))
            scorer=SequenceScorer([.2,.7,.8,.9,.1,.6,.7,.2])
            profile={**road_profile(clip),'fall_enabled':False,'video_accident_enabled':True}
            check.start_video(clip['absolute_path'],None,show_camera=False,models_factory=lambda:models,realtime=False,
                              profile=profile,video_accident_factory=lambda:scorer)
            while check.running():time.sleep(.05)
            worker=next(iter(check.workers.values()))
            report=worker.report()
            self.assertEqual(report['status'],'Replay complete')
            rows=worker.score_rows()
            self.assertTrue(all(r['video_accident'] is not None for r in rows))
            # two consecutive >=0.5 samples start one candidate per episode (2 per 8-sample cycle)
            self.assertEqual(len(report['video_accident']['candidates']),2*(len(rows)//8)+(1 if len(rows)%8>=3 else 0)+(1 if len(rows)%8>=7 else 0))
            self.assertEqual(report['video_accident']['peak'],.9)
            self.assertEqual(report['confirmations'],[])        # never routed to the alarm gate
            self.assertEqual(check.alarm_alerts(),[])
            self.assertIn('not routed to alarms',report['coverage']['video_accident'])

    def test_option_is_off_by_default(self):
        self.assertFalse(road_profile({'source_path':'x.mp4'})['video_accident_enabled'])

    @unittest.skipUnless((DEFAULT_RUN/'candidate.pt').is_file(),'trained candidate not present')
    def test_pinned_candidate_loads_and_scores(self):
        scorer=VideoAccidentScorer(device='cpu')
        score=scorer.update(np.zeros((360,640,3),dtype=np.uint8),0.)
        self.assertTrue(0.<=score<=1.)
        self.assertGreaterEqual(scorer.threshold,.5)
        selection=DEFAULT_RUN/'threshold-selection.json'
        if selection.is_file():  # threshold chosen on validation
            self.assertEqual(scorer.threshold,json.loads(selection.read_text())['selected_threshold'])


if __name__=='__main__':unittest.main()
