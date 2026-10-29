"""Local demo acknowledgement; names are self-reported, not authenticated."""
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from shared.incidents import incident_schema


def review_schema(connection):
    incident_schema(connection)
    connection.execute('PRAGMA foreign_keys = ON')
    connection.execute('CREATE TABLE IF NOT EXISTS acknowledgements (event_id TEXT PRIMARY KEY REFERENCES incidents(event_id), reviewer TEXT NOT NULL, received_at_utc TEXT NOT NULL)')


def list_incidents(database):
    if not Path(database).is_file():
        return []
    with closing(sqlite3.connect(database)) as connection, connection:
        review_schema(connection)
        rows = connection.execute('SELECT i.payload_json, i.created_at_utc, a.reviewer, a.received_at_utc FROM incidents i LEFT JOIN acknowledgements a ON i.event_id = a.event_id ORDER BY i.created_at_utc DESC, i.event_id').fetchall()
    result = []
    for payload, created, reviewer, received in rows:
        event = json.loads(payload)
        event['imported_at_utc'] = created
        event['acknowledgement'] = {'reviewer': reviewer, 'received_at_utc': received} if received else None
        result.append(event)
    return result


def acknowledge(database, event_id, reviewer):
    reviewer = reviewer.strip()
    if not reviewer or len(reviewer) > 80 or any(ord(character) < 32 for character in reviewer):
        raise ValueError('Enter a reviewer name of 1 to 80 characters.')
    if not Path(database).is_file():
        raise ValueError('Incident database is missing.')
    with closing(sqlite3.connect(database)) as connection, connection:
        review_schema(connection)
        if connection.execute('SELECT 1 FROM incidents WHERE event_id = ?', (event_id,)).fetchone() is None:
            raise ValueError('Incident does not exist.')
        now = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        cursor = connection.execute('INSERT OR IGNORE INTO acknowledgements VALUES (?, ?, ?)', (event_id, reviewer, now))
        return cursor.rowcount == 1


def seconds_since_import(event):
    acknowledgement = event['acknowledgement']
    if not acknowledgement:
        return None
    received = datetime.fromisoformat(acknowledgement['received_at_utc'].replace('Z', '+00:00'))
    imported = datetime.fromisoformat(event['imported_at_utc'].replace('Z', '+00:00'))
    return (received - imported).total_seconds()
