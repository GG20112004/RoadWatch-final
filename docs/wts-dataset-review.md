# Teammate's Kaggle dataset: initial suitability review

Checked October 8, 2026. User supplied [AI_City_Challenge_Track2_P1](https://www.kaggle.com/datasets/nhnnguynngc/ai-city-challenge-track2-p1?select=videos).

Public Kaggle metadata reports version 1, last updated April 8, 2024, **41,794,737,305 bytes** (~41.8 GB decimal), licence label MIT and an empty description. All 41 file-list pages were inspected: **810 MP4 files only**, 539 under `videos/train`, 271 under `videos/val`; no JSON/TXT annotation files were listed. Only metadata was fetched; no source videos, archive, model or annotation files were downloaded. A local file-name/size inventory is at the workspace `work/dataset-check/ai-city-track2-p1-files.json`.

The exact example directory/video names match the official [WTS dataset structure](https://github.com/woven-visionai/wts-dataset#video-data-format-and-structure), including `20230707_12_SN17_T1` with overhead and vehicle views. The 810-video count also matches the [2024 AI City Track 2 description](https://www.aicitychallenge.org/2024-data-and-evaluation/). This supports identifying the upload as a copy of that WTS train/validation video collection; original-file hashes have not been compared. **Do not confuse it with the 2018 Track 2 crash/stalled-vehicle anomaly challenge.** The 2024 task is traffic-safety description/captioning, especially staged pedestrian/vehicle incidents and normal scenarios.

## Usefulness for RoadWatch

Useful candidate footage for pedestrian/vehicle detection, tracking and reviewing traffic interactions or staged pedestrian incidents. Prefer **overhead_view** for the fixed-camera movement rules. **vehicle_view** is an ego/moving-camera view and does not meet those rules' assumptions. Normal scenarios are available under `normal_trimmed`, but a folder name does not replace reviewing the entire video for each class.

It is not a ready-made dataset covering our accident, fight, fall, mugging, zone intrusion, stalled vehicle, wrong-way and crowd-crush categories. No wrong-way, stalled or stampede label set was verified in this upload. Do not train a multi-class detector by assigning every traffic video the label accident, or derive accident ground truth solely from an avoidance/recognition phase number. Official captions and target boxes need an explicitly reviewed conversion to the desired detection labels/time intervals. Some official boxes are automatically tracked and some views lack boxes.

## Small first subset

1. Obtain matching official **caption and box annotations** through the [WTS authors' instructions](https://github.com/woven-visionai/wts-dataset#dataset-download). The [original WTS terms](https://woven-visionai.github.io/wts-dataset-homepage/) allow academic research, require Woven by Toyota attribution for academic demonstrations and prohibit redistribution/commercial use. The mirror's MIT metadata does not override those terms. No access/acceptance form has been submitted on the user's behalf.
2. An eight-video overhead pilot is now selected, about 569 MB total, four train and four validation inputs. These are proposed review candidates, not verified positive/negative examples. Inspect duration, file integrity and the whole content before adding known labels; replace selections that lack eligible positive/negative windows.
3. Preserve the supplied train/validation separation. Group **every view, crop or re-encode of the same scenario** in the same split; near-identical multi-view footage is not an independent test case. Do not call validation footage a held-out test until teammate-model training overlap is checked.
4. Register reviewed clips in the existing evaluation manifest with source group, SHA-256, reviewer and separate accident/fight labels (unknown where unreviewed). Current evaluation measures clip-level candidate presence and rejects videos longer than 300s; long clips or timestamped incident scoring need an explicit interval-aware adapter, not silent truncation.
5. Obtain separate representative positives/negatives for the highway and crowd rules. Keep raw offline source inputs apart from coordinate-only saved evidence. Run a frozen model/policy on independent scenes before reporting accuracy.

This is a data source, not a pretrained anomaly model. We still need the teammate's weights, preprocessing, class mapping, training split and evaluation evidence to assess their reported 80% result.

The separate [CNN–LSTM pilot](training-pilot.md) now supports explicitly reviewed training windows and original-recording groups, including grouping normal trims across cameras by recording timestamp. It passed generated-input software checks on the GPU. The official caption download returned 401 Unauthorized during the October 8 check; the authors' access form is linked in the pilot instructions. No WTS source videos or annotations have been downloaded, and no new real anomaly model has been trained.
