"""Cache Google's official MoveNet MultiPose TFjs assets for local inference."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]

URL = 'https://www.kaggle.com/api/v1/models/google/movenet/tfJs/multipose-lightning/1/download'
DESTINATION = ROOT / 'artifacts/models/teammate_movenet'


def main():
    DESTINATION.mkdir(parents=True, exist_ok=True)
    provenance = DESTINATION / 'source.json'
    if provenance.exists():
        record = json.loads(provenance.read_text())
        if record.get('url') == URL and all(hashlib.sha256((DESTINATION / name).read_bytes()).hexdigest() == digest
                                          for name, digest in record['files'].items()):
            print('Official MoveNet assets already cached and verified.')
            return
        raise ValueError('Existing MoveNet assets do not match their saved fingerprints')
    with urlopen(URL, timeout=60) as response:
        data = response.read(64 * 1024 * 1024 + 1)
    if len(data) > 64 * 1024 * 1024:
        raise ValueError('Unexpected MoveNet archive size')
    hashes = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        files = {Path(member.name).name: member for member in archive.getmembers() if member.isfile()}
        model = json.loads(archive.extractfile(files['model.json']).read())
        required = ['model.json'] + [name for group in model['weightsManifest'] for name in group['paths']]
        for name in required:
            if Path(name).name != name or name not in files:
                raise ValueError('Unexpected model asset path')
            content = archive.extractfile(files[name]).read()
            (DESTINATION / name).write_bytes(content)
            hashes[name] = hashlib.sha256(content).hexdigest()
    record = {'model': 'Google MoveNet MultiPose Lightning TFjs version 1', 'url': URL,
              'archive_sha256': hashlib.sha256(data).hexdigest(), 'files': hashes,
              'source': 'https://www.kaggle.com/models/google/movenet/tfJs/multipose-lightning/1'}
    provenance.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(record, indent=2))


def prepare_native():
    """SavedModel for the faster isolated native-Windows CPU worker."""
    destination = ROOT / 'artifacts/models/teammate_movenet_native'
    destination.mkdir(parents=True, exist_ok=True)
    url = 'https://www.kaggle.com/api/v1/models/google/movenet/tensorFlow2/multipose-lightning/1/download'
    provenance = destination / 'source.json'
    if provenance.exists():
        record = json.loads(provenance.read_text())
        if record.get('url') != url or not all(hashlib.sha256((destination / name).read_bytes()).hexdigest() == digest for name, digest in record['files'].items()):
            raise ValueError('Native MoveNet fingerprints do not match')
        print('Native MoveNet assets already cached and verified.')
        return
    with urlopen(url, timeout=60) as response:
        data = response.read(64 * 1024 * 1024 + 1)
    if len(data) > 64 * 1024 * 1024:
        raise ValueError('Unexpected native MoveNet archive size')
    hashes = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        for member in archive.getmembers():
            if not member.isfile():
                continue
            name = member.name.removeprefix('./')
            if name not in {'saved_model.pb', 'fingerprint.pb'} and not name.startswith('variables/'):
                continue
            target = (destination / name).resolve()
            if not target.is_relative_to(destination.resolve()):
                raise ValueError('Native model path escapes cache')
            content = archive.extractfile(member).read()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            hashes[name] = hashlib.sha256(content).hexdigest()
    if 'saved_model.pb' not in hashes or not any(name.startswith('variables/') for name in hashes):
        raise ValueError('Native model files are missing')
    record = {'model': 'Google MoveNet MultiPose Lightning TensorFlow2 version 1', 'url': url,
              'archive_sha256': hashlib.sha256(data).hexdigest(), 'files': hashes}
    provenance.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    import sys
    prepare_native() if '--native' in sys.argv else main()
