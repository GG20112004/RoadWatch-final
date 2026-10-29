"""Login gate, idle timeout, sidebar user and role-controlled Access log page.
A local demo access gate with an audit trail on this laptop — not enterprise authentication."""
from datetime import date
import os

import pandas as pd
import streamlit as st

from dashboard import auth
from shared.session_timeout import is_expired
from shared.audit_anchor import anchor_log_head, verify_log_anchor

SESSION_KEY = 'roadwatch_auth'
LAST_SECTION = 'roadwatch_last_section'
JUST_LOGGED_OUT = 'roadwatch_just_logged_out'
LAST_ACTIVITY = 'roadwatch_last_activity_utc'
# Two-step sign-in (28 Oct 2026): the code box appears only after a correct password, and only for a user with MFA.
# Holds the username and the time step 1 passed; never the password. Expires after PENDING_MFA_SECONDS.
PENDING_MFA = 'roadwatch_pending_mfa'
PENDING_MFA_SECONDS = 120
# After Log out, reload the browser page once so nothing from the dashboard layout (tab headers, hidden media
# elements kept alive by auto-refreshing panels) stays in the same tab; a fresh load shows only the sign-in form.
RELOAD_SCRIPT = '<script>window.parent.location.reload();</script>'


def _idle_timeout_minutes():
    try:
        minutes = int(os.environ.get('ROAD_SESSION_IDLE_MINUTES', '15'))
        return minutes if minutes > 0 else 15
    except (TypeError, ValueError):
        return 15


def current_user():
    return st.session_state.get(SESSION_KEY)


def render_login_gate():
    """Return the signed-in user; otherwise show the login form and stop the page."""
    user = current_user()
    if user:
        now = auth.utc_now()
        if is_expired(st.session_state.get(LAST_ACTIVITY), now, _idle_timeout_minutes()):
            auth.record('logout', user['username'], True, detail='idle timeout')
            st.session_state.pop(SESSION_KEY, None)
            st.session_state.pop(LAST_SECTION, None)
            st.session_state.pop(LAST_ACTIVITY, None)
            user = None
            st.error('Session expired, please sign in again')
        else:
            # This is the top-level app rerun. The one-second live chart is a Streamlit fragment
            # and reruns only its own body, so it does not keep the authenticated session alive.
            st.session_state[LAST_ACTIVITY] = now
            return user
    if st.session_state.pop(JUST_LOGGED_OUT, False):
        import streamlit.components.v1 as components
        components.html(RELOAD_SCRIPT, height=0)
    st.title('🚦 RoadWatch — sign in')
    try:
        users = auth.load_users()
    except (OSError, ValueError) as error:
        st.error(f'Could not read the users file: {error}')
        st.stop()
    if users is None:
        st.error('No users are set up yet. On this laptop, run **.\\scripts\\set_login.ps1** to add a user '
                 '(username, password, role admin, operator, auditor or viewer), then refresh this page.')
        st.stop()
    pending = st.session_state.get(PENDING_MFA)
    if pending and (auth.utc_now() - pending['since']).total_seconds() > PENDING_MFA_SECONDS:
        st.session_state.pop(PENDING_MFA, None)
        pending = None
        st.error('The code step timed out. Sign in again.')
    if pending:
        username = pending['username']
        st.info(f'Password accepted for **{username}**. Enter the 6-digit code from your authenticator app.')
        with st.form('roadwatch_mfa'):
            totp_code = st.text_input('Authenticator code', type='password', max_chars=6)
            submitted = st.form_submit_button('Verify code', type='primary')
            back = st.form_submit_button('Back')
        if back:
            st.session_state.pop(PENDING_MFA, None)
            st.rerun()
        if submitted:
            role, message = auth.complete_mfa_login(username, totp_code, users)
            if role:
                _sign_in(username, role)
            if 'locked' in message:
                st.session_state.pop(PENDING_MFA, None)
            st.error(message)
    else:
        with st.form('roadwatch_login'):
            username = st.text_input('Username', max_chars=40)
            password = st.text_input('Password', type='password')
            submitted = st.form_submit_button('Sign in', type='primary')
        if submitted:
            role, message = auth.password_step(username, password, users)
            if role == auth.MFA_NEEDED:
                st.session_state[PENDING_MFA] = {'username': username, 'since': auth.utc_now()}
                st.rerun()
            if role:
                _sign_in(username, role)
            st.error(message)
    st.caption('Local demo access gate with an access record on this laptop — not enterprise authentication. '
               f'A username is locked for {auth.LOCK_SECONDS} s after {auth.LOCK_AFTER} wrong attempts.')
    st.stop()


