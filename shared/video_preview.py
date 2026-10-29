"""Fingerprint-checked browser copies, separate from original inference inputs."""
import json
from pathlib import Path
import re

from shared.evaluation import ROOT
from shared.incidents import sha256_file


def preview_paths(clip, root=ROOT):
    digest = clip['source_sha256']
    if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('Invalid source fingerprint for video preview.')
    directory = Path(root)/'storage/video_previews'
    return directory/(digest+'.mp4'), directory/(digest+'.json')


def browser_video_path(clip, root=ROOT):
    source = (Path(root)/clip['path']).resolve()
    if not source.is_relative_to((Path(root)/'data/evaluation').resolve()) or not source.is_file():
        raise ValueError('Review video is missing or outside the evaluation directory.')
    preview, receipt_path = preview_paths(clip, root)
    if not receipt_path.is_file():
        return source
    try:
        receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
        valid = (receipt.get('schema_version') == 1 and receipt.get('codec') == 'H264/yuv420p'
                 and receipt.get('source_sha256') == clip['source_sha256']
                 and sha256_file(source) == clip['source_sha256']
                 and preview.is_file() and sha256_file(preview) == receipt.get('preview_sha256'))
    except (ValueError, OSError):
        valid = False
    if not valid:
        raise ValueError('Browser preview is missing or changed. Run .\\scripts\\prepare_video_previews.ps1 to rebuild it.')
    return preview
