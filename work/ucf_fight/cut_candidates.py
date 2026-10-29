"""Stage 1 of the reviewed UCF fight set (Claude, 19 Oct 2026): cut candidate windows.

Lesson from build_ucf_fight.py: UCA caption spans are loose, so a 2 s slice of a
'beating' caption often shows no visible fight. Here every candidate is cut and put
on a contact sheet; NOTHING is labelled or split until a visual review file exists
(stage 2: finalize_reviewed.py).

Sources: data/external/ucf_crime (Codex) and data/external/ucf_crime_extra (Claude),
each verified against its receipt.json. Writes:
  data/training/videos/ucf_candidates/<id>.mp4      2.0 s clips, max width 640
  work/ucf_fight/candidates.json                     every candidate + caption + origin
  work/ucf_fight/review2/<kind>_NNN.jpg              4 windows per sheet, 4 frames each
Run: double-click work/ucf_fight/RUN_CUT_CANDIDATES.bat
"""
from collections import defaultdict
import hashlib
import json
import random
import re
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SOURCES = [ROOT / 'data/external/ucf_crime', ROOT / 'data/external/ucf_crime_extra']
OUT = ROOT / 'data/training/videos/ucf_candidates'
REVIEW = ROOT / 'work/ucf_fight/review2'
SEED = 154
CLIP = 2.0
MAX_WIDTH = 640
POS_STEP = 2.0          # candidate every 2 s ...
POS_SPAN = 6.0          # ... over the first 6 s of each violent caption
MAX_POS_PER_VIDEO = 10
MAX_NEG_PER_VIDEO = 4
NEG_GAP = 10.0

VIOLENT = re.compile(r'\b(fight|fought|fighting|hit|hits|hitting|beat|beats|beating|beaten|punch\w*|kick\w*|'
                     r'slash\w*|stab\w*|attack\w*|assault\w*|brawl\w*|scuffle\w*|wrestl\w*|struggl\w*|'
                     r'knock\w* (?:him|her|the \w+) (?:down|to)|threw (?:him|her) to the ground)\b', re.I)
UNSAFE_NEG = re.compile(r'\b(ran|run|running|chas\w*|fled|flee\w*|grab\w*|robb\w*|snatch\w*|push\w*|pull\w*|'
                        r'argu\w*|quarrel\w*|knife|gun|machete|stick|blood|fell|fall\w*|lying)\b', re.I)
POSITIVE_CATS = {'Assault', 'Fighting'}
NEGATIVE_CATS = {'Training_Normal', 'RoadAccidents', 'Assault', 'Fighting'}


def sha256(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def plan(item, category):
    ann = item['original_annotations']
    segs = list(zip(ann['timestamps'], ann['sentences']))
    duration = float(ann['duration'])
    violent = [(a, b, s) for (a, b), s in segs if VIOLENT.search(s)]
    if category in POSITIVE_CATS and not violent:
        return []
    out = []
    if category in POSITIVE_CATS:
        for a, b, s in violent:
            last = min(b, a + POS_SPAN) - CLIP
            starts = np.arange(max(0, a - .5), max(a - .5, last) + 1e-6, POS_STEP) if last > a - .5 else [max(0, a - .5)]
            for st in starts:
                if st + CLIP <= duration:
                    out.append((round(float(st), 2), 'fight_candidate', s.strip()))
    if category in NEGATIVE_CATS:
        risky = [(a, b) for (a, b), s in segs if VIOLENT.search(s) or UNSAFE_NEG.search(s)]
        negs = []
        for (a, b), s in segs:
            if VIOLENT.search(s) or UNSAFE_NEG.search(s) or b - a < CLIP:
                continue
            for st in np.arange(a, b - CLIP + 1e-6, max(CLIP, (b - a) / 3)):
                en = st + CLIP
                if en <= duration and all(en + NEG_GAP <= ra or st - NEG_GAP >= rb for ra, rb in risky):
                    negs.append((round(float(st), 2), 'calm_candidate', s.strip()))
        random.Random(f"{SEED}-{item['source_id']}").shuffle(negs)
        out.extend(negs[:MAX_NEG_PER_VIDEO])
    fights = sorted(r for r in out if r[1] == 'fight_candidate')
    if len(fights) > MAX_POS_PER_VIDEO:
        keep = set(np.linspace(0, len(fights) - 1, MAX_POS_PER_VIDEO).astype(int))
        out = [r for r in out if r[1] != 'fight_candidate'] + [f for k, f in enumerate(fights) if k in keep]
    # de-duplicate identical starts (overlapping captions)
    seen, unique = set(), []
    for row in sorted(out):
        if (row[0], row[1]) not in seen:
            seen.add((row[0], row[1])); unique.append(row)
    return unique


def cut(source, rows, prefix):
    cap = cv2.VideoCapture(str(source))
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0:
        return [], 0
    want = {i: (int(round(s * fps)), int(round((s + CLIP) * fps))) for i, (s, _, _) in enumerate(rows)}
    frames, index = defaultdict(list), 0
    last = max((e for _, e in want.values()), default=-1)
    while index <= last:
        ok, frame = cap.read()
        if not ok:
            break
        hits = [i for i, (a, e) in want.items() if a <= index < e]
        if hits:
            h, w = frame.shape[:2]
            small = cv2.resize(frame, (MAX_WIDTH, int(h * MAX_WIDTH / w)), interpolation=cv2.INTER_AREA) if w > MAX_WIDTH else frame
            for i in hits:
                frames[i].append(small)
        index += 1
    cap.release()
    results = []
    for i, (start, kind, caption) in enumerate(rows):
        clip = frames.get(i, [])
        if len(clip) < int(CLIP * fps) - 1:
            continue
        ident = f'{prefix}-{int(start * 100):06d}'
        path = OUT / f'{ident}.mp4'
        if not path.exists():
            h, w = clip[0].shape[:2]
            writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))
            for f in clip:
                writer.write(f)
            writer.release()
        picks = [clip[k] for k in np.linspace(0, len(clip) - 1, 4).astype(int)]
        results.append(dict(id=ident, path=path, start=start, kind=kind, caption=caption, preview=picks))
    return results, fps


