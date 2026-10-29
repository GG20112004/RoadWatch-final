# RoadWatch demo pack

Prepared 21 October 2026. These are development clips for a live demonstration, not an accuracy test. No frozen test was used or scored to build this pack.

## Rule for including a clip

A category is included only if, in the replay with the current models and settings, the **incident clip raises an alarm in the right category** and the **normal clip stays quiet**. Every file here was then replayed again in full, as the exact file in this folder, and gave the alarm times below (`verification.json`).

With the **original 21 October pipeline**, only **2 of the 8 categories** passed: accident and wrong-way. Its failed categories remain recorded under "Do not use". The separate **22 October opt-in demo pack** at the end adds four qualifying pairs using Gowri's specified fight model and new rules. It does not change the original pipeline or its verification.

## What is in the pack

| File | Expect | Alarm fires at (video time) |
|---|---|---|
| `accident/accident_INCIDENT_t-bone.mp4` (6.0 s) | Alarm: **Suspected accident** | **1.28 s** |
| `accident/accident_NORMAL_traffic.mp4` (21.5 s) | No alarm | none |
| `wrong_way/wrong_way_INCIDENT_roundabout.mp4` (18.8 s) | Alarm: **wrong way candidate** | **13.5 s** on the player (15.73 s on the original camera clock) |
| `wrong_way/wrong_way_NORMAL_traffic.mp4` (42.5 s) | No alarm | none |

All four are the original source files, copied byte for byte (no re-encoding). Their SHA-256 fingerprints match the street library's recorded sources.

- The accident alarm comes from the existing accident model (score ≥ 0.60 on two samples in a row). The car collision happens at about 1 s.
- The wrong-way alarm needs the lane and direction set up (below). The dark car on the roundabout moves against the expected direction and is confirmed at frame 135, which is **13.5 s on the video player**. The replay report says 15.73 s because it uses the original camera's clock, which runs slower than the 10 fps file.
- The wrong-way incident file is 10 frames per second. Its companion `ota-roundabout-wrong-way-01-timestamps.json` holds the original camera clock; the dashboard replay uses it automatically, and Demo mode converts alarm times back to the player position.

### Experimental extra (not a validated detector)

| File | What it shows |
|---|---|
| `EXPERIMENTAL_possible_weapon/EXPERIMENTAL_handgun_shop_robbery.avi` (7.6 s) | Shop robbery; the robber points a handgun at the cashier from about 6.3 s |

