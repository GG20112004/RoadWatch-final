"""Local demo access gate and access record for the RoadWatch dashboard (Claude, 25 Oct 2026).

This is NOT enterprise authentication. Users live in storage/auth.json on this laptop (salted PBKDF2-SHA256 hashes, no
plain passwords); the access record is a local SQLite file. Anyone with access to these files can change them. The app
itself only appends to the record (database triggers refuse updates and deletes made through it).
Passwords are never logged, printed or stored in plain text; the access record never holds a password or password hash.
"""
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from shared.rbac import ROLES, can

ROOT = Path(__file__).resolve().parents[1]
ITERATIONS = 310_000
LOCK_AFTER = 5          # wrong attempts in a row
LOCK_SECONDS = 30
EVENTS = ('login', 'failed_login', 'logout', 'lockout', 'view', 'denied')
MFA_REQUIRED_ROLES = frozenset({'admin', 'operator'})  # enforced only when ROAD_REQUIRE_MFA is on (see mfa_enforced)
MFA_NEEDED = 'mfa_needed'  # password_step result: right password and the user has MFA, so ask for the code next
SECTIONS = ('Live monitor', 'Alerts and evidence', 'Demo mode')
CHAIN_GENESIS = '0' * 64
_MFA_STATE_LOCK = threading.RLock()


def _row_digest(prev_hash, row_id, utc, username, event, success, section, detail):
    """Hash pipe-delimited canonical JSON scalars so arbitrary text stays unambiguous."""
    fields = [prev_hash, str(int(row_id)), utc, username, event, int(success), section, detail]
    payload = '|'.join(json.dumps(value, ensure_ascii=False, separators=(',', ':')) for value in fields)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def auth_path():
    return Path(os.environ.get('ROAD_DEMO_AUTH', str(ROOT / 'storage/auth.json')))


def log_path():
    return Path(os.environ.get('ROAD_DEMO_ACCESS_LOG', str(ROOT / 'storage/access_log.sqlite3')))


def utc_now():
    return datetime.now(timezone.utc)


def mfa_enforced():
    """Demo setting (28 Oct 2026): admin/operator accounts MUST have MFA only when ROAD_REQUIRE_MFA is 1/true/yes/on.
    Off by default for demos. Users who have MFA enrolled always need their code, whatever this setting says."""
    return os.environ.get('ROAD_REQUIRE_MFA', '').strip().lower() in ('1', 'true', 'yes', 'on')


def mfa_required_roles():
    return MFA_REQUIRED_ROLES if mfa_enforced() else frozenset()


def has_mfa(users, username):
    return bool(((users or {}).get(username) or {}).get('totp_secret'))


# ---------------------------------------------------------------- users

def hash_password(password, salt=None, iterations=ITERATIONS):
    salt = bytes.fromhex(salt) if salt else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, iterations)
    return {'algorithm': 'pbkdf2_sha256', 'iterations': iterations, 'salt': salt.hex(), 'hash': digest.hex()}


def load_users(path=None):
    """Users dict, or None if auth.json does not exist yet."""
    path = Path(path) if path else auth_path()
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    users = data.get('users') if isinstance(data, dict) else None
    if not isinstance(users, dict):
        raise ValueError('auth.json is not in the expected format. Run scripts/set_login.ps1 again.')
    return users


def clean_username(username):
    return ''.join(ch for ch in str(username) if ch.isprintable())[:100]


def set_user(username, password, role, path=None, totp_secret=None, last_totp_counter=None):
    """Add or update one user. Never stores or returns the password."""
    path = Path(path) if path else auth_path()
    username = str(username).strip()
    if not username or len(username) > 40 or clean_username(username) != username:
        raise ValueError('Use a username of 1 to 40 printable characters.')
    if role not in ROLES:
        raise ValueError(f'Role must be one of {", ".join(ROLES)}.')
    if len(password) < 8:
        raise ValueError('Use a password of at least 8 characters.')
    users = load_users(path) or {}
    prior = users.get(username, {})
    user_record = {'role': role, **hash_password(password),
                   'updated_utc': utc_now().isoformat(timespec='seconds')}
    secret = totp_secret if totp_secret is not None else prior.get('totp_secret')
    if secret:
        # Constructing a TOTP validates that the supplied base32 secret is usable.
        _pyotp().TOTP(secret)
        user_record['totp_secret'] = secret
        if last_totp_counter is not None:
            last_counter = last_totp_counter
        elif totp_secret is None:
            last_counter = prior.get('last_totp_counter')
        else:
            last_counter = None
        if last_counter is not None:
            user_record['last_totp_counter'] = int(last_counter)
    users[username] = user_record
    _write_users(users, path)
    return role


