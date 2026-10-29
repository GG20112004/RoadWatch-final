"""Source-checked numeric replay of the two existing independent fight branches."""
from datetime import datetime, timezone
import json

from edge.evaluate_teammate_videos import CLIPS, model_hashes
from edge.prepare_detrac import write_json
from shared.evaluation import ROOT, load_manifest, manifest_hash, model_file_hashes
from shared.fight_branch_comparison import paired_row
from shared.incidents import sha256_file
from shared.live_incidents import POLICY, THRESHOLDS

OUTPUT = ROOT/'storage/teammate_evaluation/fight-branch-comparison.json'
INPUTS = ('storage/evaluation/latest.json', 'storage/teammate_evaluation/latest.json',
          'storage/teammate_evaluation/model-status.json')
CODE = ('edge/compare_fight_branches.py', 'shared/fight_branch_comparison.py',
        'shared/evaluation.py', 'shared/teammate_evaluation.py', 'shared/live_incidents.py')


def compare():
    manifest = load_manifest()
    initial_manifest = manifest_hash(manifest)
    inputs = {p: sha256_file(ROOT/p) for p in INPUTS}
    initial_code = {p: sha256_file(ROOT/p) for p in CODE}
    detector, human, status = [json.loads((ROOT/p).read_text(encoding='utf-8')) for p in INPUTS]
    current_models = model_hashes()
    if (detector['manifest_sha256'] != initial_manifest or human['manifest_sha256'] != initial_manifest or
            detector['model_file_hashes'] != model_file_hashes() or human['model_file_hashes'] != current_models):
        raise ValueError('Saved references or model assets changed; original evaluations must be refreshed.')
    expected_thresholds = {kind: {'value': value, 'strict': strict} for kind, (value, strict) in THRESHOLDS.items()}
    if (detector['policy_version'] != POLICY or detector['minimum_consecutive_samples'] != 2 or
            detector['thresholds'] != expected_thresholds):
        raise ValueError('Stored fight policy differs from the current independent detector policy.')
    for name, digest in human['code_sha256'].items():
        if sha256_file(ROOT/name) != digest:
            raise ValueError('The saved pose evaluation belongs to different code.')
    if status['checkpoint_status'] != 'final' or any(current_models.get(name) != digest for name, digest in status['model_file_hashes'].items()):
        raise ValueError('Final-checkpoint confirmation does not match the loaded model assets.')
    selected = [c for c in manifest['clips'] if c['id'] in CLIPS]
    if len(selected) != len(CLIPS):
        raise ValueError('Four original reviewed human-branch development sources are required.')
    rows = []
    for clip in selected:
        if sha256_file(ROOT/clip['path']) != clip['source_sha256']:
            raise ValueError('Source video bytes changed.')
        one = next(r for r in detector['clips'] if r['id'] == clip['id'])
        two = next(r for r in human['clips'] if r['id'] == clip['id'])
        rows.append(paired_row(clip, one, two))
    if (manifest_hash(load_manifest()) != initial_manifest or model_hashes() != current_models or
            any(sha256_file(ROOT/p) != digest for p, digest in inputs.items()) or
            any(sha256_file(ROOT/p) != digest for p, digest in initial_code.items())):
        raise ValueError('Fight comparison inputs changed during numeric replay.')
    result = {'test': 'Aligned saved-score development comparison of existing fight branches; no new inference',
              'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'manifest_sha256': initial_manifest,
              'input_sha256': inputs, 'code_sha256': initial_code, 'model_file_hashes': current_models,
              'final_checkpoint_confirmation': status, 'rows': rows,
              'existing_detector_evaluation_at_utc': detector['run_at_utc'],
              'pose_evaluation_at_utc': human['run_at_utc'],
              'training_performed': False, 'weights_modified': False, 'live_settings_modified': False,
              'camera_started': False, 'production_database_modified': False, 'external_alerts': 'disabled',
              'limitations': ['Four reused development inputs, one upstream fight-positive compilation; no independent accuracy claim.',
                              'Numeric candidates are attributed separately; model confidences are not averaged or compared as calibrated probabilities.',
                              'Unavailable pose scoring is retained as unknown and never vetoes an independent detector candidate.',
                              'The existing detector report lacks inference-code fingerprints; its saved scores are policy-replayed, not claimed as fresh current inference.',
                              'Candidate presence does not establish scene/actor localization or event-time truth.',
                              'Reported 80% is owner-confirmed teammate provenance, without the corresponding class-wise benchmark report.']}
    write_json(OUTPUT, result)
    for row in rows:
        print(json.dumps({key: row[key] for key in ('id', 'detector_candidate', 'teammate_candidate', 'candidate_contributors')}), flush=True)
    return result


if __name__ == '__main__':
    compare()
