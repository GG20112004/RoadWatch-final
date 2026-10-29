"""Locally configured camera landmarks; no geocoding or network requests."""
from contextlib import closing
from datetime import datetime, timezone
import math
from pathlib import Path
import sqlite3

from shared.incidents import incident_schema


def validate_location(label, latitude=None, longitude=None):
    label = label.strip()
    if not label or len(label) > 120 or any(ord(character) < 32 for character in label):
        raise ValueError('Enter a road location or landmark of 1 to 120 characters.')
    latitude = None if latitude is None or str(latitude).strip() == '' else latitude
    longitude = None if longitude is None or str(longitude).strip() == '' else longitude
    if (latitude is None) != (longitude is None):
        raise ValueError('Enter both coordinates, or leave both empty.')
    if latitude is not None:
        try:
            latitude, longitude = float(latitude), float(longitude)
        except (TypeError, ValueError):
            raise ValueError('Coordinates must be numbers.') from None
        if not math.isfinite(latitude) or not math.isfinite(longitude) or not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            raise ValueError('Latitude must be -90 to 90; longitude must be -180 to 180.')
    return {'label': label, 'latitude': latitude, 'longitude': longitude}


def location_schema(connection):
    incident_schema(connection)
    connection.execute('CREATE TABLE IF NOT EXISTS camera_locations (camera_id TEXT PRIMARY KEY, label TEXT NOT NULL, latitude REAL, longitude REAL, configured_at_utc TEXT NOT NULL)')


def get_camera_location(database, camera_id):
    if not Path(database).is_file():
        return None
    with closing(sqlite3.connect(Path(database).resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        if not connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='camera_locations'").fetchone():
            return None
        row = connection.execute('SELECT label, latitude, longitude FROM camera_locations WHERE camera_id=?', (camera_id,)).fetchone()
    return dict(zip(('label','latitude','longitude'), row)) if row else None


def save_camera_location(database, camera_id, label, latitude=None, longitude=None):
    location = validate_location(label, latitude, longitude)
    path = Path(database)
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
    with closing(sqlite3.connect(path)) as connection, connection:
        location_schema(connection)
        connection.execute('INSERT INTO camera_locations VALUES (?,?,?,?,?) ON CONFLICT(camera_id) DO UPDATE SET label=excluded.label, latitude=excluded.latitude, longitude=excluded.longitude, configured_at_utc=excluded.configured_at_utc',
                           (camera_id, location['label'], location['latitude'], location['longitude'], now))
    return location
