"""Cut UCF-Crime street fight / non-fight windows and freeze a road fight test set.

Claude, 19 Oct 2026. Inputs: Codex's verified UCF-Crime download (85 videos) and the
UCA caption timestamps stored in data/external/ucf_crime/selection-manifest.json.

Labels are CAPTION-DERIVED (keyword rules on UCA sentences), not frame-reviewed.
Test windows additionally get contact sheets for visual review; the test manifest is
only final after that review (work/ucf_fight/test_review.json).

Outputs (new files only; nothing existing is modified):
  data/training/videos/ucf_windows/<id>.mp4    2.0 s clips (max width 640)
  data/training/ucf-fight-windows.json         every window with split + label
  data/training/scfd-ucf-fight.json            SCFD + UCF train/val for edge.train_video
  data/evaluation/road-fight-test.draft.json   frozen-candidate road test (UCF only)
  work/ucf_fight/review/sheet_NNN.jpg          4 frames per test window, 4 windows/sheet
  storage/training/ucf-fight-build.json        summary
Run: double-click work/ucf_fight/RUN_BUILD_UCF_FIGHT.bat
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
UCF = ROOT / 'data/external/ucf_crime'
OUT_CLIPS = ROOT / 'data/training/videos/ucf_windows'
REVIEW = ROOT / 'work/ucf_fight/review'
SEED = 154
CLIP_SECONDS = 2.0
WINDOW = (0.05, 1.85)          # same 1.8 s length as the SCFD manifest
MAX_WIDTH = 640
MAX_POS_PER_SEGMENT = 6
MAX_NEG_PER_VIDEO = 6
NEG_GAP = 10.0                 # seconds away from any violent/chase caption

VIOLENT = re.compile(r'\b(fight|fought|fighting|hit|hits|hitting|beat|beats|beating|beaten|punch\w*|kick\w*|'
                     r'slash\w*|stab\w*|attack\w*|assault\w*|brawl\w*|scuffle\w*|wrestl\w*|struggl\w*|'
                     r'knock\w* (?:him|her|the \w+) (?:down|to)|threw (?:him|her) to the ground)\b', re.I)
UNSAFE_NEG = re.compile(r'\b(ran|run|running|chas\w*|fled|flee\w*|grab\w*|robb\w*|snatch\w*|push\w*|pull\w*|'
                        r'argu\w*|quarrel\w*|knife|gun|machete|stick|blood|fell|fall\w*|lying)\b', re.I)
POSITIVE_CATS = {'Assault', 'Fighting'}           # violent captions here = person-on-person
NEGATIVE_CATS = {'Training_Normal', 'RoadAccidents', 'Assault', 'Fighting'}


def sha256(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def plan_windows(item, category):
    """Return [(start_seconds, label, caption)] for one source video."""
    ann = item['original_annotations']
    segs = list(zip(ann['timestamps'], ann['sentences']))
    risky = [(a, b) for (a, b), s in segs if VIOLENT.search(s) or UNSAFE_NEG.search(s)]
    duration = float(ann['duration'])
    plan = []
    if category in POSITIVE_CATS and not any(VIOLENT.search(s) for _, s in segs):
        return []  # labelled Assault/Fighting but no captioned violence: calm windows untrustworthy
    if category in POSITIVE_CATS:
        for (a, b), sentence in segs:
            if not VIOLENT.search(sentence) or b - a < CLIP_SECONDS:
                continue
            n = max(1, min(MAX_POS_PER_SEGMENT, int((b - a) // CLIP_SECONDS)))
            for start in np.linspace(a, b - CLIP_SECONDS, n):
                plan.append((round(float(start), 2), True, sentence.strip()))
    if category in NEGATIVE_CATS:
        negatives = []
        for (a, b), sentence in segs:
            if VIOLENT.search(sentence) or UNSAFE_NEG.search(sentence) or b - a < CLIP_SECONDS:
                continue
            for start in np.arange(a, b - CLIP_SECONDS + 1e-6, max(CLIP_SECONDS, (b - a) / 3)):
                end = start + CLIP_SECONDS
                if all(end + NEG_GAP <= ra or start - NEG_GAP >= rb for ra, rb in risky) and end <= duration:
                    negatives.append((round(float(start), 2), False, sentence.strip()))
        rng = random.Random(f'{SEED}-{item["source_id"]}')
        rng.shuffle(negatives)
        plan.extend(sorted(negatives[:MAX_NEG_PER_VIDEO]))
    return sorted(plan)


def cut(source, plan, prefix):
    """Decode the source once; write each 2 s window as its own clip."""
    cap = cv2.VideoCapture(str(source))
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0:
        raise SystemExit(f'Unreadable FPS: {source}')
    wanted = {i: (int(round(s * fps)), int(round((s + CLIP_SECONDS) * fps))) for i, (s, _, _) in enumerate(plan)}
    frames = defaultdict(list)
    index = 0
    last = max(e for _, e in wanted.values()) if wanted else -1
    while index <= last:
        ok, frame = cap.read()
        if not ok:
            break
        for i, (a, e) in wanted.items():
            if a <= index < e:
                h, w = frame.shape[:2]
                if w > MAX_WIDTH:
                    frame_small = cv2.resize(frame, (MAX_WIDTH, int(h * MAX_WIDTH / w)), interpolation=cv2.INTER_AREA)
                else:
                    frame_small = frame
                frames[i].append(frame_small)
        index += 1
    cap.release()
    results = []
    for i, (start, label, caption) in enumerate(plan):
        clip = frames.get(i, [])
        if len(clip) < int(CLIP_SECONDS * fps) - 1:
            continue  # window ran past the decodable end
        identifier = f'{prefix}-{int(start*100):06d}'
        path = OUT_CLIPS / f'{identifier}.mp4'
        if not path.exists():
            h, w = clip[0].shape[:2]
            writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))
            for f in clip:
                writer.write(f)
            writer.release()
        results.append(dict(id=identifier, path=path, start=start, label=label, caption=caption,
                            preview=[clip[k] for k in np.linspace(0, len(clip) - 1, 4).astype(int)]))
    return results


def sheet(rows, number):
    tiles = []
    for row in rows:
        frames = [cv2.resize(f, (240, 135)) for f in row['preview']]
        strip = np.hstack(frames)
        banner = np.zeros((26, strip.shape[1], 3), np.uint8)
        text = f"{row['id']}  label={'FIGHT' if row['label'] else 'no-fight'}"
        cv2.putText(banner, text, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, .5, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(np.vstack([banner, strip]))
    path = REVIEW / f'sheet_{number:03d}.jpg'
    cv2.imwrite(str(path), np.vstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 80])
    return path


def main():
    OUT_CLIPS.mkdir(parents=True, exist_ok=True)
    REVIEW.mkdir(parents=True, exist_ok=True)
    selection = json.loads((UCF / 'selection-manifest.json').read_text(encoding='utf-8'))
    receipt = {Path(f['path']).name: f for f in json.loads((UCF / 'receipt.json').read_text(encoding='utf-8'))['files']}
    excluded = set(selection.get('consumed_ids_excluded', []))

    # Source-grouped split, decided BEFORE any model sees UCF: test is frozen first.
    rng = random.Random(SEED)
    items = sorted(selection['items'], key=lambda it: it['source_id'])
    by_cat = defaultdict(list)
    for it in items:
        by_cat[it['source_path'].split('/')[1]].append(it)
    planned = {}
    for cat, group in by_cat.items():
        for it in group:
            planned[it['source_id']] = plan_windows(it, cat)
    split = {}
    for cat, group in by_cat.items():
        has_pos = [it for it in group if any(l for _, l, _ in planned[it['source_id']])]
        only_neg = [it for it in group if it not in has_pos and planned[it['source_id']]]
        for pool, test_share in ((has_pos, 1 / 3), (only_neg, 1 / 4)):
            ids = [it['source_id'] for it in pool]
            rng.shuffle(ids)
            n_test = round(len(ids) * test_share)
            n_val = round((len(ids) - n_test) * .2)
            for k, sid in enumerate(ids):
                split[sid] = 'test' if k < n_test else 'val' if k < n_test + n_val else 'train'

    windows, rejected, test_rows = [], [], []
    for it in items:
        sid = it['source_id']
        plan = planned[sid]
        if not plan or sid.replace('_x264', '') in excluded:
            continue
        source = UCF / 'raw' / it['source_path']
        entry = receipt.get(source.name)
        if entry is None or not source.is_file() or source.stat().st_size != entry['bytes'] or sha256(source) != entry['sha256']:
            rejected.append({'source': sid, 'reason': 'missing or does not match receipt'}); continue
        print(f'Cutting {sid}: {len(plan)} windows ({split[sid]})', flush=True)
        for row in cut(source, plan, 'ucf-' + sid.replace('_x264', '')):
            record = {
                'id': row['id'], 'path': row['path'].relative_to(ROOT).as_posix(),
                'source_sha256': sha256(row['path']), 'source_group': it['source_group'],
                'split': split[sid], 'start_seconds': WINDOW[0], 'end_seconds': WINDOW[1],
                'labels': {'fight': row['label']},
                'reviewer': 'Caption-derived (keyword rules on UCA sentence); not frame-reviewed',
                'label_basis': f"UCA caption: {row['caption']}",
                'origin': {'video': it['source_path'], 'video_sha256': entry['sha256'],
                           'start_seconds': row['start'], 'end_seconds': round(row['start'] + CLIP_SECONDS, 2)},
            }
            windows.append(record)
            if split[sid] == 'test':
                test_rows.append(row)

    sheets = []
    for k in range(0, len(test_rows), 4):
        sheets.append(sheet(test_rows[k:k + 4], k // 4 + 1).relative_to(ROOT).as_posix())

    common = {'schema_version': 1, 'classes': ['fight']}
    (ROOT / 'data/training/ucf-fight-windows.json').write_text(json.dumps(
        {**common, 'windows': windows, 'scope': 'UCF-Crime street windows; caption-derived labels; '
         'split by original video before any training.'}, indent=2), encoding='utf-8')
    scfd = json.loads((ROOT / 'data/training/scfd-fight-pilot.json').read_text(encoding='utf-8'))
    combined = [w for w in scfd['windows'] if w['split'] in ('train', 'val')] + [w for w in windows if w['split'] in ('train', 'val')]
    (ROOT / 'data/training/scfd-ucf-fight.json').write_text(json.dumps(
        {**common, 'windows': combined, 'scope': 'SCFD (train/val only) + UCF street train/val. '
         'UCF test windows are excluded and live in data/evaluation/road-fight-test.draft.json.'}, indent=2), encoding='utf-8')
    test = [w for w in windows if w['split'] == 'test']
    draft = {**common, 'status': 'DRAFT - finalise after visual review of work/ucf_fight/review sheets',
             'windows': test, 'never_train_on_this': True}
    draft_path = ROOT / 'data/evaluation/road-fight-test.draft.json'
    draft_path.write_text(json.dumps(draft, indent=2), encoding='utf-8')
    counts = defaultdict(int)
    for w in windows:
        counts[f"{w['split']}/{'fight' if w['labels']['fight'] else 'no-fight'}"] += 1
    groups = defaultdict(set)
    for w in windows:
        groups[f"{w['split']}/{'fight' if w['labels']['fight'] else 'no-fight'}"].add(w['source_group'])
    summary = {'windows': len(windows), 'counts': dict(sorted(counts.items())),
               'source_groups': {k: len(v) for k, v in sorted(groups.items())},
               'test_split_videos': sorted(s for s, v in split.items() if v == 'test'),
               'review_sheets': sheets, 'rejected': rejected,
               'test_draft_sha256': sha256(draft_path)}
    out = ROOT / 'storage/training/ucf-fight-build.json'
    out.write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
