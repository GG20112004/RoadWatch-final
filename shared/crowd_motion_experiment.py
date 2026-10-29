"""Offline hypothesis only: axial motion treats opposite streams as aligned.

This also misses opposed head-on motion. It is not a stampede predictor and is
deliberately absent from the live camera worker and camera configuration.
"""
import math
from shared.traffic_rules import TrafficRules


class AxialCrowdExperiment(TrafficRules):
    @staticmethod
    def _direction_disagreement(moving):
        if len(moving) < 3:
            return 0.
        total, cosine, sine = 0., 0., 0.
        for x,y in moving:
            speed=math.hypot(x,y)
            if speed:
                total+=speed
                cosine+=(x*x-y*y)/speed
                sine+=2*x*y/speed
        return max(0.,min(1.,1-math.hypot(cosine,sine)/total)) if total else 0.
