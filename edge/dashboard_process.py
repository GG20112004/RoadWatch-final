"""Identify/restart only this project's loopback Streamlit listener."""
import argparse
import json
from pathlib import Path
import socket

import psutil

ROOT = Path(__file__).resolve().parents[1]


def is_roadwatch(process, root=ROOT):
    try:
        command = process.cmdline()
        if command[1:4] != ['-m','streamlit','run'] or len(command) < 5:
            return False
        directory = Path(process.cwd()).resolve()
        return directory == root.resolve() and (directory/command[4]).resolve() == (root/'dashboard/app.py').resolve()
    except (psutil.Error, OSError, IndexError):
        return False


def inspect_port(port, restart=False):
    try:
        listeners = {connection.pid for connection in psutil.net_connections(kind='tcp')
            if connection.status == 'LISTEN' and connection.laddr.port == port}
    except (psutil.Error, RuntimeError, OSError):
        listeners = {None}
    with socket.socket() as probe:
        try:
            probe.bind(('127.0.0.1',port))
            occupied = False
        except OSError:
            occupied = True
    if not occupied:
        return {'occupied':False,'roadwatch':False,'restarted':False}
    processes = []
    try:
        for identifier in listeners:
            if identifier is None:
                return {'occupied':True,'roadwatch':False,'restarted':False}
            process = psutil.Process(identifier)
            if not is_roadwatch(process):
                return {'occupied':True,'roadwatch':False,'restarted':False}
            processes.append((process,process.create_time()))
    except psutil.Error:
        return {'occupied':True,'roadwatch':False,'restarted':False}
    if not processes:
        return {'occupied':True,'roadwatch':False,'restarted':False}
    if restart:
        # Recheck identity and start time immediately before termination. Never
        # stop a process simply because it is Python or holds the chosen port.
        for process, started in processes:
            if process.create_time() != started or not is_roadwatch(process):
                raise RuntimeError('Dashboard process changed; restart cancelled.')
            process.terminate()
            process.wait(timeout=8)
        return {'occupied':False,'roadwatch':True,'restarted':True}
    return {'occupied':True,'roadwatch':True,'restarted':False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8501)
    parser.add_argument('--restart',action='store_true')
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        raise ValueError('Choose a port between 1024 and 65535.')
    print(json.dumps(inspect_port(args.port,args.restart)))


if __name__ == '__main__':
    main()