def _write_users(users, path=None):
    path = Path(path) if path else auth_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps({'users': users}, indent=2), encoding='utf-8')
    temporary.replace(path)


def _consume_totp_counter(username, counter, users, path=None):
    """Atomically persist a one-time counter so simultaneous sessions cannot replay it."""
    path = Path(path) if path else auth_path()
    with _MFA_STATE_LOCK:
        latest = load_users(path) or users
        user_record = latest.get(username)
        if not user_record:
            return False
        last_counter = user_record.get('last_totp_counter')
        if last_counter is not None and counter <= int(last_counter):
            return False
        user_record['last_totp_counter'] = counter
        _write_users(latest, path)
        if username in users:
            users[username]['last_totp_counter'] = counter
        return True


def _pyotp():
    import pyotp
    return pyotp


def generate_totp_secret():
    return _pyotp().random_base32()


def totp_uri(username, secret):
    return _pyotp().TOTP(secret).provisioning_uri(name=username, issuer_name='RoadWatch')


def totp_counter_for_code(secret, code, now=None, valid_window=1):
    """Return the matching TOTP counter within the accepted window, or None."""
    if not isinstance(code, str) or len(code) != 6 or not code.isdigit():
        return None
    now = now or utc_now()
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    totp = _pyotp().TOTP(secret)
    try:
        if not totp.verify(code, for_time=now, valid_window=valid_window):
            return None
        current = totp.timecode(now)
        # Prefer the current step if a rare six-digit collision occurs across adjacent steps.
        offsets = [0] + [offset for offset in range(-valid_window, valid_window + 1) if offset]
        for offset in offsets:
            if hmac.compare_digest(totp.at(now, counter_offset=offset), code):
                return current + offset
    except (TypeError, ValueError):
        return None
    return None


def verify_totp_code(secret, code, now=None, last_counter=None, valid_window=1):
    """Validate a code and reject a TOTP counter that was already consumed."""
    counter = totp_counter_for_code(secret, code, now=now, valid_window=valid_window)
    return counter is not None and (last_counter is None or counter > int(last_counter))


_DUMMY = hash_password('not-a-real-password', salt='00' * 16)


def verify(users, username, password):
    """Role if the password is right, else None. Unknown users still pay the hashing cost (no timing hint)."""
    record = (users or {}).get(username)
    stored = record or _DUMMY
    candidate = hash_password(password, stored['salt'], stored['iterations'])['hash']
    if record and hmac.compare_digest(candidate, record['hash']) and record.get('role') in ROLES:
        return record['role']
    return None


# ---------------------------------------------------------------- access record

def connect(path=None):
    path = Path(path) if path else log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=30)
    # Serialize first-time setup too, so simultaneous Streamlit sessions cannot race ALTER TABLE.
    db.execute('BEGIN IMMEDIATE')
    db.execute('''CREATE TABLE IF NOT EXISTS access_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, utc TEXT NOT NULL, username TEXT NOT NULL,
        event TEXT NOT NULL, success INTEGER NOT NULL, section TEXT, detail TEXT)''')
    columns = {row[1] for row in db.execute('PRAGMA table_info(access_log)')}
    for name in ('prev_hash', 'row_hash'):
        if name not in columns:
            db.execute(f'ALTER TABLE access_log ADD COLUMN {name} TEXT')
    db.execute("""CREATE TRIGGER IF NOT EXISTS access_log_no_update BEFORE UPDATE ON access_log
        BEGIN SELECT RAISE(ABORT, 'access log is append-only'); END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS access_log_no_delete BEFORE DELETE ON access_log
        BEGIN SELECT RAISE(ABORT, 'access log is append-only'); END""")
    db.commit()
    return db


@contextmanager
def _open(path=None):
    """Open, commit and always CLOSE the log (an unclosed SQLite file stays locked on Windows)."""
    db = connect(path)
    try:
        yield db
        db.commit()
    finally:
        db.close()


