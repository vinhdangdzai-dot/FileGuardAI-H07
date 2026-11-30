from contextlib import closing
from csv import DictReader
from io import BytesIO, StringIO
import re
import secrets
import sqlite3

import pyotp
import pytest
from openpyxl import load_workbook
from werkzeug.security import generate_password_hash

from app import create_app
from app.database import connect, init_db, insert_log
from app.mfa import digest
from app.mfa_keys import KeyRing
from tests.auth_support import csrf, login

PASSWORD = 'isolated-upgrade-password'


@pytest.fixture
def settings(tmp_path):
    return dict(TESTING=True, CSRF_ENABLED=True, SECRET_KEY=secrets.token_hex(32),
                ADMIN_PASSWORD=PASSWORD, MODEL_PATH=tmp_path/'missing.joblib',
                FILES_ROOT=tmp_path/'files', DATABASE=tmp_path/'events.sqlite3')


def submit(client, path, **data):
    return client.post(path, data={**data, 'csrf_token': csrf(client)})


def test_import_retains_totp_backup_hash_and_previous_records(settings):
    path = settings['DATABASE']
    init_db(path)
    original = generate_password_hash(PASSWORD, method='pbkdf2:sha256:1000')
    hash_file = path.with_name('admin_password.hash')
    hash_file.write_text(original, encoding='utf8')
    keyring = KeyRing(path.with_name('mfa_keys.json'), None, False)
    secret = pyotp.random_base32()
    encrypted = keyring.encrypt('legacy:admin', secret)
    backup = secrets.token_hex(16)
    insert_log(path, '127.0.0.1', 'historical.txt', None, 'unavailable', 'MISS', 404, 'missing', 0.2)
    with closing(connect(path)) as db, db:
        db.execute("INSERT INTO auth_mfa VALUES ('legacy:admin',?,'old-factor-version',-1,1)", (encrypted,))
        db.execute("INSERT INTO auth_backup_codes VALUES (?,'legacy:admin',0)", (digest('legacy:admin:'+backup),))
    app = create_app(settings)
    with closing(connect(path)) as db:
        root = db.execute("SELECT * FROM auth_users WHERE username='admin'").fetchone()
        assert root['password_hash'] == original and root['is_super'] == 1
        assert root['display_name'] == 'Đặng Hữu Vinh'
        assert db.execute('SELECT requested_path FROM access_logs').fetchone()[0] == 'historical.txt'
        assert db.execute('SELECT seed_cipher FROM auth_mfa').fetchone()[0] == encrypted

    client = app.test_client()
    missing = submit(client, '/login', password=PASSWORD)
    wrong_user = submit(client, '/login', username="x' OR 1=1--", password=PASSWORD)
    wrong_password = submit(client, '/login', username='admin', password='wrong-password')
    assert missing.status_code == wrong_user.status_code == wrong_password.status_code == 200
    assert b'login-feedback' in missing.data and missing.data == wrong_user.data == wrong_password.data
    assert client.get('/admin/accounts').status_code == 302
    assert submit(client, '/login', username='Admin', password=PASSWORD).location.endswith('/login/mfa')
    assert b'id="mfa-secret"' not in client.get('/login/mfa').data
    token = csrf(client, '/login/mfa')
    assert client.post('/login/mfa', data={'csrf_token':token, 'code':backup}).location.endswith('/dashboard')
    assert client.get('/admin/accounts').status_code == 200
    assert hash_file.read_text(encoding='utf8') == original
    restarted = create_app(settings)
    with closing(connect(path)) as db:
        assert db.execute("SELECT COUNT(*) FROM auth_users WHERE username='admin'").fetchone()[0] == 1
        assert db.execute("SELECT last_login_at FROM auth_users WHERE username='admin'").fetchone()[0]
        assert db.execute('SELECT used FROM auth_backup_codes').fetchone()[0] == 1
        assert db.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
    assert restarted is not None


