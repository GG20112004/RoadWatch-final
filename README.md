# RoadWatch

**An AI system that watches street camera footage and flags things that look wrong, then keeps a tamper-evident record of what it found.**

RoadWatch was my final-year major project at BMSIT (Dept. of AIML). The idea is simple: a person can't watch a dozen cameras at once, but a computer can raise a hand when something unusual happens, like a fight, a crash, someone falling, or a car driving the wrong way, and a human then reviews the alert.

It runs locally on a laptop with a Streamlit dashboard. Nothing is sent to the cloud.

## What it detects

| Anomaly | How it's detected |
|---|---|
| Fight | A video model (R(2+1)D-18) scores short clips for violent motion |
| Accident | The same kind of video model, plus a vehicle-overlap check to cut false alarms |
| Fall | Body pose (YOLOv8-Pose) with rules on posture over several frames |
| Wrong-way vehicle | Tracked vehicle direction compared with the lane direction |
| Restricted zone | A tracked person standing inside a drawn zone |
| Crowd build-up / stampede risk | People count and density from tracking |
| Stopped vehicle | A tracked vehicle that stays still too long |
| Weapon (experimental) | A small YOLOv8 detector that draws a box on a possible handgun or knife; never raises an alarm on its own |

## How it works

1. **Detect:** YOLOv8 finds people and vehicles in each frame.
2. **Track:** ByteTrack gives every object an ID, so the system knows *the same car* is moving the wrong way, not just that a car exists.
3. **Decide:** trained video models score fights and accidents; hand-written rules handle falls, zones, direction and crowding.
4. **Gate:** an alert gate stops a single noisy frame from firing an alert.
5. **Record:** alerts go into a local SQLite database. Evidence files and the access log are fingerprinted with SHA-256, and the fingerprints are anchored on a local Hardhat test blockchain, so tampering with a file later shows up as a mismatch.

## Results (measured, not estimated)

Each test set was frozen, kept away from training and tuning, and scored once per candidate model.

| Task | Test set | Clips | Precision | Recall | F1 |
|---|---|---|---|---|---|
| Fight | Street fights | 59 | 1.00 | 0.87 | **0.93** |
| Accident (traffic cameras) | Traffic test | 187 | 0.73 | 0.88 | **0.80** |
| Accident (street) | Street test | 134 | 0.90 | 0.74 | **0.81** |

Things I want to be upfront about:

- Fight detection is strong on precision but misses some fights (recall 0.87), so it falls just short of my 90% target.
- Accident detection is weaker. The traffic-camera test produces false alarms, and the street test misses some crashes.
- The weapon detector is experimental: precision 0.78, recall 0.38 on validation, with no held-out test.
- Fall, zone, wrong-way and crowd checks are only rule-based prototypes tried on a few clips. They show the logic works, but I have **not** measured their accuracy, so I don't quote any.
- The blockchain is a local test network. It demonstrates tamper-evident logging, not a production ledger.

## Tech stack

Python · PyTorch · YOLOv8 (Ultralytics) · ByteTrack · OpenCV · R(2+1)D-18 (torchvision) · Streamlit · SQLite · PBKDF2 password hashing · Solidity · Hardhat

Trained on an RTX 5070 laptop GPU using public datasets (UCF crime videos, a traffic accident dataset, URFD for falls, MOT benchmarks, and Open Images / Wikimedia Commons for weapon images).

## Running it

You need Python (with the project's virtual environment) and Node.js for the blockchain part. From the project folder, open two PowerShell windows.

Window 1, the local blockchain (leave it running):

```powershell
.\scripts\run_blockchain_node.ps1
```

Window 2, the dashboard:

```powershell
.\scripts\run_dashboard.ps1
```

Open http://localhost:8502, sign in, and use **Demo mode** to replay recorded clips. In the ledger section, click **Initialize local evidence ledger** once per blockchain session (the test chain resets whenever the node restarts).

## What I learned

- Keeping a test set honest is harder than training the model: splitting by recording source and checking for near-duplicate frames changed my numbers more than any model tweak did.
- Tracking is what turns "there is a car" into "this car is going the wrong way".
- Reporting where it doesn't work is more useful than a single big accuracy number.

## Limitations and next steps

- More labelled footage from varied cameras, especially for the rule-based checks.
- A properly held-out test for the weapon detector, with real-versus-toy examples.
- Replacing the third-party accident and fight models used for live alerts with the offline models trained here.