def record(event, username, success, section=None, detail=None, now=None, path=None):
    if event not in EVENTS:
        raise ValueError('Unknown access event.')
    when = (now or utc_now()).astimezone(timezone.utc).isoformat(timespec='seconds')
    with _open(path) as db:
        db.execute('BEGIN IMMEDIATE')
        prev_hash = db.execute('SELECT row_hash FROM access_log WHERE row_hash IS NOT NULL ORDER BY id DESC LIMIT 1').fetchone()
        prev_hash = prev_hash[0] if prev_hash else CHAIN_GENESIS
        row_id = db.execute('''SELECT MAX(
            COALESCE((SELECT seq FROM sqlite_sequence WHERE name='access_log'), 0),
            COALESCE((SELECT MAX(id) FROM access_log), 0)) + 1''').fetchone()[0]
        values = (when, clean_username(username), event, int(bool(success)), section, detail)
        row_hash = _row_digest(prev_hash, row_id, *values[:5], values[5])
        db.execute('''INSERT INTO access_log (id, utc, username, event, success, section, detail, prev_hash, row_hash)
                      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''', (row_id, *values, prev_hash, row_hash))


def check_permission(role, username, action, path=None):
    """Authorize an action; append a denied event when the role lacks permission."""
    if can(role, action):
        return True
    record('denied', username or 'unknown', False, detail=action, path=path)
    return False


def verify_chain(path=None):
    """Recompute all chained rows; NULL hashes are legacy rows and are skipped."""
    with _open(path) as db:
        rows = db.execute('SELECT id, utc, username, event, success, section, detail, prev_hash, row_hash '
                          'FROM access_log ORDER BY id').fetchall()
    previous = CHAIN_GENESIS
    checked = 0
    legacy_rows = 0
    for row in rows:
        row_id, utc, username, event, success, section, detail, prev_hash, row_hash = row
        if prev_hash is None and row_hash is None:
            legacy_rows += 1
            continue
        expected = _row_digest(previous, row_id, utc, username, event, success, section, detail)
        checked += 1
        if prev_hash != previous or row_hash != expected:
            head_hash = next((item[8] for item in reversed(rows) if item[8] is not None), None)
            return {'ok': False, 'checked': checked, 'first_bad_id': row_id,
                    'head_hash': head_hash, 'legacy_rows': legacy_rows}
        previous = row_hash
    return {'ok': True, 'checked': checked, 'first_bad_id': None,
            'head_hash': previous if checked else None, 'legacy_rows': legacy_rows}


def chain_head(path=None):
    with _open(path) as db:
        head, count = db.execute('''SELECT
            (SELECT row_hash FROM access_log WHERE row_hash IS NOT NULL ORDER BY id DESC LIMIT 1),
            (SELECT COUNT(*) FROM access_log)''').fetchone()
    return {'head_hash': head, 'row_count': count}


def records(username=None, day_from=None, day_to=None, path=None):
    """Newest first. day_from/day_to are dates (inclusive, UTC)."""
    query, args = 'SELECT utc, username, event, success, section, detail FROM access_log WHERE 1=1', []
    if username:
        query += ' AND username = ?'; args.append(username)
    if day_from:
        query += ' AND utc >= ?'; args.append(day_from.isoformat())
    if day_to:
        query += ' AND utc < ?'; args.append(day_to.isoformat() + 'T23:59:59.999')
    with _open(path) as db:
        rows = db.execute(query + ' ORDER BY id DESC', args).fetchall()
    return [{'UTC time': r[0], 'Username': r[1], 'Event': r[2], 'Success': bool(r[3]), 'Section': r[4] or '',
             'Detail': r[5] or ''} for r in rows]


def usernames(path=None):
    with _open(path) as db:
        return [r[0] for r in db.execute('SELECT DISTINCT username FROM access_log ORDER BY username')]


def file_sha256(path=None):
    path = Path(path) if path else log_path()
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def _events(username, path):
    with _open(path) as db:
        return db.execute('SELECT utc, event, success, detail FROM access_log WHERE username = ? AND event IN '
                          "('login', 'failed_login', 'lockout') ORDER BY id", (clean_username(username),)).fetchall()


