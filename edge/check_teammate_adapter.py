"""Compare the Python port with independently executed shipped TFjs weights."""
import json
from datetime import datetime, timezone

import numpy as np
import torch

from edge.teammate_pose_model import PINNED_FILES, ROOT, TeammatePoseModel


def main():
    torch.set_num_threads(2)
    folder = ROOT / 'storage/integration'
    reference = json.loads((folder / 'teammate_tfjs_reference.json').read_text(encoding='utf-8'))
    if reference['model_files'] != PINNED_FILES:
        raise ValueError('TFjs reference belongs to another checkpoint; regenerate it')
    cases = reference['cases']
    if not cases or {case['name'] for case in cases} != {'oscillating_single', 'oscillating_pair', 'zero_input'}:
        raise ValueError('Missing required TFjs reference cases')
    results = []
    for device in ['cpu'] + (['cuda:0'] if torch.cuda.is_available() else []):
        model = TeammatePoseModel(device=device)
        # Default CUDA/CuDNN float32 kernels can use reduced-precision products.
        # Keep a bounded GPU tolerance explicit; CPU comparison is stricter.
        tolerance = 1e-6 if device == 'cpu' else 5e-5
        for case in cases:
            values = np.asarray(case['values'], dtype=np.float32).reshape(case['shape'])
            expected = np.asarray(case['scores'], dtype=np.float32)
            actual = model.predict_normalized(values)
            np.testing.assert_allclose(actual, expected, atol=tolerance, rtol=0)
            np.testing.assert_array_equal(actual.argmax(axis=1), expected.argmax(axis=1))
            np.testing.assert_allclose(actual.sum(axis=1), 1.0, atol=1e-6)
            results.append({'device': device, 'case': case['name'],
                            'maximum_absolute_difference': float(np.max(np.abs(actual - expected))),
                            'absolute_tolerance': tolerance, 'top_class_matches': True,
                            'within_tolerance': True})
    report = {
        'test': 'PyTorch adapter versus shipped TFjs graph on generated numeric inputs; not accuracy evaluation',
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'status': 'passed', 'classes': list(model.classes), 'torch_version': str(torch.__version__),
        'model_files': PINNED_FILES, 'checks': results,
        'live_adapter_enabled': False, 'production_database_modified': False,
        'external_alerts': 'disabled',
        'limitations': 'No camera, pose-extractor equivalence, labelled incident accuracy, calibration or training is tested.',
    }
    output = folder / 'teammate_adapter_check.json'
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
    print(f'Report: {output}')


if __name__ == '__main__':
    main()
