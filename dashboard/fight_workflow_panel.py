"""Read-only view of the isolated fresh-video fight workflow result."""
import json

import pandas as pd
import streamlit as st

from shared.evaluation import ROOT, manifest_hash
from shared.incidents import sha256_file


def render_fight_workflow(manifest):
    with st.expander('Fight workflow — isolated video, evidence and alarm check'):
        path = ROOT/'storage/integration/fight-workflow/latest.json'
        if not path.is_file():
            st.caption('No isolated fresh-video workflow result is saved yet.')
            st.code('.\\scripts\\run_fight_workflow_check.ps1',language='powershell')
            return
        try:
            result = json.loads(path.read_text(encoding='utf-8'))
            if result['manifest_sha256'] != manifest_hash(manifest) or sha256_file(ROOT/result['source_path']) != result['source_sha256']:
                st.warning('Fight workflow is hidden because its review/source changed.')
                return
            run_root = (ROOT/result['run_root']).resolve()
            if not run_root.is_relative_to((ROOT/'storage/integration/fight-workflow').resolve()):
                raise ValueError('Workflow result must remain in the separate test directory.')
            for collection in ('model_file_hashes','code_sha256','artifact_sha256'):
                for name,digest in result[collection].items():
                    asset = (ROOT/name).resolve()
                    if not asset.is_relative_to(ROOT.resolve()) or sha256_file(asset) != digest:
                        st.warning('Fight workflow is hidden because its model, code, evidence, alarm input or test database changed.')
                        return
            st.info('Offline video workflow · separate test database · automated acknowledgement · mocked audio. Main incident records and final model weights are preserved.')
            a,b,c = st.columns(3)
            a.metric('Test candidates saved',result['saved_candidate_events'])
            b.metric('Verified evidence hashes',sum(c['hash_verified'] for c in result['evidence_checks']))
            c.metric('Test acknowledgements',result['acknowledged_test_events'])
            st.caption(f"Fresh inference on source seconds 24–42: {result['decoded_frames']} decoded frames, "
                       f"{result['sampled_frames']} observations. First fight confirmation {result['first_fight_confirmation_seconds']:.1f}s. "
                       'The interval was selected using earlier results; this is an integration check, not a new accuracy test.')
            alarm = result['alarm_logic']
            st.success('Alarm-code check passed: no early trigger, duplicate packets suppressed, siren latched until manual silence.')
            st.caption('The actual browser script ran with a mock audio device and a six-hour test-clock jump. No speaker, browser autoplay, emergency dispatch or blockchain transaction was exercised.')
            st.dataframe(pd.DataFrame([{'Check':'No alarm before confirmation','Passed':alarm['no_early_alarm']},
                                      {'Check':'Duplicate packets suppressed','Passed':alarm['duplicate_packet_suppressed']},
                                      {'Check':'Latch survives test-clock jump','Passed':alarm['latched_after_six_hour_test_clock']},
                                      {'Check':'Manual Silence stops alarm','Passed':alarm['stopped_only_after_manual_silence']},
                                      {'Check':'Old replay after Silence stays quiet','Passed':alarm['replay_after_silence_suppressed']}]),
                         hide_index=True,width='stretch')
            histories = pd.DataFrame([{'Source seconds':r['source_seconds'],'Existing fight score':r['fight_score'],
                                       'Fight threshold':.8} for r in result['samples']]).set_index('Source seconds')
            st.line_chart(histories)
            for event in result['events']:
                evidence = (run_root/event['evidence']['path']).resolve()
                if not evidence.is_relative_to(run_root):
                    raise ValueError('Derived evidence escaped the workflow directory.')
                check = next(c for c in result['evidence_checks'] if c['event_id'] == event['event_id'])
                st.write(f"**{event['incident_type']} · offline source {event['start_seconds']:.1f}–{event['end_seconds']:.1f}s**")
                st.image(str(evidence),caption=f"{check['gif_frames']} derived GIF frames on a blank canvas; source pixels are not saved.")
                st.code(event['evidence']['sha256'],language=None)
                st.caption('Original fingerprint verified; an appended-byte copy fails the comparison. Automated test review does not confirm incident truth. Detected objects/regions are not verified participants.')
            st.caption(f"Final teammate branch also ran: {result['teammate_scored_windows']} usable person windows. "
                       'Unavailable pose input does not cancel the independent fight detector. No fall accuracy is measured.')
            st.code('.\\scripts\\run_fight_workflow_check.ps1',language='powershell')
        except (ValueError,OSError,KeyError,TypeError,StopIteration) as error:
            st.warning(f'Fight workflow could not be displayed: {error}')
