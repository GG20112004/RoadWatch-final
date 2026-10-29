"""Add or update a RoadWatch dashboard user in storage/auth.json (Claude, 25 Oct 2026).

Asks for a username, a password (hidden, entered twice) and a role (admin, operator, auditor or viewer). MFA is
optional (-Mfa enrols an authenticator app); with ROAD_REQUIRE_MFA=1, admin and operator accounts require it.
Run via: .\\scripts\\set_login.ps1 [-Mfa]
"""
from getpass import getpass
import argparse
import os
import sys
import tempfile

from dashboard import auth
from dashboard.auth import ROLES, auth_path, set_user


def main():
    parser = argparse.ArgumentParser(description='Add or update a RoadWatch dashboard user.')
    parser.add_argument('--mfa', action='store_true', help='Enroll an authenticator app before saving the user.')
    args = parser.parse_args()
    print(f'RoadWatch login setup - users file: {auth_path()}')
    username = input('Username: ').strip()
    role = input(f'Role ({" or ".join(ROLES)}): ').strip().lower()
    existing_users = auth.load_users() or {}
    if role in auth.mfa_required_roles() and not args.mfa and not existing_users.get(username, {}).get('totp_secret'):
        print('Admin and operator accounts require MFA. Run this command again with --mfa. Nothing was changed.')
        return 1
    password = getpass('Password (hidden, at least 8 characters): ')
    if getpass('Repeat password: ') != password:
        print('Passwords did not match. Nothing was changed.')
        return 1
    secret = None
    last_counter = None
    try:
        if args.mfa:
            secret = auth.generate_totp_secret()
            uri = auth.totp_uri(username, secret)
            fd, qr_path = tempfile.mkstemp(prefix='roadwatch-mfa-', suffix='.png')
            os.close(fd)
            import qrcode
            qrcode.make(uri).save(qr_path)
            print('Scan this enrollment URI in Google Authenticator:')
            print(uri)
            print(f'Enrollment QR image: {qr_path}')
            code = getpass('Enter the current 6-digit authenticator code to confirm enrollment: ').strip()
            last_counter = auth.totp_counter_for_code(secret, code, now=auth.utc_now(), valid_window=1)
            if last_counter is None:
                print('Authenticator code was not valid. Nothing was changed.')
                return 1
        set_user(username, password, role, totp_secret=secret, last_totp_counter=last_counter)
    except (ValueError, OSError, ImportError) as error:
        print(f'{error} Nothing was changed.')
        return 1
    finally:
        password = None  # drop the reference; it is never printed or written in plain text
    print(f'Saved user "{username}" with role "{role}". Restart or refresh the dashboard to sign in.')
    if args.mfa:
        print('The enrollment code was consumed; wait for the next authenticator code before signing in.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