def sheet(rows, path):
    tiles = []
    for row in rows:
        strip = np.hstack([cv2.resize(f, (240, 135)) for f in row['preview']])
        banner = np.zeros((24, strip.shape[1], 3), np.uint8)
        cv2.putText(banner, row['id'], (6, 17), cv2.FONT_HERSHEY_SIMPLEX, .5, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(np.vstack([banner, strip]))
    cv2.imwrite(str(path), np.vstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 78])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    REVIEW.mkdir(parents=True, exist_ok=True)
    candidates, problems, previews = [], [], defaultdict(list)
    for base in SOURCES:
        manifest, receipt = base / 'selection-manifest.json', base / 'receipt.json'
        if not manifest.is_file() or not receipt.is_file():
            problems.append({'source': base.name, 'reason': 'no completed receipt yet (download unfinished)'}); continue
        files = {Path(f['path']).name: f for f in json.loads(receipt.read_text(encoding='utf-8'))['files']}
        for item in sorted(json.loads(manifest.read_text(encoding='utf-8'))['items'], key=lambda r: r['source_id']):
            category = item['source_path'].split('/')[1]
            rows = plan(item, category)
            if not rows:
                continue
            video = base / 'raw' / item['source_path']
            entry = files.get(video.name)
            if entry is None or not video.is_file() or video.stat().st_size != entry['bytes'] or sha256(video) != entry['sha256']:
                problems.append({'source': item['source_id'], 'reason': 'missing or does not match receipt'}); continue
            print(f"Cutting {item['source_id']}: {len(rows)} candidates", flush=True)
            cut_rows, fps = cut(video, rows, 'ucf-' + item['source_id'].replace('_x264', ''))
            for row in cut_rows:
                candidates.append({
                    'id': row['id'], 'path': row['path'].relative_to(ROOT).as_posix(), 'clip_sha256': sha256(row['path']),
                    'kind': row['kind'], 'caption': row['caption'], 'category': category,
                    'source_id': item['source_id'], 'source_group': item['source_group'], 'dataset': base.name,
                    'origin': {'video': f"{base.relative_to(ROOT).as_posix()}/raw/{item['source_path']}",
                               'video_sha256': entry['sha256'], 'start_seconds': row['start'],
                               'end_seconds': round(row['start'] + CLIP, 2), 'fps': fps}})
                previews[row['kind']].append(row)
    sheets = defaultdict(list)
    for kind, rows in previews.items():
        for k in range(0, len(rows), 4):
            path = REVIEW / f'{kind}_{k // 4 + 1:03d}.jpg'
            sheet(rows[k:k + 4], path)
            sheets[kind].append({'sheet': path.relative_to(ROOT).as_posix(), 'ids': [r['id'] for r in rows[k:k + 4]]})
    summary = {'candidates': len(candidates),
               'by_kind': {k: len(v) for k, v in previews.items()},
               'videos': len({c['source_id'] for c in candidates}),
               'problems': problems,
               'sheets': {k: len(v) for k, v in sheets.items()}}
    (ROOT / 'work/ucf_fight/candidates.json').write_text(json.dumps(
        {'summary': summary, 'sheets': sheets, 'candidates': candidates,
         'status': 'UNREVIEWED candidates - not labels. Use finalize_reviewed.py after visual review.'}, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