def locked_seconds(username, now=None, path=None):
    """Seconds left on a lockout for this username (0 if not locked)."""
    now = now or utc_now()
    lockouts = [datetime.fromisoformat(t) for t, e, _, _ in _events(username, path) if e == 'lockout']
    if not lockouts:
        return 0
    left = LOCK_SECONDS - (now - lockouts[-1]).total_seconds()
    return max(0, int(left + 0.999))


def failures_in_a_row(username, path=None):
    count = 0
    for _, event, success, detail in _events(username, path):
        if event == 'failed_login' and not success and detail != 'locked':  # attempts during a lockout don't count
            count += 1
        elif event in ('login', 'lockout'):
            count = 0  # a success or a completed lockout starts a new count
    return count


def attempt_login(username, password, users=None, now=None, path=None, totp_code=None, users_path=None):
    """(role or None, message). MFA codes and secrets are never written to the access log."""
    users = load_users() if users is None else users
    left = locked_seconds(username, now, path)
    if left:
        record('failed_login', username, False, detail='locked', now=now, path=path)
        return None, f'Too many wrong attempts. Try again in {left} s.'
    return _finish_login(username, verify(users, username, password), users, now, path, totp_code, users_path)


def password_step(username, password, users=None, now=None, path=None, users_path=None):
    """Step 1 of the two-step sign-in form (28 Oct 2026). Returns (MFA_NEEDED, message) when the password is right
    and the user has MFA enrolled: nothing is recorded yet, and the form then asks for the code (complete_mfa_login).
    Every other case is exactly attempt_login without a code (success, wrong password, lockout, MFA required)."""
    users = load_users() if users is None else users
    left = locked_seconds(username, now, path)
    if left:
        record('failed_login', username, False, detail='locked', now=now, path=path)
        return None, f'Too many wrong attempts. Try again in {left} s.'
    role = verify(users, username, password)  # hashed once in every case (no timing hint about MFA users)
    if role and has_mfa(users, username):
        return MFA_NEEDED, 'Password accepted. Enter the code from your authenticator app.'
    return _finish_login(username, role, users, now, path, None, users_path)


def complete_mfa_login(username, totp_code, users=None, now=None, path=None, users_path=None):
    """Step 2: only for a username whose password_step returned MFA_NEEDED in this session. Same code checks,
    replay protection, access-log records and lockout as attempt_login."""
    users = load_users() if users is None else users
    left = locked_seconds(username, now, path)
    if left:
        record('failed_login', username, False, detail='locked', now=now, path=path)
        return None, f'Too many wrong attempts. Try again in {left} s.'
    role = users[username].get('role') if has_mfa(users, username) and users[username].get('role') in ROLES else None
    return _finish_login(username, role, users, now, path, totp_code, users_path)


def _finish_login(username, role, users, now, path, totp_code, users_path):
    """role = the verified role (or None). Applies the MFA rules, records the result and the lockout."""
    detail = None
    matched_counter = None
    if role:
        user_record = users[username]
        secret = user_record.get('totp_secret')
        if role in mfa_required_roles() and not secret:
            role = None
            detail = 'mfa_required'
        elif secret:
            matched_counter = totp_counter_for_code(secret, totp_code, now=now, valid_window=1)
            last_counter = user_record.get('last_totp_counter')
            if matched_counter is None or (last_counter is not None and matched_counter <= int(last_counter)):
                role = None
                detail = 'invalid_mfa'
    if role:
        if matched_counter is not None:
            try:
                consumed = _consume_totp_counter(username, matched_counter, users, users_path)
            except OSError:
                record('failed_login', username, False, detail='mfa_state_save_failed', now=now, path=path)
                return None, 'Could not update MFA state. Please try again.'
            if not consumed:
                role = None
                detail = 'invalid_mfa'
        if role:
            record('login', username, True, detail=role, now=now, path=path)
            return role, 'Signed in.'
    record('failed_login', username, False, detail=detail, now=now, path=path)
    if failures_in_a_row(username, path) >= LOCK_AFTER:
        record('lockout', username, False, detail=f'{LOCK_SECONDS} s after {LOCK_AFTER} wrong attempts', now=now, path=path)
        return None, f'Too many wrong attempts. This username is locked for {LOCK_SECONDS} s.'
    if detail == 'mfa_required':
        return None, 'MFA is required for this role. Run user setup with --mfa.'
    if detail == 'invalid_mfa':
        return None, 'Wrong username, password, or authentication code.'
    return None, 'Wrong username or password.'
