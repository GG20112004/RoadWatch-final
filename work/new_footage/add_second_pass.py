"""Add the second-pass accident clips to the accident training set without touching anything else
(Claude, 20 Oct 2026).

Input: data/training/tad-accident-street-v2.json (current train/val; street test already held out) and the
second-pass verdicts in work/new_footage/verdicts.json. Rules (fixed before training):
  * Only second_pass accident verdicts are added; every existing window, group and split stays unchanged.
  * A new video fingerprint-linked to a FROZEN-TEST source (either accident test) is dropped; one linked to an
    existing train/val recording joins that recording's group and split; others are their own group.
  * Codex's camera hint pairs (work/tad_review/new-accident-groups.json candidate_pairs) join the two videos.
  * Remaining new groups: 85% train / 15% val (seed 154).
  * Windows: 2 s labelled windows inside acc (<= 2 per video) and clr (<= 2), 4 s causal context, cut with
    build_street_sets.cut (same clips folder).
Output: data/training/tad-accident-street-v3.json, storage/training/street-v3.json
"""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'work/new_footage'))
from build_street_sets import OUT, cut, sha256, starts  # noqa: E402

SEED = 154


def main():
    verdicts = json.loads((ROOT / 'work/new_footage/verdicts.json').read_text(encoding='utf-8'))
    links = json.loads((ROOT / 'work/new_footage/new_links.json').read_text(encoding='utf-8'))
    pages = {r['id']: r for r in json.loads((ROOT / 'work/new_footage/pages/accident_index.json').read_text(encoding='utf-8'))}
    base = json.loads((ROOT / 'data/training/tad-accident-street-v2.json').read_text(encoding='utf-8'))
    tests = [json.loads((ROOT / f'data/evaluation/{n}.json').read_text(encoding='utf-8'))['windows']
             for n in ('road-accident-street-test', 'road-accident-test')]
    test_sources = {w['source_video'] for t in tests for w in t} | {w['source_group'] for t in tests for w in t}
    split_of_video = {w['source_video']: (w['source_group'], w['split']) for w in base['windows'] if w.get('source_video')}
    hint_pairs = [(Path(p['a']).stem, Path(p['b']).stem) for p in
                  json.loads((ROOT / 'work/tad_review/new-accident-groups.json').read_text(encoding='utf-8'))['candidate_pairs']]

    new = sorted(k for k, v in verdicts['videos'].items() if v.get('second_pass') and v['verdict'] == 'accident')
    group, split, dropped = {}, {}, {}
    for v in new:
        linked = [l['existing'] for l in links[v]['links']]
        if links[v]['frozen_test_links'] or any(x in test_sources or x.replace('new:', '') in test_sources for x in linked):
            dropped[v] = 'linked to frozen-test footage'
            continue
        known = [split_of_video[x] for x in linked if x in split_of_video]
        if known:
            group[v], split[v] = known[0]
        else:
            group[v] = 'new-' + v
    for a, b in hint_pairs:
        ka, kb = f'accident_benchmark_extra__{a}', f'accident_benchmark_extra__{b}'
        if ka in group and kb in group:
            group[kb] = group[ka]
            if ka in split: split[kb] = split[ka]
    free = sorted({group[v] for v in group if v not in split})
    rng = random.Random(SEED); rng.shuffle(free)
    val = set(free[:round(len(free) * .15)])
    for v in group:
        split.setdefault(v, 'val' if group[v] in val else 'train')

    rows = []
    for v in sorted(group):
        r, src = verdicts['videos'][v], ROOT / pages[v]['path']
        plans = [(s, True) for s in starts(r['acc'], 2, 2.0)] + [(s, False) for s in starts(r['clr'], 2, 2.0)]
        ids = [(s, f'{v}-{int(round(s * 100)):06d}') for s, _ in plans]
        made = cut(src, [(s - 2, s + 2, i) for s, i in ids], OUT / 'ctx4')
        for (s, label), (_, i) in zip(plans, ids):
            if i not in made:
                continue
            rows.append({'id': i, 'path': made[i].relative_to(ROOT).as_posix(), 'source_sha256': sha256(made[i]),
                         'source_group': group[v], 'split': split[v], 'start_seconds': .05, 'end_seconds': 3.85,
                         'labels': {'accident': label}, 'reviewer': verdicts['reviewer'] + '; second pass on zoom sheets',
                         'label_basis': f"Window {s:.2f}-{s + 2:.2f} s of {v} inside {'acc' if label else 'clr'}; {r['basis']}; {r['note']}"
                                        ' | input: 4 s causal context',
                         'source_video': v, 'origin': {'video': pages[v]['path'], 'video_sha256': pages[v]['sha256']}})
    out = {**base, 'scope': base['scope'] + ' + second-pass reviewed accident clips (add_second_pass.py)',
           'windows': base['windows'] + rows}
    (ROOT / 'data/training/tad-accident-street-v3.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
    count = lambda ws: {f"{s}/{'pos' if p else 'neg'}": sum(w['split'] == s and w['labels']['accident'] == p for w in ws)
                        for s in ('train', 'val') for p in (True, False)}
    summary = {'added': count(rows), 'total': count(out['windows']), 'new_videos': len(group),
               'new_groups': len(set(group.values())), 'dropped': dropped}
    (ROOT / 'storage/training/street-v3.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
