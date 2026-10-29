import unittest
import numpy as np
import torch
from edge.rules_fight import FightDemoScorer,THRESHOLD


class FightDemoTests(unittest.TestCase):
    def test_pinned_threshold_warmup_two_high_samples_and_reset(self):
        class Toy(torch.nn.Module):
            def forward(self,x):
                assert tuple(x.shape)==(1,3,16,112,112)
                return torch.ones((1,1),device=x.device)
        scorer=FightDemoScorer.__new__(FightDemoScorer)
        scorer.torch=torch;scorer.device=torch.device('cpu');scorer.model=Toy();scorer.reset()
        frame=np.zeros((48,64,3),np.uint8);rows=[]
        for i in range(32):
            r=scorer.update(frame,i/10)
            if r:rows.append(r)
        self.assertEqual(THRESHOLD,.5);self.assertAlmostEqual(rows[0]['seconds'],2.)
        self.assertFalse(rows[0]['alarm']);self.assertTrue(rows[1]['alarm'])
        self.assertEqual(sum(r['alarm'] for r in rows),1)
        self.assertIsNone(scorer.update(frame,0.));self.assertEqual(scorer.high,0)


if __name__=='__main__':unittest.main()
