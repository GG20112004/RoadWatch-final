# Expanded road monitoring scope — October 3, 2026

October 6 update: [project-status.md](project-status.md) adds teammate-model verification/integration and possible crowd-crush/stampede risk alerts to the remaining work. Crowd analysis is planned, not implemented; current people counts do not establish stampede risk.

The requested scope now includes restricted zones, mugging, falls, incident-dependent police/ambulance alerts, multiple people/vehicles and a distinction between box overlap and accidents. Implementation and detection validation remain separate.

| Feature | Implemented behavior | Remaining work |
| --- | --- | --- |
| Vehicle accidents | Existing accident model and two-sample confirmation; better DETR candidate tested separately | Balanced road/accident footage, independent testing and collision timing/localization checks |
| Physical fights | Existing temporal classifier with separate camera histories | Labelled positive/negative footage; a fight does not establish road-rage motive |
| Restricted zone | Saved rectangular zone/classes per camera; two consecutive tracked bottom-center observations inside create a candidate | Border jitter, entry/non-entry, occlusion and permitted-object evaluation |
| Falls | Separate optional pose rule, disabled by default | Labelled falls/non-falls and held-out evaluation; no validated fall classifier yet |
| Mugging | Explicit manual review label, recorded separately from detector output; police routing | Suitable mugging/normal-interaction data, compatible temporal model and evaluation |
| Object tracking | Person/bicycle/car/motorcycle/bus/truck detector; per-camera, class-separated ByteTrack states | Identity-switch/occlusion measurements, distant objects, real multi-stream performance |
| Alerts | Automatic local recommendations and reviewed police/ambulance simulation requests | Actual notifications need a chosen channel and owned test destination; real dispatch is unconnected |

## Camera controls

Stop the old dashboard terminal with Ctrl+C and restart from road-surveillance:

```powershell
.\scripts\run_dashboard.ps1
```

No camera opens automatically. While stopped, expand Restricted zone and fall checks — Laptop camera. Enable zone monitoring, set Zone left / right and Zone top / bottom, choose restricted classes, Save scene rules, then Start camera. Coordinates are image fractions: 0 is left/top, 1 is right/bottom. The saved zone is purple; object labels show class and camera-session track ID. Settings persist locally. Camera restart creates a new tracking session.

The zone rule measures presence, including a track first observed inside. It does not prove a boundary crossing, lack of authorisation or actual road coordinates. Missing observations/gaps cannot provide confirmation. Two observed outside samples re-arm that track. ID changes can cause repeated candidates; IDs are not verified identities.

Object scores are separate from incident scores. Counts describe tracked detections, not a census or participants in an incident. Person/vehicle association runs in separate class streams. Overlap pairs are context only and never directly create an accident alert. The accident model can still make mistakes; two high scores do not prove impact or injury. Tracked IDs/classes during incident samples are saved for review without implying involvement.

Evidence remains coordinate-only on a blank background. Source images are not recorded. Rule evidence contains one confirmation observation, not a motion clip or pre/post recording. Rule status is shown as Satisfied, not 100% confidence.

## Experimental falls

The vehicle-accident checkpoint has no fall class. Opt-in checks use a separate YOLOv8n-pose model. A person track needs at least eight visible body joints and reliable shoulders/hips. A recent upright observation, hip drop of at least 0.35 of the previous box height within 1.5 seconds and torso angle above 60 degrees from vertical in two usable observations generate Possible fall. Angle calculation includes image aspect ratio. Missing/poor poses and sampling gaps clear prior upright evidence.

These are prototype image-space thresholds. Sitting, crouching, camera motion, occlusion, track switches and unsampled falls can defeat them. Already-lying people lack the required upright transition. No fall accuracy, injury or medical severity is inferred. Evaluate existing labelled videos; no webcam fall needs to be staged.

The earlier official local pose checkpoint was copied without modifying the hospital project. Generic weights were downloaded from the pinned Ultralytics repository and verified by size/SHA-256. See scene-model-provenance.json and the [official tracking documentation](https://docs.ultralytics.com/modes/track/). The installed Ultralytics version was retained.

## Police and ambulance routing

Emergency simulation automatically lists suggested destinations for new candidates. Acknowledgement is required before creating a request.

| Category | Suggested destinations |
| --- | --- |
| Suspected accident | Ambulance and police |
| Possible fall | Ambulance |
| Suspected fight | Police |
| Suspected restricted-zone intrusion | Police |
| Reviewer suspects mugging | Police |

Also request medical assistance adds ambulance to police-oriented categories. This records a reviewer's simulation choice, not detected injury. Select Service for this simulated alert and create each destination separately when both are needed. One request per incident/service is allowed; police and ambulance have independent queued → accepted → completed timelines. Existing ambulance records, IDs and history are preserved. Duplicate creation preserves the original payload.

Reviewed incident category may override routing only with explicit manual confirmation. The original detector category/score/evidence remain intact, and the request stores the review category separately. Reviewer suspects mugging is not a model prediction. No emergency service is contacted; actor names and camera landmarks remain self-reported.

## Actual inference checks

Run `.\scripts\run_scene_check.ps1` to use existing offline videos with an isolated temporary incident/request store. It does not open a webcam, modify production incidents or contact anyone. Its full-image restricted zone is an artificial integration fixture, not an actual restricted road area.

Thirty walking samples produced up to 16 concurrent person tracks, one vehicle and 116 pose-person observations. Thirty rear-end CCTV samples produced up to 18 concurrent vehicle tracks and two people. This demonstrates inference, not counting/identity accuracy. An earlier probe of the head-on opening segment produced zero tracked vehicles; that failure remains in the fixture-selection notes. Distant/small objects remain a limitation. Repeated IDs do not establish correct identity continuity.

The artificial zones created 59 temporary police simulations and no ambulance simulation. No real fall was staged or validated. Results are saved in storage/scene_pipeline_check.json. Tests cover gaps/missing samples, re-entry, real ByteTrack camera/class isolation, overlap rejection as a trigger, fall prerequisites, evidence hashing, independent service requests, old record compatibility and actual dashboard forms.

All 68 Python tests passed after these changes. The scene check also passed after clearing retained predictor datasets between calls. These checks establish integration and persistence behavior, not field accuracy.

## Mugging model research

The [Nikeytas VideoMAE crime model](https://huggingface.co/Nikeytas/videomae-crime-detector-production-v1), revision 1df9b5c2e097829d8ef0c2c92677663f7b11c7f1, has binary violent/non-violent output. Reported robbery training examples do not give it a robbery-specific output. It was not downloaded or integrated as a mugging detector. A compatible checkpoint, explicit class semantics and reviewed examples are needed.

Balanced accident/normal-road testing and known fight examples remain next priorities. Reliable falls and automatic mugging each add their own model/data/evaluation work; the earlier completion estimate does not apply unchanged to this expanded scope.
