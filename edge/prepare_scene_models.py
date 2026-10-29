"""Prepare generic road-object weights and reuse the earlier official pose model."""
import json
from pathlib import Path
import requests
import shutil

from shared.evaluation import ROOT
from shared.incidents import sha256_file

REVISION = '27f858f2dc238503a66ce10248cf7ec71a3ded5d'
DIGEST = '31e20dde3def09e2cf938c7be6fe23d9150bbbe503982af13345706515f2ef95'
SIZE = 6534387


def main():
    directory = ROOT/'artifacts/models'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory/'road_objects_yolov8n.pt'
    url = f'https://huggingface.co/Ultralytics/YOLOv8/resolve/{REVISION}/yolov8n.pt'
    if not path.exists():
        temporary = path.with_suffix('.pt.part')
        count = 0
        with requests.get(url, stream=True, timeout=(20,60)) as response:
            response.raise_for_status()
            with temporary.open('wb') as output:
                for chunk in response.iter_content(1024*1024):
                    count += len(chunk)
                    if count > SIZE:
                        raise RuntimeError('Object model exceeds its pinned size.')
                    output.write(chunk)
        if count != SIZE or sha256_file(temporary) != DIGEST:
            raise RuntimeError('Object model download differs from its pinned hash.')
        temporary.replace(path)
    if path.stat().st_size != SIZE or sha256_file(path) != DIGEST:
        raise RuntimeError('Object model changed; refusing to overwrite it.')
    source = ROOT.parent/'hospital-surveillance/yolov8n-pose.pt'
    pose = directory/'road_pose_yolov8n.pt'
    if not source.is_file():
        raise RuntimeError('The earlier pose model is missing; no replacement was downloaded.')
    source_hash = sha256_file(source)
    if pose.exists() and sha256_file(pose) != source_hash:
        raise RuntimeError('Existing road pose model differs from the earlier local model.')
    if not pose.exists():
        shutil.copyfile(source,pose)
    provenance = {'objects':{'repository':'Ultralytics/YOLOv8','revision':REVISION,'url':url,
        'sha256':DIGEST,'size_bytes':SIZE,'classes_used':['person','bicycle','car','motorcycle','bus','truck']},
        'pose':{'source':'Existing hospital-surveillance/yolov8n-pose.pt from the earlier official model smoke test',
                'sha256':source_hash,'size_bytes':source.stat().st_size},
        'scope':'Generic detections and numeric pose coordinates, not trained fall, mugging or collision classification.'}
    (ROOT/'docs/scene-model-provenance.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
    print(json.dumps(provenance,indent=2))


if __name__ == '__main__':
    main()
