import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import torch

from edge.val_threshold import GRID, choose, metrics
from edge.video_accident import VideoAccidentScorer
from test_video_accident import ConstantModel, fake_run


class ValThresholdTests(unittest.TestCase):
    def test_grid_never_goes_below_half(self):
        self.assertEqual(GRID[0],.5);self.assertEqual(GRID[-1],.95);self.assertEqual(len(GRID),10)

    def test_rule_max_f1_then_precision_then_lower_threshold(self):
        scores=[.55,.65,.75,.85,.6,.7,.95,.4];truths=[False,True,True,True,False,False,True,False]
        rows=[metrics(scores,truths,t) for t in GRID]
        best=choose(rows)
        self.assertEqual(best['f1'],max(r['f1'] for r in rows))
        same=[r for r in rows if round(r['f1'],6)==round(best['f1'],6)]
        self.assertEqual(best['precision'],max(r['precision'] for r in same))
        tie=[{'threshold':.6,'f1':.8,'precision':.8},{'threshold':.7,'f1':.8,'precision':.8}]
        self.assertEqual(choose(tie)['threshold'],.6)

    def test_offline_scorer_uses_matching_selection_only(self):
        with tempfile.TemporaryDirectory() as directory:
            run=fake_run(Path(directory))
            digest=json.loads((run/'report.json').read_text())['checkpoint_sha256']
            (run/'threshold-selection.json').write_text(json.dumps({'checkpoint_sha256':digest,'selected_threshold':.7}))
            self.assertEqual(VideoAccidentScorer(run,device='cpu',model=ConstantModel(0.)).threshold,.7)
            (run/'threshold-selection.json').write_text(json.dumps({'checkpoint_sha256':'0'*64,'selected_threshold':.7}))
            self.assertEqual(VideoAccidentScorer(run,device='cpu',model=ConstantModel(0.)).threshold,.5)
            (run/'threshold-selection.json').write_text(json.dumps({'checkpoint_sha256':digest,'selected_threshold':.3}))
            self.assertEqual(VideoAccidentScorer(run,device='cpu',model=ConstantModel(0.)).threshold,.5)


if __name__=='__main__':unittest.main()