def _sign_in(username, role):
    st.session_state.pop(PENDING_MFA, None)
    st.session_state[SESSION_KEY] = {'username': username, 'role': role}
    st.session_state[LAST_ACTIVITY] = auth.utc_now()
    st.session_state.pop(LAST_SECTION, None)
    st.rerun()


def render_sidebar_user(user):
    with st.sidebar:
        st.write(f"Signed in as **{user['username']}** ({user['role']})")
        if st.button('Log out', key='roadwatch_logout', width='stretch'):
            auth.record('logout', user['username'], True)
            st.session_state.pop(SESSION_KEY, None)
            st.session_state.pop(LAST_SECTION, None)
            st.session_state.pop(LAST_ACTIVITY, None)
            st.session_state[JUST_LOGGED_OUT] = True
            st.rerun()
        st.divider()


def record_section_view(user, section, is_open):
    """Record once each time the user opens a section that shows footage or evidence."""
    if is_open and st.session_state.get(LAST_SECTION) != section:
        auth.record('view', user['username'], True, section=section)
        st.session_state[LAST_SECTION] = section
    elif not is_open and st.session_state.get(LAST_SECTION) == section:
        st.session_state.pop(LAST_SECTION, None)


def render_access_log(user):
    if not auth.check_permission(user.get('role'), user.get('username'), 'view_access_log'):
        st.error('Only admin and auditor users can view the access log.')
        return
    st.subheader('Access log')
    st.caption('A local record kept on this laptop (storage/access_log.sqlite3). The app only appends to it — there are '
               'no edit or delete buttons — but anyone with access to the file can change it. It never contains passwords '
               'or password hashes. Times are UTC.')
    names = auth.usernames()
    a, b, c = st.columns([1.2, 1, 1])
    who = a.selectbox('Username', ['All'] + names, key='access_log_user')
    day_from = b.date_input('From (UTC)', value=None, key='access_log_from')
    day_to = c.date_input('To (UTC)', value=None, key='access_log_to')
    rows = auth.records(None if who == 'All' else who, day_from if isinstance(day_from, date) else None,
                        day_to if isinstance(day_to, date) else None)
    frame = pd.DataFrame(rows, columns=['UTC time', 'Username', 'Event', 'Success', 'Section', 'Detail'])
    st.dataframe(frame, hide_index=True, width='stretch')
    if st.button('Verify log integrity', key='verify_access_log_chain'):
        if not auth.check_permission(user.get('role'), user.get('username'), 'verify_log'):
            st.error('Your role cannot verify the access log.')
        else:
            result = auth.verify_chain()
            if result['ok']:
                st.success(f"Log integrity verified: {result['checked']} chained row(s), "
                           f"{result['legacy_rows']} legacy row(s).")
            else:
                st.error(f"Log integrity check failed at row id {result['first_bad_id']} "
                         f"({result['checked']} chained row(s) checked).")
    head = auth.chain_head()
    st.caption(f"Chain head: `{head['head_hash'] or 'no chained rows'}` — {head['row_count']} total row(s).")
    anchor_col, verify_col = st.columns(2)
    if user.get('role') == 'admin':
        if anchor_col.button('Anchor log on blockchain', key='anchor_audit_log'):
            try:
                receipt = anchor_log_head()
            except Exception as error:
                st.error(f'Audit log anchor unconfirmed: {error}')
            else:
                st.success('Audit log head anchor receipt saved or reused.')
                st.caption(f"Transaction: `{receipt.get('transaction_hash', 'unavailable')}`")
    else:
        anchor_col.caption('Only admins can anchor the access log.')
    if verify_col.button('Verify log against blockchain', key='verify_audit_log_anchor'):
        if not auth.check_permission(user.get('role'), user.get('username'), 'verify_log'):
            st.error('Blockchain verification unconfirmed: your role cannot verify the access log.')
        else:
            result = verify_log_anchor()
            if result['state'] == 'verified':
                st.success(f"Log anchor verified on the local blockchain through {result['row_count']} row(s).")
            elif result['state'] == 'log_tampered':
                st.error(f"Log integrity failed: the anchored prefix through row count {result['row_count']} "
                         'does not match the on-chain head.')
            elif result['state'] == 'not_anchored':
                st.error('No audit-log anchor was found; verification unconfirmed.')
            else:
                st.error(f"Blockchain verification unconfirmed: {result.get('message', 'local chain unavailable')} ")
    st.download_button('Download CSV', frame.to_csv(index=False).encode('utf-8'), file_name='roadwatch-access-log.csv',
                       mime='text/csv', key='access_log_csv')
    digest = auth.file_sha256()
    st.caption(f"{len(frame)} record(s) shown. SHA-256 of the access log file right now: `{digest or 'no file yet'}` — "
               'note it down to compare later; it changes whenever a new record is added.')
