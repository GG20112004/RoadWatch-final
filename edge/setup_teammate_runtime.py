"""Prepare the isolated native pose runtime without changing RoadWatch's Torch environment."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    environment = ROOT / '.venv-hads'
    interpreter = environment / 'Scripts/python.exe'
    if not interpreter.exists():
        subprocess.run([sys.executable, '-m', 'venv', str(environment), '--without-pip'], check=True)
    uv = shutil.which('uv')
    if not uv:
        raise RuntimeError('uv is required for this project setup')
    temporary = ROOT / 'work/native-install-temp'
    temporary.mkdir(parents=True, exist_ok=True)
    task_env = os.environ.copy()
    task_env.update(TEMP=str(temporary), TMP=str(temporary), UV_CACHE_DIR=str(ROOT / '.uv-cache'), UV_LINK_MODE='copy')
    subprocess.run([uv, 'pip', 'install', '--python', str(interpreter), 'tensorflow==2.20.0',
                    'openvino==2026.4.1'], env=task_env, cwd=ROOT, check=True)
    subprocess.run([sys.executable, '-m', 'edge.prepare_teammate_movenet', '--native'], cwd=ROOT, check=True)
    subprocess.run([str(interpreter), 'scripts/prepare_movenet_openvino.py'], cwd=ROOT, check=True)
    subprocess.run([str(interpreter), 'scripts/teammate_movenet_worker.py', '--check'], cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
