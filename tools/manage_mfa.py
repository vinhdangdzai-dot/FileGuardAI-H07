"""Local recovery of an Admin factor; never disables the requirement to enroll MFA."""
import argparse
from contextlib import closing
from getpass import getpass
from pathlib import Path
import secrets
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.account_store import audit, effective_role, identity, PRIVILEGED, subject_for, take_rate
from app.database import connect, init_db
from app.passwords import check_password_hash


def recover(database, username, password):
    if not Path(database).is_file():
        raise ValueError('Existing account database is required')
    init_db(database)
    username = identity(username)
    if not take_rate(database, 'mfa_console_recovery', username, 5, 300):
        raise ValueError('Recovery rate limited')
    with closing(connect(database)) as db:
        row = db.execute('SELECT * FROM auth_users WHERE username=?', (username,)).fetchone()
    valid = bool(row and row['active'] and effective_role(row) in PRIVILEGED
                 and len(password) <= 128 and check_password_hash(row['password_hash'], password))
    with closing(connect(database)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        fresh = db.execute('SELECT * FROM auth_users WHERE username=?', (username,)).fetchone()
        valid = valid and fresh == row
        if valid:
            target = subject_for(row)
            db.execute('UPDATE auth_mfa SET enabled=0,version=? WHERE subject=?', (secrets.token_urlsafe(32), target))
            db.execute('UPDATE auth_backup_codes SET used=1 WHERE subject=?', (target,))
            db.execute('UPDATE auth_sessions SET revoked=1 WHERE subject=?', (target,))
            db.execute('UPDATE auth_mfa_challenges SET used=1 WHERE subject=?', (target,))
            audit(db, 'local', effective_role(row), 'mfa_console_recovery:' + target)
        else:
            audit(db, 'local', 'anonymous', 'mfa_console_recovery_failed')
    if not valid:
        raise ValueError('Cannot verify an active Admin account')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--account', default='admin', help='Admin username')
    parser.add_argument('--database', type=Path, default=ROOT / 'instance/events.sqlite3')
    args = parser.parse_args()
    print('Local operator identity must be verified. Back up SQLite and the separate MFA keyring first.')
    if input('Type RESET MFA to revoke this Admin factor and require enrollment again: ') != 'RESET MFA':
        return 1
    try:
        recover(args.database, args.account, getpass('Current Admin password: '))
    except (ValueError, OSError):
        print('Recovery rejected. Restore the appropriate backup or check account/permissions.')
        return 1
    print('Factor revoked; accounts, password hashes and logs preserved. Next login requires new TOTP enrollment.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
