"""Reviewed police/ambulance simulations; no network or real dispatch adapter."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

from shared.camera_locations import validate_location
from shared.review import review_schema


def response_schema(connection):
    review_schema(connection)
    connection.execute('CREATE TABLE IF NOT EXISTS simulated_requests (request_id TEXT PRIMARY KEY, event_id TEXT NOT NULL UNIQUE REFERENCES incidents(event_id), created_at_utc TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN (\'queued\',\'accepted\',\'completed\')), payload_json TEXT NOT NULL)')
    connection.execute('CREATE TABLE IF NOT EXISTS simulated_request_updates (request_id TEXT NOT NULL REFERENCES simulated_requests(request_id), state TEXT NOT NULL, actor TEXT NOT NULL, received_at_utc TEXT NOT NULL, PRIMARY KEY(request_id,state))')
    connection.execute("CREATE TABLE IF NOT EXISTS simulated_service_requests (request_id TEXT PRIMARY KEY, event_id TEXT NOT NULL REFERENCES incidents(event_id), request_type TEXT NOT NULL CHECK(request_type IN ('ambulance','police')), created_at_utc TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('queued','accepted','completed')), payload_json TEXT NOT NULL, UNIQUE(event_id,request_type))")
    connection.execute('CREATE TABLE IF NOT EXISTS simulated_service_updates (request_id TEXT NOT NULL REFERENCES simulated_service_requests(request_id), state TEXT NOT NULL, actor TEXT NOT NULL, received_at_utc TEXT NOT NULL, PRIMARY KEY(request_id,state))')


INCIDENT_SERVICES = {'Suspected accident':['ambulance','police'], 'Possible fall':['ambulance'],
    'Suspected fight':['police'], 'Suspected restricted-zone intrusion':['police'], 'Reviewer suspects mugging':['police'],
    'Possible stalled vehicle':['police'], 'Possible wrong-way vehicle':['police'], 'Elevated crowd risk':['police']}


def recommended_services(incident_type, medical_needed=False):
    if incident_type not in INCIDENT_SERVICES:
        raise ValueError('This incident category has no configured service route.')
    services = list(INCIDENT_SERVICES[incident_type])
    if medical_needed and 'ambulance' not in services:
        services.append('ambulance')
    return services


def actor_name(actor):
    actor = actor.strip()
    if not actor or len(actor) > 80 or any(ord(character) < 32 for character in actor):
        raise ValueError('Enter a name of 1 to 80 characters for this simulation step.')
    return actor


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')


def create_simulated_request(database, event_id, requested_by, location_override=None, *, request_type='ambulance',
                             reviewed_type=None, classification_confirmed=False, medical_needed=False):
    requested_by = actor_name(requested_by)
    if not Path(database).is_file():
        raise ValueError('Incident database is missing.')
    with closing(sqlite3.connect(database)) as connection, connection:
        response_schema(connection)
        connection.execute('BEGIN IMMEDIATE')
        row = connection.execute('SELECT i.payload_json, a.reviewer FROM incidents i LEFT JOIN acknowledgements a ON i.event_id=a.event_id WHERE i.event_id=?', (event_id,)).fetchone()
        if row is None:
            raise ValueError('Incident does not exist.')
        event, reviewed_by = json.loads(row[0]), row[1]
        if not reviewed_by:
            raise ValueError('Acknowledge the candidate review before creating a simulated request.')
        category = reviewed_type or event['incident_type']
        if reviewed_type and not classification_confirmed:
            raise ValueError('Confirm your manual incident classification; it is not a model detection.')
        if request_type not in recommended_services(category,medical_needed):
            raise ValueError('Selected service is not recommended for this category. Add medical assistance explicitly if needed.')
        existing = connection.execute('SELECT request_id FROM simulated_service_requests WHERE event_id=? AND request_type=?', (event_id,request_type)).fetchone()
        if not existing and request_type == 'ambulance':
            existing = connection.execute('SELECT request_id FROM simulated_requests WHERE event_id=?', (event_id,)).fetchone()
        if existing:
            return existing[0], False
        location = event.get('location')
        basis = 'Configured camera location captured with the incident'
        if not location:
            location = location_override
            basis = 'Manually entered simulation location; incident location remains unknown'
        if not isinstance(location, dict):
            raise ValueError('Enter a simulation location for this candidate.')
        location = validate_location(location.get('label',''), location.get('latitude'), location.get('longitude'))
        request_id = hashlib.sha256(('service-simulation-v2:' + request_type + ':' + event_id).encode()).hexdigest()
        now = utc_now()
        payload = {'request_id':request_id, 'event_id':event_id, 'mode':'simulation', 'request_type':request_type,
                   'requested_by':requested_by, 'reviewed_by':reviewed_by,
                   'camera_id':event['camera_id'], 'incident_type':event['incident_type'],
                   'reviewed_incident_type':category,'classification_basis':'Reviewer-assigned category; detector result preserved' if reviewed_type else 'Original candidate category; unconfirmed',
                   'medical_assistance_requested':medical_needed,
                   'incident_mode':event.get('mode','offline replay'), 'location':location, 'location_basis':basis,
                   'external_contacted':False, 'delivery_status':'Local simulation only; not transmitted',
                   'identity_status':'Names are self-reported; no verified dispatcher or crew identity'}
        connection.execute('INSERT INTO simulated_service_requests VALUES (?,?,?,?,?,?)',
                           (request_id,event_id,request_type,now,'queued',json.dumps(payload,sort_keys=True)))
        connection.execute('INSERT INTO simulated_service_updates VALUES (?,?,?,?)', (request_id,'queued',requested_by,now))
    return request_id, True


def list_simulated_requests(database):
    if not Path(database).is_file():
        return []
    with closing(sqlite3.connect(database)) as connection, connection:
        response_schema(connection)
        rows = connection.execute('SELECT payload_json,created_at_utc,state FROM simulated_requests ORDER BY created_at_utc DESC,request_id').fetchall()
        rows += connection.execute('SELECT payload_json,created_at_utc,state FROM simulated_service_requests ORDER BY created_at_utc DESC,request_id').fetchall()
        updates = connection.execute('SELECT request_id,state,actor,received_at_utc FROM simulated_request_updates ORDER BY received_at_utc,state').fetchall()
        updates += connection.execute('SELECT request_id,state,actor,received_at_utc FROM simulated_service_updates ORDER BY received_at_utc,state').fetchall()
    requests = []
    for payload, created, state in rows:
        request = json.loads(payload)
        request.update(created_at_utc=created,state=state,
            history=[{'state':step,'actor':actor,'received_at_utc':received} for key,step,actor,received in updates if key==request['request_id']])
        request['history'].sort(key=lambda step: ('queued','accepted','completed').index(step['state']))
        requests.append(request)
    requests.sort(key=lambda item:(item['created_at_utc'],item['request_id']),reverse=True)
    return requests


def advance_simulation(database, request_id, target_state, actor):
    actor = actor_name(actor)
    expected = {'accepted':'queued', 'completed':'accepted'}
    if target_state not in expected:
        raise ValueError('Choose acceptance or completion for the simulation.')
    if not Path(database).is_file():
        raise ValueError('Simulation database is missing.')
    with closing(sqlite3.connect(database)) as connection, connection:
        response_schema(connection)
        connection.execute('BEGIN IMMEDIATE')
        row = connection.execute('SELECT state FROM simulated_requests WHERE request_id=?', (request_id,)).fetchone()
        service_request = False
        if row is None:
            row = connection.execute('SELECT state FROM simulated_service_requests WHERE request_id=?', (request_id,)).fetchone()
            service_request = row is not None
        if row is None:
            raise ValueError('Simulated request does not exist.')
        if row[0] == target_state:
            return False
        if row[0] != expected[target_state]:
            raise ValueError('Complete the simulation steps in order: queued, accepted, completed.')
        if service_request:
            connection.execute('UPDATE simulated_service_requests SET state=? WHERE request_id=?', (target_state,request_id))
            connection.execute('INSERT INTO simulated_service_updates VALUES (?,?,?,?)', (request_id,target_state,actor,utc_now()))
        else:
            connection.execute('UPDATE simulated_requests SET state=? WHERE request_id=?', (target_state,request_id))
            connection.execute('INSERT INTO simulated_request_updates VALUES (?,?,?,?)', (request_id,target_state,actor,utc_now()))
    return True
