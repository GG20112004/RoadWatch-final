"""Test reviewed replay -> local ambulance simulation in an isolated database."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile

from shared.incidents import persist_events
from shared.review import acknowledge
from shared.simulated_response import create_simulated_request, list_simulated_requests, advance_simulation

ROOT = Path(__file__).resolve().parents[1]


def main():
    source_database = ROOT/'storage/incidents.sqlite3'
    with closing(sqlite3.connect(source_database.resolve().as_uri()+'?mode=ro',uri=True)) as connection:
        rows = connection.execute('SELECT payload_json FROM incidents ORDER BY event_id').fetchall()
    events = [json.loads(row[0]) for row in rows]
    event = next((event for event in events if event['incident_type']=='Suspected accident' and event.get('mode')=='offline replay'),None)
    if event is None:
        raise RuntimeError('No replay accident candidate. Run run_incident_demo.ps1 first.')
    with tempfile.TemporaryDirectory(prefix='road-response-check-') as directory:
        database = Path(directory)/'incidents.sqlite3'
        persist_events(database,[event])
        try:
            create_simulated_request(database,event['event_id'],'Demo reviewer',{'label':'Demo Road Junction'})
        except ValueError as error:
            if not str(error).startswith('Acknowledge'):
                raise
        else:
            raise AssertionError('Unreviewed candidate must not create a request.')
        acknowledge(database,event['event_id'],'Demo reviewer')
        request_id, created = create_simulated_request(database,event['event_id'],'Demo reviewer',{'label':'Demo Road Junction'})
        _, duplicate = create_simulated_request(database,event['event_id'],'Repeat click',{'label':'Changed location'})
        advance_simulation(database,request_id,'accepted','Demo dispatcher')
        advance_simulation(database,request_id,'completed','Demo crew')
        request = list_simulated_requests(database)[0]
        result = {'test':'Reviewed replay to simulated ambulance workflow; isolated database',
                  'source_event_mode':event['mode'],'created_once':created,
                  'duplicate_prevented':not duplicate,'state':request['state'],
                  'timeline':[step['state'] for step in request['history']],
                  'location':request['location']['label'],'external_contacted':request['external_contacted'],
                  'production_database_modified':False,
                  'limitations':'Local simulation only. No real ambulance, phone call, SMS or dispatch. Candidate acknowledgement does not confirm an accident or injury.'}
        assert result['created_once'] and result['duplicate_prevented'] and result['timeline']==['queued','accepted','completed']
    output = ROOT/'storage/simulated_response_check.json'
    output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
    print('Results:',output.relative_to(ROOT))


if __name__=='__main__':
    main()
