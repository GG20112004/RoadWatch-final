# Road and street MP4 pairs

Open **Guided live check → Road / street video pairs**. Choose the category,
then Incident / reference example or Normal comparison. Each video plays locally
and has a download button. Accident/fight examples can be selected for the actual
model replay; other categories are previews, not newly implemented classifiers.

The 16 H.264 MP4s are in `data/road_demo/clips`, described and fingerprinted in
`data/road_demo/manifest.json`. The old evaluation manifest and live policies are
unchanged. Source recordings and download receipts are in `data/road_demo/sources`.
The library occupies 17.3 MiB; retained downloaded originals occupy 852 MiB.

| Category | Incident/reference | Normal comparison | Qualification |
|---|---|---|---|
| Accident | T-bone road collision, 6s | Ordinary road traffic, 20s | Existing development example, not held-out |
| Fight | Night street fight, 40s | Same street before fight, 25s | UCF-Crime Fighting027 + UCA descriptions |
| Fall | Person falls at marked road crossing, 31s | Matched road-crossing no-fall recording, 31s | Staged research; one shared scenario group |
| Wrong-way | Roundabout wrong-direction event, 18.8s | Ordinary road traffic, 20s | Original OTA timestamps required for rule evaluation |
| Stopped vehicle | Highlighted highway stop, 45s | Moving traffic later at same camera, 25s | Publisher-processed overlays; breakdown cause unknown |
| Crowd danger | People flee after a street fight, 16s | Dispersed street pedestrians, 23s | Proxy only, not verified stampede/crush |
| Restricted entry | Car crosses a roadside gate, 55s | Same gate closed, 20s | Provisional: courtyard included; not a street-only intrusion benchmark or proof of unauthorised entry |
| Mugging | Attempted roadside backpack robbery, 22s | Pre-event roadside walking, 22s | Manual review only; no mugging classifier |

The restricted-entry pair is the remaining setting exception. A corridor candidate
was rejected; this roadside boundary view is retained with an explicit provisional
warning, not presented as satisfying a strict street-only intrusion requirement.

All negative labels are target-specific, based on sampled visual review plus
publisher annotations (and prior user reviews where available). They are not a
full frame-by-frame human adjudication. Windows from the same source, particularly
fight/crowd and the matched falls, must remain grouped in any dataset split.
Training overlap is unknown. These 16 selected examples cannot establish accuracy.

## Actual fight replay, 15 October 2026

The full prepared fight pair was decoded and run through the existing live
accident/fight inference path, using original thresholds and two-sample policy:

- Street fight: peak fight score **0.781341**, **zero candidates**: missed positive.
- Normal comparison: peak fight score **0.386228**, **zero candidates**.

Results and model hashes are in `data/road_demo/fight_replay.json`; full numeric
scores and blank-canvas evidence checks are isolated under
`storage/integration/street-pair-check`. Production database, trained weights,
emergency dispatch, and decision thresholds were not modified. The MP4 library
does not itself enable alarms for falls, crowd, wrong-way, stopped vehicles,
restricted entry, or mugging.

Validation: all 16 outputs decoded to EOF; manifest hashes and bounded replay
allowlisting checked; browser playback, category and normal/incident switching,
and accident/fight handoff verified. All 242 automated tests passed. No physical
alarm sound was claimed or required for these quiet fight replay runs.

## Sources and attribution

- Falls: Ramon Sanchez-Iborra and coauthors, *Dataset for multi-perspective traffic
  video analysis*, [paper](https://www.nature.com/articles/s41597-026-06907-y),
  [Zenodo record 18375218](https://zenodo.org/records/18375218), CC BY 4.0.
  Only the two RSU scenario-3 ZIP members were downloaded using byte ranges;
  compressed sizes, source hashes and ZIP CRCs were checked. No complete 10 GB
  archive download. These are staged, real-camera recordings, not generated scenes.
- Street fight / robbery / boundary footage: public
  [UCF-Crime mirror](https://huggingface.co/datasets/mteb/ucf-crime), pinned revision
  `8d783bb55269300114f9773a3c068b48a4940e4a`. Temporal descriptions from the
  [UCA authors](https://github.com/Xuange923/Surveillance-Video-Understanding).
  Local educational research copies; annotation/code licences do not establish
  redistribution rights for the source footage.
- Highway stop: [NJIT/NJDOT demonstrations](https://web.njit.edu/~cliu/NJDOT/DEMOS.html),
  `CCTV_1-2014-9-4-11-0.mp4`, publisher first stop interval 35–62s. Existing overlays
  remain visible and must not be treated as model-generated predictions.
- Wrong-way: [Overhead Traffic Anomalies](https://huggingface.co/datasets/starwit/overhead-traffic-anomalies),
  publisher category 22, previously reviewed with original timestamp sidecars.
- Accident and ordinary traffic source URLs and prior human review basis are
  preserved from the existing evaluation manifest into this library manifest.

Rebuild from retained sources with `python -m edge.prepare_street_videos`.
No network access, training, or camera capture is performed by that command.