def test_account_permissions_mutations_and_export(settings):
    app = create_app(settings)
    admin = app.test_client()
    login(admin, PASSWORD)
    manage = '/admin/accounts'
    user_password = 'isolated-user-password'
    assert admin.post(manage, data={'action':'create'}).status_code == 403
    assert submit(admin, manage, action='create', role='user', username='account-user',
                  current_password=PASSWORD, email='account-user@example.test',
                  display_name='<b>Thử nghiệm</b>', new_password=user_password,
                  confirm_password=user_password).status_code == 302
    with closing(connect(settings['DATABASE'])) as db:
        target = db.execute("SELECT id FROM auth_users WHERE username='account-user'").fetchone()[0]
        root = db.execute("SELECT id FROM auth_users WHERE username='admin'").fetchone()[0]
    assert b'&lt;b&gt;' in admin.get(manage+'?role=user&q=account-user').data
    assert submit(admin, manage, action='name', user_id=target, display_name='Người dùng đã sửa',
                  current_password=PASSWORD).status_code == 302
    assert 'Người dùng đã sửa'.encode() in admin.get(manage).data
    assert submit(admin, manage, action='lock', user_id=root, current_password=PASSWORD).status_code == 409
    with closing(connect(settings['DATABASE'])) as db, pytest.raises(sqlite3.IntegrityError):
        db.execute('DELETE FROM auth_users WHERE id=?', (root,))
    user = app.test_client()
    login(user, user_password, identifier='account-user')
    assert submit(user, manage, action='role', user_id=target, role='super_admin').status_code == 403
    assert submit(user, manage+'/export', kind='accounts', format='xlsx').status_code == 403
    assert submit(admin, manage, action='lock', user_id=target, current_password=PASSWORD).status_code == 302
    assert user.get('/account').status_code == 302
    assert login(user, user_password, identifier='account-user').status_code == 200
    assert submit(admin, manage, action='unlock', user_id=target, current_password=PASSWORD).status_code == 302
    assert login(user, user_password, identifier='account-user').status_code == 302
    new = 'new-isolated-user-password'
    assert submit(admin, manage, action='reset', user_id=target, current_password=PASSWORD,
                  new_password=new, confirm_password=new).status_code == 302
    assert user.get('/account').status_code == 302
    assert login(user, user_password, identifier='account-user').status_code == 200
    assert login(user, new, identifier='account-user').status_code == 302
    response = submit(admin, manage+'/export', format='xlsx', kind='accounts', role='user')
    report = load_workbook(BytesIO(response.data))
    rows = list(report['Chi tiết'].values)
    assert len(rows) == 2 and rows[1][1] == 'account-user'
    assert set(rows[0]).isdisjoint({'password_hash', 'email', 'legacy_subject', 'session_version', 'seed_cipher'})
    response = submit(admin, manage+'/export', format='csv', kind='audit')
    audit = list(DictReader(StringIO(response.data.decode('utf-8-sig'))))
    assert [r['action'] for r in audit] == ['reset','unlock','lock','name','create']
    assert user_password not in str(audit) and new not in str(audit)


def test_xlsx_sheet_filters_unicode_and_formula_safety(settings):
    app = create_app(settings)
    client = app.test_client()
    login(client, PASSWORD)
    for action, status, path in [('ALLOW', 200, 'tệp.txt'), ('BLOCK', 403, '=HYPERLINK("x")'), ('MISS', 404, 'missing')]:
        insert_log(settings['DATABASE'], '127.0.0.1', path, .825, 'suspicious', action, status, 'fixture', 1.25)
    url = '/dashboard/logs/export'
    response = submit(client, url, format='xlsx', scope='threat_logs', action='BLOCK')
    assert response.status_code == 200 and response.headers['Content-Disposition'].endswith('access_logs.xlsx')
    book = load_workbook(BytesIO(response.data))
    assert book.sheetnames == ['Tổng hợp', 'Chi tiết']
    assert book['Tổng hợp']['A1'].value == 'CANH GÁC SỐ'
    assert book['Tổng hợp']['B2'].value == 'Đặng Hữu Vinh'
    sheet = book['Chi tiết']
    assert sheet.freeze_panes == 'A2' and sheet.auto_filter.ref.endswith('2')
    assert sheet['D2'].value == '=HYPERLINK("x")' and sheet['D2'].data_type == 's'
    assert sheet['E2'].value == .825 and sheet['E2'].number_format == '0.000'
    assert sheet['G2'].fill.fgColor.rgb.endswith('FEE2E2')
    response = submit(client, url, format='xlsx', scope='threat_logs', selection='all', action='BLOCK')
    sheet = load_workbook(BytesIO(response.data))['Chi tiết']
    assert {row[6].value: row[6].fill.fgColor.rgb[-6:] for row in list(sheet.rows)[1:]} == {
        'ALLOW':'DCFCE7', 'BLOCK':'FEE2E2', 'NOT FOUND':'FEF3C7'}
    assert any(row[3]=='tệp.txt' for row in list(sheet.values)[1:])
    assert sheet['K2'].value == 1.25 and sheet['K2'].number_format == '0.000'
    response = submit(client, url, format='csv', scope='threat_logs', query='HYPERLINK')
    rows = list(DictReader(StringIO(response.data.decode('utf-8-sig'))))
    assert len(rows) == 1 and rows[0]['requested_path'].startswith("'=")


