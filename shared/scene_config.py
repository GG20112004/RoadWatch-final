"""Persistent, opt-in scene configuration; camera streams are never stored."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from shared.scene_rules import validate_zone
from shared.traffic_rules import validate_traffic_config


def get_scene_config(database, camera):
    default = {'zone': None, 'fall_enabled': False}
    if not Path(database).is_file():
        return default
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro', uri=True)) as connection:
        if not connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='camera_scene_config'").fetchone():
            return default
        row = connection.execute('SELECT payload_json FROM camera_scene_config WHERE camera_id=?', (camera,)).fetchone()
    return json.loads(row[0]) if row else default


def save_scene_config(database, camera, zone, fall_enabled=False, traffic=None, teammate_enabled=None):
    if type(fall_enabled) is not bool:
        raise ValueError('Fall monitoring must be enabled or disabled explicitly.')
    config = {'zone': validate_zone(zone), 'fall_enabled': fall_enabled}
    previous = get_scene_config(database, camera)
    if teammate_enabled is not None and type(teammate_enabled) is not bool:
        raise ValueError('Teammate monitoring must be enabled or disabled explicitly.')
    if teammate_enabled is not None or 'teammate_enabled' in previous:
        config['teammate_enabled'] = previous.get('teammate_enabled', False) if teammate_enabled is None else teammate_enabled
    if traffic is not None:
        config['traffic'] = validate_traffic_config(traffic)
    else:
        if 'traffic' in previous:
            config['traffic'] = validate_traffic_config(previous['traffic'])
    path = Path(database)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute('CREATE TABLE IF NOT EXISTS camera_scene_config (camera_id TEXT PRIMARY KEY, payload_json TEXT NOT NULL)')
        connection.execute('INSERT INTO camera_scene_config VALUES (?,?) ON CONFLICT(camera_id) DO UPDATE SET payload_json=excluded.payload_json', (camera, json.dumps(config)))
    return config
