"""Make H.264 browser previews without replacing labelled source videos."""
import argparse
import math
from pathlib import Path
import shutil
import subprocess

import cv2

from edge.prepare_detrac import write_json
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from shared.traffic_evaluation import load_manifest
from shared.video_preview import browser_video_path, preview_paths


def probe(path, decode=False):
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened():
            raise ValueError('Cannot open video: '+str(path))
        codec = int(cap.get(cv2.CAP_PROP_FOURCC))
        result = {'frames':int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), 'fps':cap.get(cv2.CAP_PROP_FPS),
                  'width':int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), 'height':int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                  'fourcc':''.join(chr((codec >> (8*i)) & 255) for i in range(4))}
        if decode:
            count = 0
            while cap.read()[0]:
                count += 1
            if count != result['frames']:
                raise ValueError('Browser preview did not decode completely.')
        return result
    finally:
        cap.release()


def prepare(ffmpeg=None):
    if ffmpeg is None:
        bundled = list((ROOT/'tools/video-runtime/imageio_ffmpeg/binaries').glob('ffmpeg*.exe'))
        ffmpeg = str(bundled[0]) if len(bundled) == 1 else shutil.which('ffmpeg')
    if not ffmpeg or not Path(ffmpeg).is_file():
        raise ValueError('FFmpeg is missing. Install imageio-ffmpeg==0.6.0 into tools/video-runtime, or pass --ffmpeg.')
    for clip in load_manifest()['clips']:
        source = ROOT/clip['path']
        if sha256_file(source) != clip['source_sha256']:
            raise ValueError('Source bytes changed; refusing to prepare a preview.')
        original = probe(source)
        if original['fourcc'].lower() in ('avc1', 'h264'):
            print(clip['id']+': original already uses H.264', flush=True)
            continue
        preview, receipt = preview_paths(clip)
        if receipt.is_file():
            try:
                if browser_video_path(clip) == preview:
                    print(clip['id']+': verified browser preview reused', flush=True)
                    continue
            except ValueError:
                pass  # Rebuild only derived preview files; never the source.
        preview.parent.mkdir(parents=True, exist_ok=True)
        temporary = preview.with_suffix('.building.mp4')
        subprocess.run([str(ffmpeg), '-nostdin', '-hide_banner', '-loglevel', 'error', '-y',
                        '-i', str(source), '-map', '0:v:0', '-an', '-c:v', 'libx264',
                        '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p',
                        '-movflags', '+faststart', str(temporary)], check=True, timeout=60)
        encoded = probe(temporary, decode=True)
        if (encoded['fourcc'].lower() not in ('avc1', 'h264') or
                any(encoded[key] != original[key] for key in ('frames', 'width', 'height')) or
                not math.isclose(encoded['fps'], original['fps'], rel_tol=1e-5) or
                sha256_file(source) != clip['source_sha256']):
            raise ValueError('Preview codec, geometry, cadence or source-integrity check failed.')
        temporary.replace(preview)
        write_json(receipt, {'schema_version':1, 'source_sha256':clip['source_sha256'],
                            'preview_sha256':sha256_file(preview), 'codec':'H264/yuv420p',
                            'source_metadata':original, 'preview_metadata':encoded,
                            'ffmpeg_sha256':sha256_file(ffmpeg),
                            'purpose':'Browser viewing only. Inference still uses the original input and source clock.'})
        assert browser_video_path(clip) == preview
        print(f"{clip['id']}: H.264 preview ready; {encoded['frames']} frames verified", flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffmpeg', type=Path)
    prepare(parser.parse_args().ffmpeg)
