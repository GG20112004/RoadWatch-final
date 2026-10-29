"""Human-operated local simulation UI, with explicit separation from dispatch."""
import streamlit as st

from shared.camera_locations import validate_location
from shared.simulated_response import create_simulated_request, list_simulated_requests, advance_simulation, recommended_services


def request_form(database, event):
    st.divider()
    st.write('**Police / ambulance alert simulation**')
    st.caption('Local test only. No phone call, SMS, ambulance booking or emergency-service contact occurs.')
    if not event['acknowledgement']:
        st.info('Acknowledge the candidate review above to unlock the simulation form.')
        return
    classification = st.selectbox('Reviewed incident category', ['Use detected incident type','Reviewer suspects mugging','Possible fall','Suspected fight','Suspected accident','Suspected restricted-zone intrusion'],key=f"route_category_{event['event_id']}")
    override_type = None if classification == 'Use detected incident type' else classification
    category = override_type or event['incident_type']
    confirmed = st.checkbox('I am assigning this category manually after reviewing the context',key=f"route_confirm_{event['event_id']}") if override_type else False
    if override_type:
        st.caption('Manual classification is recorded separately. The detector has not identified mugging or this replacement category.')
    medical = st.checkbox('Also request medical assistance in this simulation',key=f"medical_{event['event_id']}",value=False)
    try:
        services = recommended_services(category,medical)
    except ValueError as error:
        st.info(str(error))
        return
    service = st.selectbox('Service for this simulated alert',services,key=f"service_{event['event_id']}")
    st.caption('Recommended demo destinations: '+', '.join(services)+'. Create each destination separately when both are needed.')
    existing = next((request for request in list_simulated_requests(database) if request['event_id']==event['event_id'] and request['request_type']==service), None)
    if existing:
        st.success(f"Local {service} simulation request: {existing['state'].title()}")
        st.caption('See Emergency simulation for the local request timeline. No responder has been contacted.')
        return
    location = event.get('location')
    with st.form(f"request_{event['event_id']}_{service}"):
        requested_by = st.text_input('Your name for this simulation', value=event['acknowledgement']['reviewer'], max_chars=80)
        if location:
            st.write('Configured camera landmark:', location['label'])
            override = None
        else:
            label = st.text_input('Simulation location / landmark', max_chars=120, placeholder='Demo Road Junction')
            lat = st.text_input('Simulation latitude (optional)')
            lon = st.text_input('Simulation longitude (optional)')
            override = (label, lat, lon)
            st.caption('This location belongs to the test request. It does not establish where the recorded incident occurred.')
        submitted = st.form_submit_button('Create simulated ambulance request' if service=='ambulance' else 'Create simulated police alert', type='primary')
    if submitted:
        try:
            location_override = validate_location(*override) if override else None
            _, created = create_simulated_request(database,event['event_id'],requested_by,location_override,
                request_type=service,reviewed_type=override_type,classification_confirmed=confirmed,medical_needed=medical)
            st.session_state['review_message'] = 'Simulation request saved locally. Nobody was contacted.' if created else 'This candidate already has a simulation request.'
            st.rerun()
        except ValueError as error:
            st.error(str(error))


def response_queue(database):
    st.subheader('Emergency simulation')
    st.info('SIMULATION ONLY — local police and ambulance test records. Accepted and completed do not represent real dispatch or arrival.')
    requests = list_simulated_requests(database)
    queued, accepted, completed = st.columns(3)
    queued.metric('Queued · simulation', sum(request['state']=='queued' for request in requests))
    accepted.metric('Accepted · simulation', sum(request['state']=='accepted' for request in requests))
    completed.metric('Completed · simulation', sum(request['state']=='completed' for request in requests))
    if not requests:
        st.caption('Select a candidate in Incident queue, acknowledge review and create a simulated police or ambulance alert.')
        return
    for request in requests:
        with st.container(border=True):
            st.write(f"**{request['request_type'].title()} simulation · {request['state'].title()}**")
            st.caption('Routing category: '+request.get('reviewed_incident_type',request['incident_type']))
            st.write('Camera:', request['camera_id'])
            st.write('Location / landmark:', request['location']['label'])
            coordinates = request['location']
            if coordinates['latitude'] is not None:
                st.caption(f"Configured coordinates: {coordinates['latitude']}, {coordinates['longitude']}")
            st.caption(request['location_basis'])
            st.caption(f"Source: {request['incident_mode']} · saved at {request['created_at_utc']} (UTC)")
            st.caption('Self-reported names; no authenticated dispatcher or crew identity.')
            st.dataframe(request['history'], hide_index=True, width='stretch')
            if request['state'] != 'completed':
                target = 'accepted' if request['state']=='queued' else 'completed'
                with st.form(f"advance_{request['request_id']}"):
                    actor = st.text_input('Name for this simulation step', max_chars=80)
                    submitted = st.form_submit_button('Simulate acceptance' if target=='accepted' else 'Simulate completion')
                if submitted:
                    try:
                        advance_simulation(database, request['request_id'], target, actor)
                        st.session_state['review_message'] = f'Simulation marked {target}. No external action occurred.'
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
            st.caption(f"Simulation request ID: {request['request_id']}")
