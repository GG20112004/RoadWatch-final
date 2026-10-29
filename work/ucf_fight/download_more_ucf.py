"""Download the remaining UCF-Crime Fighting/Assault videos (Claude, 19 Oct 2026).

Reuses Codex's acquisition helpers (exact-range resumable downloads, per-file receipts,
size bounds) from work/dataset_acquisition_20261018/common.py. Writes ONLY to
data/external/ucf_crime_extra/ so Codex's ucf_crime receipt is untouched.
Same pinned mirror revision as Codex. Consumed/demo sources and already-downloaded
videos are skipped. Safe to re-run: finished files are verified, not re-downloaded.
"""
import sys
from pathlib import Path
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1] / 'dataset_acquisition_20261018'))
from common import *  # noqa: E402,F403  (ROOT, EXTERNAL, download, save_json, sha256, dataset_receipt)

LOCK = acquire_writer_lock('ucf_crime_extra')
REV = '8d783bb55269300114f9773a3c068b48a4940e4a'
BASE = f'https://huggingface.co/datasets/mteb/ucf-crime/resolve/{REV}/'
OUT = EXTERNAL / 'ucf_crime_extra'
USED = {'Fighting017', 'Fighting020', 'Fighting027', 'Fighting036', 'Fighting039', 'Fighting048', 'Robbery032'}


def canonical(key):
    return key.replace('Normal_Videos_', 'Normal_Videos').split('_x264')[0]


info = json.loads((ROOT / 'work/road-source-probe/ucf-info.txt').read_text())
uca = json.loads((ROOT / 'work/road-source-probe/uca-combined.json').read_text())
already = {i['source_id'] for i in json.loads((EXTERNAL / 'ucf_crime/selection-manifest.json').read_text())['items']}
files = {Path(s['rfilename']).stem: s['rfilename'] for s in info['siblings'] if s['rfilename'].endswith('.mp4')}

rows = []
for key, value in sorted(uca.items()):
    if not key.startswith(('Fighting', 'Assault')) or canonical(key) in USED or key in already or key not in files:
        continue
    if value['duration'] > 650:
        continue
    rows.append(dict(source_id=key, source_path=files[key], source_group='UCF-' + canonical(key),
                     original_annotations=value, scene_review='pending', event_review='pending', split='unassigned'))
print('Selected', len(rows), 'videos', flush=True)
save_json(OUT / 'selection-manifest.json', dict(
    revision=REV, selection_rule='All remaining UCF Fighting/Assault videos with UCA captions, <=650 s, '
    'excluding consumed demo/trial sources and videos already in data/external/ucf_crime.',
    consumed_ids_excluded=sorted(USED), items=rows,
    split_policy='Unassigned. Scene (street) and event visibility reviewed visually before any use.'))


def get(row):
    result = download(BASE + row['source_path'], OUT / 'raw' / row['source_path'], 350 * 1024 ** 2)
    print('UCF', row['source_id'], result['bytes'], flush=True)
    return result


results, errors = [], []
with ThreadPoolExecutor(2) as pool:
    futures = {pool.submit(get, r): r for r in rows}
    for future in as_completed(futures):
        try:
            results.append(future.result())
        except Exception as error:
            errors.append(dict(source_id=futures[future]['source_id'], error=repr(error)))
            print('UCF ERROR', errors[-1], flush=True)
dataset_receipt('ucf_crime_extra', results, revision=REV, completed_video_count=len(results),
                requested_video_count=len(rows), errors=errors,
                license_status='UCF/UCA source usage restrictions apply; mirror availability is not permission.',
                attribution='Sultani et al., UCF-Crime; UCA caption annotations; mteb mirror',
                label_scope='Unreviewed. Category/caption is not a frame label; scene may be indoor.')
print('UCF EXTRA COMPLETE', len(results), 'errors', len(errors), flush=True)
