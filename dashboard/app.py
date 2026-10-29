from pathlib import Path
import importlib
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

# This entry point executes command_center with runpy. An older long-running
# Streamlit process can therefore retain imported replay modules after browser
# refresh. Refresh this explicit dependency chain once for the replay API update;
# never reload the core live models or alarm component on normal UI reruns.
from edge import video_zone_check
if getattr(video_zone_check,'REPLAY_API_VERSION',None)!=5:
    for module_name in ('shared.street_video_library','edge.live_zone_check','edge.video_zone_check','edge.anomaly_video_check',
                        'edge.road_video_check','dashboard.live_zone_panel','dashboard.road_video_panel','dashboard.street_video_panel','dashboard.anomaly_video_panel'):
        importlib.reload(importlib.import_module(module_name))
runpy.run_path(str(Path(__file__).with_name('command_center.py')), run_name='__main__')
