"""Isolated CPU pose extractor; stdin RGB pixels, stdout numeric poses only."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import time

os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
import numpy as np
import tensorflow as tf

tf.config.threading.set_intra_op_parallelism_threads(2)
tf.config.threading.set_inter_op_parallelism_threads(1)
ROOT = Path(__file__).resolve().parents[1]
directory = ROOT / 'artifacts/models/teammate_movenet_native'
source = json.loads((directory / 'source.json').read_text())
for name, expected in source['files'].items():
    target = (directory / name).resolve()
    if not target.is_relative_to(directory.resolve()) or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
        raise ValueError('Native MoveNet fingerprint mismatch')
backend = 'TensorFlow CPU'
conversion = directory / 'openvino-source.json'
if conversion.exists():
    import openvino as ov
    record = json.loads(conversion.read_text())
    if record['source_files'] != source['files']:
        raise ValueError('Compiled MoveNet source mismatch')
    for name, expected in record['files'].items():
        if Path(name).name != name or hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Compiled MoveNet fingerprint mismatch')
    os.chdir(directory)
    compiled = ov.Core().compile_model('movenet.xml', 'CPU',
        {'INFERENCE_NUM_THREADS': 4, 'INFERENCE_PRECISION_HINT': 'f32', 'PERFORMANCE_HINT': 'LATENCY'})
    backend = 'OpenVINO CPU ' + ov.__version__
else:
    model = tf.saved_model.load(str(directory)).signatures['serving_default']


def infer(request):
    width, height = request['width'], request['height']
    if type(width) is not int or type(height) is not int or min(width, height) < 1 or width * height > 3840 * 2160:
        raise ValueError('Invalid frame dimensions')
    pixels = base64.b64decode(request['rgb'], validate=True)
    if len(pixels) != width * height * 3:
        raise ValueError('Invalid RGB payload')
    image = np.frombuffer(pixels, dtype=np.uint8).reshape(height, width, 3)
    # Exact preprocessing from the teammate's training extractor.
    tensor = tf.convert_to_tensor(image, dtype=tf.int32)
    tensor = tf.image.resize_with_pad(tensor, 256, 256)
    tensor = tf.cast(tensor, tf.int32)[tf.newaxis, ...]
    started = time.perf_counter()
    if conversion.exists():
        result = next(iter(compiled([tensor.numpy()]).values()))
    else:
        result = next(iter(model(input=tensor).values())).numpy()
    if result.shape != (1, 6, 56) or not np.isfinite(result).all():
        raise ValueError('Unexpected MoveNet output')
    ratio = max(width / 256, height / 256)
    resized_width, resized_height = int(width / ratio), int(height / ratio)
    return {'people': result[0].tolist(), 'inference_ms': (time.perf_counter() - started) * 1000, 'backend': backend,
            'transform': {'left': int((256 - width / ratio) // 2), 'top': int((256 - height / ratio) // 2),
                          'resized_width': resized_width, 'resized_height': resized_height}}


def write(value):
    print(json.dumps(value), flush=True)


if '--check' in sys.argv:
    request = {'width': 320, 'height': 180, 'rgb': base64.b64encode(bytes(320 * 180 * 3)).decode()}
    first, second = infer(request), infer(request)
    write({'test': 'Native MoveNet generated-pixel compatibility; not accuracy evaluation',
           'tensorflow': tf.__version__, 'backend': backend, 'people_rows': len(second['people']),
           'cold_ms': first['inference_ms'], 'warm_ms': second['inference_ms'], 'transform': second['transform']})
else:
    write({'ready': True})
    for line in sys.stdin:
        try:
            write(infer(json.loads(line)))
        except Exception:
            write({'error': 'MoveNet inference failed'})
