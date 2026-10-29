"""Compile the official pose extractor for CPU without retraining its weights."""
import hashlib
import json
import os
from pathlib import Path

os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
import numpy as np
import tensorflow as tf
import openvino as ov

ROOT = Path(__file__).resolve().parents[1]
folder = ROOT / 'artifacts/models/teammate_movenet_native'
source = json.loads((folder / 'source.json').read_text())
for name, expected in source['files'].items():
    target = (folder / name).resolve()
    if not target.is_relative_to(folder.resolve()) or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
        raise ValueError('Source MoveNet fingerprint mismatch')
tf.config.threading.set_intra_op_parallelism_threads(2)
tf.config.threading.set_inter_op_parallelism_threads(1)
converted = ov.convert_model(str(folder), input=[1, 256, 256, 3])
compiled = ov.Core().compile_model(converted, 'CPU', {'INFERENCE_NUM_THREADS': 4, 'INFERENCE_PRECISION_HINT': 'f32'})
original = tf.saved_model.load(str(folder)).signatures['serving_default']
values = np.random.default_rng(42).integers(0, 256, (1, 256, 256, 3), dtype=np.int32)
expected = next(iter(original(input=tf.constant(values)).values())).numpy()
actual = next(iter(compiled([values]).values()))
np.testing.assert_allclose(actual, expected, atol=0.003, rtol=0)
# Native path canonicalization cannot traverse the sandbox's absolute ancestors.
# The verified project directory itself is writable; serialize relative to it.
os.chdir(folder)
ov.save_model(converted, 'movenet.xml', compress_to_fp16=False)
record = {'openvino': ov.__version__, 'source_files': source['files'],
          'files': {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in ('movenet.xml', 'movenet.bin')},
          'generated_input_max_difference': float(np.max(np.abs(actual - expected))),
          'comparison_tolerance': 0.003, 'accuracy_evaluated': False}
(folder / 'openvino-source.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
print(json.dumps(record, indent=2))
