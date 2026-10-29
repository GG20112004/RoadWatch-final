"""4-second causal context for the reviewed TAD windows (Claude, 19 Oct 2026).

Why: the 2 s model confused the 2 s just before impact with the impact itself. Here every
reviewed window keeps its id, label, recording group and split, but the model input becomes the
4 s ENDING where the labelled 2 s window ends: [s-2, s+2] of the source video. Labels still
describe the last 2 s (s..s+2). No future frames are used, so it matches live use. If fewer than
2 s precede the window, the clip is front-padded with its first frame so every input is 4 s.

The frozen test is NOT re-chosen: data/evaluation/road-accident-test.json is verified against its
.sha256 record and transformed one-to-one into road-accident-test.context4.json (same ids, labels,
groups), which records the frozen file's hash and gets its own .sha256 so edge.eval_video accepts it.
Outputs:
  data/training/videos/tad_windows4/<id>.mp4
  data/training/tad-accident-context4.json             train/val
  data/evaluation/road-accident-test.context4.json (+ .sha256)
"""
import hashlib
import json
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data/training/videos/tad_windows4'
FROZEN = ROOT / 'data/evaluation/road-accident-test.json'
TEST4 = ROOT / 'data/evaluation/road-accident-test.context4.json'
TRAIN4 = ROOT / 'data/training/tad-accident-context4.json'
CONTEXT, CLIP, MAX_WIDTH = 2.0, 2.0, 640


def sha256(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def cut(source, rows):
    """rows: [(label_window_start, ident)]. Writes 4 s causal clips; returns {ident: path}."""
    done = {i: OUT / f'{i}.mp4' for _, i in rows if (OUT / f'{i}.mp4').exists()}
    todo = [(s, i) for s, i in rows if i not in done]
    if not todo:
        return done
    cap = cv2.VideoCapture(str(source))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total = int(round((CONTEXT + CLIP) * fps))
    want = {i: (int(round((s - CONTEXT) * fps)), int(round((s + CLIP) * fps))) for s, i in todo}
    frames, index, last = {i: [] for i in want}, 0, max(e for _, e in want.values())
    while index < last:
        ok, frame = cap.read()
        if not ok:
            break
        hits = [i for i, (a, e) in want.items() if max(a, 0) <= index < e]
        if hits:
            h, w = frame.shape[:2]
            small = cv2.resize(frame, (MAX_WIDTH, int(h * MAX_WIDTH / w) // 2 * 2), interpolation=cv2.INTER_AREA) if w > MAX_WIDTH else frame
            for i in hits:
                frames[i].append(small)
        index += 1
    cap.release()
    for i, (a, e) in want.items():
        clip = frames[i]
        if len(clip) < (e - max(a, 0)) - 1:
            raise SystemExit(f'{i}: source ended early')
        clip = [clip[0]] * max(0, total - len(clip)) + clip  # front-pad when < 2 s of history
        h, w = clip[0].shape[:2]
        for attempt in range(3):  # the mp4v encoder occasionally throws "Invalid pts"; retry clean
            try:
                writer = cv2.VideoWriter(str(OUT / f'{i}.mp4'), cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))
                for f in clip:
                    writer.write(f.copy())
                writer.release()
                break
            except cv2.error as error:
                writer.release()
                (OUT / f'{i}.mp4').unlink(missing_ok=True)
                print(f'{i}: write retry {attempt + 1} ({error})', flush=True)
        else:
            raise SystemExit(f'{i}: could not write clip')
        done[i] = OUT / f'{i}.mp4'
    return done


def convert(windows, inventory):
    by_video = {}
    for w in windows:
        by_video.setdefault(w['source_video'], []).append(w)
    out = []
    for n, (vid, rows) in enumerate(sorted(by_video.items()), 1):
        paths = cut(ROOT / inventory[vid]['path'], [(w['source_window_seconds'][0], w['id']) for w in rows])
        for w in rows:
            s = w['source_window_seconds'][0]
            path = paths[w['id']]
            out.append({**w, 'path': path.relative_to(ROOT).as_posix(), 'source_sha256': sha256(path),
                        'start_seconds': 0.05, 'end_seconds': CONTEXT + CLIP - 0.15,
                        'input_seconds': [round(s - CONTEXT, 2), round(s + CLIP, 2)],
                        'front_padded_seconds': round(max(0.0, CONTEXT - s), 2),
                        'label_basis': w['label_basis'] + ' | input: 4 s causal context ending at the labelled window end'})
        if n % 50 == 0:
            print(f'{n}/{len(by_video)} videos', flush=True)
    return sorted(out, key=lambda w: w['id'])


def main():
    body = FROZEN.read_bytes()
    record = FROZEN.with_suffix('.json.sha256').read_text().split()[0]
    if hashlib.sha256(body).hexdigest() != record:
        raise SystemExit('Frozen accident test changed since freezing; refusing.')
    inventory = {i['id']: i for i in json.loads((ROOT / 'work/tad_accident/inventory.json').read_text(encoding='utf-8'))['items']}
    OUT.mkdir(parents=True, exist_ok=True)
    frozen = json.loads(body)
    test4 = {**frozen, 'derived_from': 'data/evaluation/road-accident-test.json', 'derived_from_sha256': record,
             'derivation': 'Same windows/labels/groups; model input = 4 s causal context (make_context4.py).',
             'windows': convert(frozen['windows'], inventory)}
    if TEST4.exists():
        print('context4 test already exists; left unchanged.')
    else:
        data = json.dumps(test4, indent=2).encode('utf-8')
        TEST4.write_bytes(data)
        TEST4.with_suffix('.json.sha256').write_text(hashlib.sha256(data).hexdigest() + f'  {TEST4.name}\n', encoding='utf-8')
    trainval = json.loads((ROOT / 'data/training/tad-accident-reviewed.json').read_text(encoding='utf-8'))
    TRAIN4.write_text(json.dumps({**trainval, 'scope': trainval['scope'] + ' Input: 4 s causal context.',
                                  'windows': convert(trainval['windows'], inventory)}, indent=2), encoding='utf-8')
    print('done', len(test4['windows']), 'test,', len(trainval['windows']), 'train/val')


if __name__ == '__main__':
    main()
