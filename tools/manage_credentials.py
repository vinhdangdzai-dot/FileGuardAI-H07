"""Prompt locally for a password and persist ONLY its salted Argon2id hash."""
import argparse
from datetime import datetime, timezone
from getpass import getpass
import os
from pathlib import Path
import shutil
import sqlite3
import uuid
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.credential_store import credential_lock, atomic_hash_write
from app.passwords import password_hash


def store_password(password, path):
    if len(password) < 6 or len(password) > 128:
        raise ValueError('Use a password from 6 to 128 characters')
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with credential_lock(path):
        if path.exists():
            history = path.parent / 'credential_history'
            history.mkdir(exist_ok=True)
            shutil.copy2(path, history / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid.uuid4().hex + '.hash'))
        atomic_hash_write(path, password_hash(password))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role', choices=('admin', 'auditor'), default='admin')
    args = parser.parse_args()
    database = ROOT / 'instance' / 'events.sqlite3'
    if database.is_file():
        from contextlib import closing
        with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
            columns = {row[1] for row in db.execute('PRAGMA table_info(auth_users)')}
            if 'legacy_subject' in columns and db.execute(
                    'SELECT 1 FROM auth_users WHERE legacy_subject=?', (f'legacy:{args.role}',)).fetchone():
                raise SystemExit('This account uses SQLite. Change its password in the account UI.')
    password = getpass('New password (6-128 characters): ')
    if password != getpass('Confirm password: '):
        raise SystemExit('Confirmation does not match')
    store_password(password, ROOT / 'instance' / (args.role + '_password.hash'))
    print('Bootstrap hash saved. SQLite imports it on first startup.')
