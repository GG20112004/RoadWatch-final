"""Read-only, explicitly offline evidence/review/alarm results for fall rules."""
import json
import pandas as pd
import streamlit as st

from shared.evaluation import ROOT
from shared.incidents import sha256_file

DIRECTORY = ROOT/'storage/integration/fall-workflow'
OUTPUT = DIRECTORY/'latest.json'


def verified_asset(relative, digest, directory=ROOT):
    asset = (ROOT/relative).resolve()
    if not asset.is_relative_to(directory.resolve()) or sha256_file(asset) != digest:
        raise ValueError('Fall workflow asset changed or escaped its allowed directory.')
    return asset


def render_fall_workflow():
    with st.expander('Fall workflow — offline evidence, review and alarm check',
                     key='fall_workflow_expander', on_change='rerun') as panel:
        if not panel.open:
            st.caption('Expand to verify the saved test artifacts and view the workflow results.')
            return
        if not OUTPUT.is_file():
            st.info('No isolated cached-pose fall workflow result is saved yet.')
            st.code('.\\scripts\\run_fall_workflow_check.ps1',language='powershell')
            return
        try:
            result=json.loads(OUTPUT.read_text(encoding='utf-8'))
            run_root=(ROOT/result['run_root']).resolve()
            if not run_root.is_relative_to(DIRECTORY.resolve()):
                raise ValueError('Fall results must remain in the isolated test directory.')
            for name,digest in result['dependency_sha256'].items():
                verified_asset(name,digest)
            for name,digest in result['artifact_sha256'].items():
                verified_asset(name,digest,run_root)
            if (not result['rule_decisions_reproduced'] or any(result[name] for name in (
                    'model_inference_performed','training_performed','checkpoint_modified',
                    'live_settings_modified','camera_started','production_database_modified',
                    'source_frames_saved','speakers_played','blockchain_recorded'))
                    or result['external_alerts']!='disabled'):
                raise ValueError('Expected isolated cached-pose workflow scope differs.')
            st.info('Cached numeric poses → offline torso rule → isolated candidate/evidence → automated test review → mocked-audio alarm check. No new inference or live rule change.')
            a,b,c=st.columns(3)
            a.metric('Offline test candidates',result['saved_test_candidates'])
            b.metric('Evidence hashes verified',sum(item['hash_verified'] for item in result['evidence_checks']))
            c.metric('Automated test reviews',result['acknowledged_test_events'])
            rows=[]
            for row in result['rows']:
                alarm=row['alarm_logic']
                rows.append({'Research sequence':row['id'],'Sampling':row['policy'],
                    'Publisher fall reference':row['fall_reference'],
                    'Rule confirmations (s)':', '.join(f'{t:.3f}' for t in row['candidate_times']) or 'None',
                    'Alarm-code first trigger (s)':alarm['first_trigger_source_seconds'],
                    'Alarm before confirmation':not alarm['no_early_alarm'],
                    'Latch until manual Silence':alarm['stopped_only_after_manual_silence']})
            st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
            st.warning('These are two rates of the same detected research fall, not two independent detected incidents. The other publisher fall remains missed; a quiet alarm on that miss does not establish safety.')
            st.caption(f"{result['numeric_samples_replayed']} saved numeric samples replayed; no source frames decoded in this check. "
                       'The actual alarm JavaScript executes with a mocked audio device. Physical speakers, browser autoplay and live timing are not tested.')
            st.caption('Positive packets trigger once, persist across a six-hour simulated clock jump, stop on manual Silence and suppress repeated packets. The six source/rate replays without rule candidates have no alarm.')
            for event in result['events']:
                if event['incident_type']!='Possible fall' or event['mode']!='offline video replay':
                    raise ValueError('Unexpected fall event category or provenance.')
                evidence=(run_root/event['evidence']['path']).resolve()
                if not evidence.is_relative_to(run_root):
                    raise ValueError('Evidence escapes its isolated run.')
                st.write(f"**Possible fall · {event['scene_config']['sampling_policy']} · confirmation {event['end_seconds']:.3f}s**")
                st.image(str(evidence),caption='One tracked-person box on a blank canvas at confirmation; no source pixels or pre/post movement.')
                st.code(event['evidence']['sha256'],language=None)
            st.caption('Evidence palette and hashes verify, altered copies fail, repeated confirmations and test reviews do not duplicate records. Binary rule score 1.0 means gates satisfied, not 100% accuracy. Automated review does not confirm incident truth. No real emergency request or blockchain record was made.')
            st.code('.\\scripts\\run_fall_workflow_check.ps1',language='powershell')
        except (ValueError,OSError,KeyError,TypeError) as error:
            st.warning(f'Fall workflow results are hidden because source, model, code, evidence or test-database fingerprints differ: {error}')