**EXPERIMENTAL — never raises an alarm.** The "possible weapon" option only draws boxes. In the replay its two-in-a-row box candidates appear at **1.2 s** (near the robber's hand, unclear), **4.2 s** (a false box on items on the counter) and **6.9 s** (the handgun, correct). On validation it finds only about 4 in 10 weapons (precision 78%, recall 38%), and it boxed store fixtures in the other two example videos. Present it as an experiment, not as a feature. It is not available through the live camera path.

## Do not use (failed the rule in the 21 October replay)

| Category | Library clip | Why it is excluded |
|---|---|---|
| Fight | street-fight-incident / normal | Incident missed: peak fight score 0.79, alarm needs above 0.80 |
| Fall | street-fall-incident / normal | No fall alarm. Both clips raise **Suspected accident** false alarms (incident at 10.5, 14.9, 17.4, 18.7 s; normal at 14.6 and 19.0 s) |
| Stopped vehicle | street-stopped_vehicle-incident / normal | Incident missed: the stationary timer never completes |
| Crowd | street-crowd_risk-incident / normal | No alarm on either; the crowd index is an uncalibrated experiment, not stampede detection |
| Restricted zone | street-restricted_zone-incident / normal | No alarm: no restricted area is configured by default, and drawing one around a known intruder only demonstrates the rule, not detection |
| Mugging | street-mugging-incident / normal | No alarm; there is no mugging classifier |

Also avoid the library's **re-encoded viewing copies** (`data/road_demo/clips/...`) of the wrong-way clip when feeding a camera. Detection on that 30 fps copy does not confirm the wrong-way car.

## Running the demo

### Option A: Demo mode (simplest; plays the clip and shows the expected alarm time)

Open the dashboard, choose the **Demo mode** tab and pick a clip. Click **Sound on** first (browsers block audio until a click; **Test sound** checks the speakers), then press play. When the video reaches a recorded alarm time, a red banner names the alarm and a siren sounds until you click **Silence alarm**. The chart under the video shows the recorded scores over the last 30 s with dashed thresholds and alarm markers (**Show chart** hides it). No detector runs in this mode: the alarm replays the saved, hash-verified result, and no alert record is created.

### Option B: dashboard replay with live detection (matches the times above)

1. Start the dashboard: `.\scripts\run_dashboard.ps1` and open http://localhost:8501.
2. Go to **Details → Guided live check → Road / street video pairs**.
3. Choose **Road accident** or **Wrong-way**, then **Incident** or **Normal comparison**.
4. Enable alarm sound once, then click **Start road video detection**. Lane and direction for the wrong-way clip are filled in automatically, and detection runs on these original files.

### Option C: OBS Virtual Camera (live camera path)

This feeds the clips as if they came from a webcam. The live path samples frames as they arrive in real time, so **alarm times can differ from the table**. This route has not been tested with these clips.

1. Install OBS Studio (30 or later) and open it.
2. In **Sources**, click **+ → Media Source**. Choose a demo file. Tick **Loop** if you want it to repeat, and untick **Restart playback when source becomes active** only if you want it to continue from where it stopped.
3. Right-click the source → **Transform → Fit to screen**. Settings → Video: base and output resolution 1280×720, 25 or 30 FPS.
4. Click **Start Virtual Camera** (Controls panel, bottom right).
5. In the RoadWatch dashboard, open **Live monitor → Add another camera**. Source type: **USB / laptop webcam**. Webcam index: OBS Virtual Camera is usually **1** if the laptop has a built-in camera (try 2 if 1 shows the laptop camera).
6. For the wrong-way clip, open the camera's **Highway and crowd monitoring** panel and set: fixed camera on, **Enable wrong-way monitoring** on, lane left/right **0.38–0.60**, lane top/bottom **0.42–0.56**, expected direction **Right**, opposite movement **0.06**. Save before playing the clip.
7. Click **Start camera**, then start playback in OBS. Show the normal clip first, then the incident clip.
8. Stop the camera before switching to the dashboard replay; the two cannot run together.

## Honest framing for the audience

- These clips were used during development. They show the workflow, not accuracy.
- The live alarms come from third-party accident and fight models and rule-based checks. On held-out tests, the best trained fight model reaches F1 93% (recall 87%), and the accident model 80–81%. See `docs/roadwatch-results.html`.
- Alarms are candidates for a person to review. Emergency services are not connected.

## 22 October: separate own-model and rule-demo pack

`RULES_DEMOS.json` is the new manifest. `verification.json` above remains the original pipeline's record. All eight new MP4s are byte-identical copies of their development sources. Exact numeric trace paths are listed in the manifest. Original packaged-file checks are under `work/demo_rules/pack_verification/`; the **replacement crowd pair's fresh checks** are under `work/demo_rules/clip_refresh/fresh-crowd-verification.json`. These are development demonstrations, not independent tests or new accuracy measurements.

| Separate demo pair directory | First incident alarm, **player seconds** | Normal comparison | What it demonstrates |
|---|---:|---|---|
| `OWN_MODEL_fight/` | **12.5 s** | Quiet | Gowri's R(2+1)D-18 candidate run `20261020T090129666898Z`, unchanged **0.50**, two consecutive high samples |
| `RULES_restricted_zone/` | **29.8 s** | Quiet | Person footpoint stays inside an explicit virtual polygon for 1 s |
| `RULES_fall/` | **17.2 s** | Quiet | Reliable upright pose, hip drop, then sustained horizontal torso |
| `RULES_crowd_risk/` | **11.6 s**, again **36.0 s** | Quiet for full **35 s** | Dense **MOT20-04** square movement vs calmer **MOT17-04** street; unchanged crowd-motion proxy |

Each directory contains `incident.mp4` and `normal.mp4`. Zone alarms recur at 32.6, 34.8, 37.4, 38.4, 40.8 and 49.8 s as additional tracks qualify. Every rule must display **"rule-based, demo-tuned, not measured"**. Rule indices are 0–100 progression/condition indices, **not percentages of incident probability**. The fight output is an uncalibrated model score.

The virtual polygon uses normalised points `(0.30,0.40), (0.65,0.40), (0.65,0.95), (0.30,0.95)`. It is a declared demo boundary, not evidence that this location is actually restricted. A TUD crossing control also alarms when people enter that polygon; permission is unknown. The replacement crowd footage shows a dense public square, **not a labelled stampede or verified panic/surge**. The file called `incident.mp4` demonstrates that the existing proxy raises a candidate during crowd movement; it does not establish that an incident occurred. The fall footage is staged outdoors. Other pairs, including fight, can share original recordings between incident and normal intervals; none of these chosen demonstrations is an independent accuracy evaluation.

Two extra predeclared development clips were checked for each method in the first pack. Both original extra controls stayed quiet for fight, fall and crowd over the checked intervals. The subsequent crowd search inspected **14 full existing sequences**; several ordinary pedestrian recordings also alarm, including the **full** MOT17-08 at14.6/15.4 s (its earlier12 s probe was quiet), MOT17-09 and PETS09. These limitations are retained in `work/demo_rules/clip_refresh/crowd-candidates.json`. Selection of a working pair does not establish general accuracy. Zone's TUD response and the stopped-vehicle control alarm remain in the manifest/worklog. No frozen test was scored.

Crowd source attribution: MOTChallenge, **MOT20-04** (83.2 s) and **MOT17-04-DPM** (35.0 s), [MOT20](https://motchallenge.net/data/MOT20/) / [MOT17](https://motchallenge.net/data/MOT17/), declared **CC BY-NC-SA3.0** with original-source conditions. Source licence pages/receipts remain in the corresponding `data/external/mot*_street_pedestrians/` folders. Neither selected file matched a frozen source by SHA/perceptual screen. The normal has a same-camera similarity to the existing, non-frozen MOT17-03 recording; this is documented, not treated as independent test evidence. Previous crowd files are backed up under `work/demo_rules/clip_refresh/before/`.

**Street handgun search:** no qualifying replacement verified. One downloaded outdoor-eatery candidate was deduplicated but withheld because a road/street and handgun visibility were not adequately established; other candidates failed scene or licence checks. No shop, bodycam, generated scene or courtyard was substituted. See `work/demo_rules/clip_refresh/WEAPON_STREET_SEARCH.md`. The original experimental shop example above stays unchanged and is not a street demo.

**Failed new demos, excluded from this pack:** stopped vehicle misses the low-resolution highway target and alarms at 8.0 s on another normal traffic control. The weak approach/close-motion/flee mugging heuristic misses the bag-snatch clip, even with 1280px inference. Neither has a qualifying pair; neither should be shown as working. The retained implementation and diagnostics are for further development only.

### Running this separate pack

From the project root using the existing GPU Python environment:

```powershell
python -m edge.rules_runner --case fight-incident
python -m edge.rules_runner --case restricted_zone-incident
python -m edge.rules_runner --case fall-incident
python -m edge.rules_runner --case crowd_risk-incident
```

These commands verify the packaged file/code/trace fingerprints and return **saved detector results**. Replace `incident` with `normal` to check the saved quiet comparison. Add `--recompute` to explicitly run the pinned model/rule on that demo file again. Use the project's configured interpreter if `python` points to another environment. Reports are written only under `work/demo_rules/replays/`; no database, live policy or emergency request is changed.

**In the dashboard (22 October):** these four pairs are listed in **Demo mode** next to accident and wrong-way, with the same banner, latched siren and chart on the player clock. Simply selecting these files in the older guided pipeline does not activate the new rules.