def test_user_optional_mfa_becomes_required_at_next_login(settings):
    app = create_app(settings)
    client = app.test_client()
    password = 'isolated-mfa-user-password'
    assert submit(client, '/register', username='mfa-user', display_name='MFA User',
                  email='mfa-user@example.test', password=password, confirm_password=password).status_code == 302
    assert login(client, password, identifier='mfa-user').status_code == 302
    assert submit(client, '/account/mfa', current_password=password).location.endswith('/login/mfa')
    page = client.get('/login/mfa')
    secret = re.search(rb'id="mfa-secret">([A-Z2-7]+)</code>', page.data)[1].decode()
    code = pyotp.TOTP(secret).at(app.extensions['mfa'].clock())
    result = client.post('/login/mfa', data={'code':code, 'csrf_token':csrf(client, '/login/mfa')})
    backup = re.search(rb'<li><code>([0-9a-f-]{35})</code></li>', result.data)[1].decode()
    submit(client, '/logout')
    assert submit(client, '/login', username='mfa-user', password=password).location.endswith('/login/mfa')
    assert client.get('/account').status_code == 302
    assert client.post('/login/mfa', data={'code':backup, 'csrf_token':csrf(client, '/login/mfa')}).location.endswith('/account')



def test_every_soc_export_reads_the_matching_sources(settings):
    from app.web import BASE
    app = create_app({**settings, 'MODEL_PATH': BASE/'artifacts/model.joblib'})
    client = app.test_client()
    login(client, PASSWORD)
    insert_log(settings['DATABASE'], '127.0.0.1', 'analyzed.txt', .912, 'suspicious',
               'BLOCK', 403, 'fixture', 1.5, decision_source='ips_policy')
    insert_log(settings['DATABASE'], '127.0.0.1', 'allowed.txt', .1, 'benign',
               'ALLOW', 200, 'fixture', 1.0)
    cases = [
        ('/dashboard/logs/export', {'scope':'alerts', 'priority':'high'}, 'last_event_id', 1),
        ('/dashboard/logs/export', {'scope':'ips'}, 'requested_path', 'analyzed.txt'),
        ('/dashboard/logs/export', {'scope':'ai_detection','ml_label':'suspicious'}, 'requested_path', 'analyzed.txt'),
        ('/dashboard/logs/export', {'scope':'security_events'}, 'actor_role', 'super_admin'),
        ('/dashboard/ai-training/export', {'kind':'dataset','label':'1'}, 'label', '1'),
        ('/dashboard/ai-training/export', {'kind':'v1'}, 'feature', 'length'),
        ('/dashboard/ai-training/export', {'kind':'evaluation'}, 'method', 'logistic_regression'),
    ]
    for route, form, column, expected in cases:
        result = submit(client, route, format='xlsx', **form)
        assert result.status_code == 200, form
        sheet = load_workbook(BytesIO(result.data), read_only=True)['Chi tiết']
        headers, *rows = list(sheet.values)
        assert expected in {row[headers.index(column)] for row in rows}, form
