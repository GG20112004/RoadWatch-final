# Camera landmarks and ambulance simulation

October 3 expansion: separate police/ambulance requests, automatic local recommendations and manual review categories are now supported. Existing ambulance records are preserved. The accident-only description below records the earlier slice; see [expanded-scope.md](expanded-scope.md) for current routing and controls.

This slice is a local SQLite workflow. No phone, SMS, hospital, ambulance-booking or dispatch service is connected. A simulated request's queued, accepted and completed states describe test actions only. They do not mean an actual responder was contacted, arrived or treated anyone. Reviewer, dispatcher and crew names are self-reported; this demo has no authenticated roles.

## Quick terminal check

Stop the dashboard with Ctrl+C and run:

```powershell
.\scripts\run_simulated_response.ps1
```

The check copies one existing offline accident candidate into a temporary database. It verifies that review is required, creates a request with Demo Road Junction as its test location, ignores a duplicate creation attempt, then simulates acceptance and completion. Its temporary store is removed after the check. It reads the real database in read-only mode and writes only a labelled summary to storage/simulated_response_check.json. Expected fields include created_once=true, duplicate_prevented=true, state=completed, external_contacted=false and production_database_modified=false.

## Camera location

Restart `.\scripts\run_dashboard.ps1`. On Cameras, expand Camera location — Laptop camera while that camera is stopped. Enter a landmark such as Demo Road Junction and select Save camera location. Coordinates are optional: either supply both latitude and longitude or leave both blank. Values must be finite and within geographic ranges. No geocoding or map-service request is made.

The location is saved locally in camera_locations, keyed by camera name. It survives a dashboard restart; stream URLs remain session-only. Check the landmark when reusing a camera name for a different source. Start the camera after configuring it. New incident records copy the location at the start of their camera session. The camera must be stopped to change it, and existing records retain their historical location. User-configured camera coordinates are not verified incident or vehicle coordinates.

## Dashboard simulation

On Incident queue, select a Suspected accident and acknowledge its review. This acknowledges inspection; it does not establish that an accident or injury occurred. The ambulance simulation form then becomes available. A configured live-camera landmark is used automatically. If the old record has no location, enter a Simulation location / landmark; this labels the local test request without rewriting the incident location. Fight candidates currently support review only in this workflow.

Select Create simulated ambulance request. The request appears on Emergency simulation in queued state. Enter a name for the simulation step and select Simulate acceptance; then enter a name and select Simulate completion. The local timeline records each step's actor and UTC receipt time. Changes survive refresh and restart. These timestamps do not establish emergency-service response times.

One simulated request is allowed per candidate. Repeated creation preserves the original request ID, name, location and creation time. State changes must proceed queued → accepted → completed; repeated transitions do not duplicate timeline entries, and backward or skipped transitions are rejected. These are human-operated simulation controls, not automatic ambulance calling. Automatic real dispatch and externally verified identities remain outside this prototype.

## Verification

34 automated tests passed, including landmark validation and persistence, rejecting location edits while a camera is active, preserving recorded location snapshots, requiring review and a location, accident-only routing, immutable duplicate requests, transition order and persisted actor history. Actual Streamlit forms were exercised through request creation, acceptance, completion and app restart using a temporary database. The terminal demonstration also completed the full timeline without changing the real queue or contacting any service.
