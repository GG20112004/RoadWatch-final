# Next step: review the new evaluation videos

Three videos are now in the Evaluation dropdown:

| Video ID | What to review |
| --- | --- |
| traffic-review-01 | First public vehicle-traffic example |
| traffic-review-02 | Second public vehicle-traffic example |
| fight-demo-review | Existing upstream demo, approximately 4 minutes 22 seconds |

The two traffic examples are from [Roboflow's official Supervision asset catalog](https://github.com/roboflow/supervision/blob/09e0b532bbcb0fa94b025e80572250fe2684dcb2/src/supervision/assets/list.py). Their sizes and publisher catalog MD5 checksums were checked; local SHA-256 fingerprints are saved. The [fight demo](https://github.com/NgMQuang/Lightweight-YOLO-based-real-time-violence-detection-on-CPU/blob/430228c3507d3d5f3c63bfeaa3e10861e9663f37/ViolenceDetector/demo.mp4) is copied from the already downloaded repository and verified against its pinned SHA-256. No new packages are needed.

All three start with unknown accident and fight labels. These are development review examples; neither a file name nor the model output establishes a label. Watch the full video, including all scenes in a compilation. Label each incident type independently; leave ambiguous types unknown. Pretrained training overlap is unknown. One upstream demo and two traffic scenes cannot establish reliable road performance or a 90% accuracy claim.

1. Refresh the dashboard and open **Evaluation**.
2. Select **traffic-review-01**, tick **Show original evaluation video for label review**, and watch the entire video.
3. Set **Accident ground-truth label** and **Fight ground-truth label** independently. Enter your reviewer name, tick the whole-video confirmation, and click **Save evaluation labels**.
4. Repeat for **traffic-review-02** and **fight-demo-review**.
5. Stop active cameras, then run this in the VS Code terminal at the road-surveillance root:

```powershell
.\scripts\run_evaluation.ps1
```

The offline evaluator now accepts full videos up to five minutes, allowing the complete upstream demo to be scored without inventing labels for a cropped excerpt. Existing thresholds and the two-sample confirmation policy are unchanged. Labels, old incident records and emergency simulations are preserved. Changing the evaluation manifest correctly hides old metrics until the evaluation is rerun.

If copying the project to another location, prepare these videos with:

```powershell
.\scripts\prepare_review_videos.ps1
```

Repeated preparation preserves saved reviews and split choices and refuses to replace changed files. Details are in evaluation-review-provenance.json. Code license declarations do not establish separate rights to embedded footage; the project uses these inputs for local review and does not redistribute them. Original source videos are existing offline inputs, not recorded camera frames or blockchain evidence.

After review, compare missed accidents, false alerts on traffic and fight recall. Keep model selection on development data, freeze the model and thresholds, then prepare distinct test footage. Restricted-zone edge cases and fall validation remain separate evaluation tasks; mugging remains a manual review category.

All 72 Python tests passed after these preparation, duration-bound and dashboard changes. They establish integration behavior, not model accuracy.
