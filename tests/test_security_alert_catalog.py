from flask import Flask, abort
import pytest

from app import create_app
from app.alert_messages import CATALOG, alert_message, event_alert_codes
from app.database import insert_log, paginated_logs
from auth_support import login


@pytest.fixture
def app(tmp_path):
    root = tmp_path / 'vault'
    root.mkdir()
    app = create_app({'TESTING': True, 'DATABASE': tmp_path / 'events.db', 'FILES_ROOT': root,
                      'ADMIN_PASSWORD': 'test-only-secret'})
    for code in (403, 404, 429, 500, 503):
        app.add_url_rule(f'/fixture/{code}', f'fixture_{code}', lambda code=code: abort(code))
    yield app
    app.extensions['recovery_mail'].close()


@pytest.mark.parametrize('code', sorted(CATALOG))
def test_catalog_has_complete_distinct_translations(code):
    flask = Flask(__name__)
    translations = []
    for language in ('vi', 'en'):
        with flask.test_request_context(headers={'Cookie': f'cgs_locale={language}'}):
            message = alert_message(code)
            assert message['code'] == code
            assert message['severity'] != 'CRITICAL'
            translations.append(tuple(message[field] for field in ('title', 'description', 'recommendation')))
    assert all(vi and en and vi != en for vi, en in zip(*translations))


@pytest.mark.parametrize(('action', 'source', 'label', 'reason', 'expected'), [
    ('BLOCK', 'ips_policy', 'benign', 'Truy cập ngoài thư mục cho phép', ['PT-004', 'IPS-001', 'IPS-003', 'AI-002']),
    ('BLOCK', 'ips_policy', 'error', 'fixture', ['IPS-002', 'AI-005']),
    ('BLOCK', 'ids_enforcement', 'suspicious', 'fixture', ['IDS-001', 'AI-001']),
    ('BLOCK', 'authorization', 'unavailable', 'fixture', ['PT-008']),
    ('ALLOW', 'path_policy', 'benign', 'fixture', ['IPS-004', 'AI-002']),
    ('MISS', 'filesystem', 'unavailable', 'fixture', []),
])
def test_independent_decision_and_ai_codes(action, source, label, reason, expected):
    assert event_alert_codes({'action': action, 'ml_label': label, 'reason': reason}, source) == expected


@pytest.mark.parametrize('code', [403, 404, 429, 500, 503])
def test_public_error_is_bilingual_and_generic(app, code):
    client = app.test_client()
    bodies = []
    for language in ('vi', 'en'):
        client.set_cookie('cgs_locale', language)
        response = client.get(f'/fixture/{code}')
        assert response.status_code == code
        bodies.append(response.get_data(as_text=True))
        assert f'lang="{language}"' in bodies[-1]
        assert f'HTTP {code}' in bodies[-1]
    assert bodies[0] != bodies[1]


def test_admin_event_codes_persist_and_details_escape_metadata(app):
    db = app.config['DATABASE']
    event_id = insert_log(db, 'localhost', 'Example <reference>', .12, 'benign', 'BLOCK', 403,
                          'Example <reason>', 1, decision_source='ips_policy', policy_code='PT-006')
    url = f'/dashboard/events/{event_id}'
    client = app.test_client()
    assert client.get(url).status_code in (302, 403)
    login(client)
    for language in ('vi', 'en'):
        client.set_cookie('cgs_locale', language)
        page = client.get(url).get_data(as_text=True)
        assert 'PT-006' in page and 'IPS-003' in page
        assert 'Example &lt;reference&gt;' in page and 'Example &lt;reason&gt;' in page
        assert 'Example <reference>' not in page and 'Example <reason>' not in page
    event = paginated_logs(db)['items'][0]
    assert event['alert_codes'] == ['PT-006', 'IPS-003', 'AI-002']
    assert event['reason'] == 'Example <reason>'


def test_missing_file_page_exposes_only_a_reference(app):
    client = app.test_client()
    response = client.get('/download', query_string={'path': 'private-fixture-name.txt'})
    body = response.get_data(as_text=True)
    assert response.status_code == 404 and 'Mã tham chiếu' in body
    assert 'private-fixture-name.txt' not in body
    assert str(app.config['FILES_ROOT']) not in body


def test_local_startup_without_external_worker(app, tmp_path):
    client = app.test_client()
    login(client)
    assert client.get('/dashboard').status_code == 200
    assert client.get('/dashboard/gemini-intelligence').status_code == 404
    assert client.post('/dashboard/ai-analysis/settings').status_code == 404
    assert 'ai_explanations' not in app.extensions
    assert not (tmp_path / 'ai_explanations.sqlite3').exists()

def test_threat_logs_preview_and_filtered_csv(app):
    from auth_support import csrf

    db = app.config['DATABASE']
    one = insert_log(db, '127.0.0.1', 'matching <file>.txt', .2, 'benign', 'BLOCK', 403,
                     'The policy recorded <metadata>.', 1, decision_source='ips_policy')
    insert_log(db, '127.0.0.1', 'other.txt', .1, 'benign', 'ALLOW', 200,
               'Allowed', 1, decision_source='path_policy')
    client = app.test_client()
    assert client.get('/dashboard/threat-logs?q=matching').status_code in (302, 403)
    login(client)
    url = '/dashboard/threat-logs?q=matching'
    page = client.get(url).get_data(as_text=True)
    assert 'matching &lt;file&gt;.txt' in page and 'recorded &lt;metadata&gt;' in page
    assert f'data-event-url="/dashboard/events/{one}"' in page and 'id="event-drawer"' in page
    assert 'other.txt' not in page
    response = client.post('/dashboard/logs/export', data={
        'csrf_token': csrf(client, url), 'scope': 'threat_logs', 'query': 'matching',
        'action': 'BLOCK', 'source': 'ips_policy',
    })
    assert response.status_code == 200
    assert b'matching <file>.txt' in response.data and b'other.txt' not in response.data

def test_local_download_and_model_startup_without_outbound_network(tmp_path, monkeypatch):
    import os
    import socket

    for name in list(os.environ):
        if name.startswith('AI_EXPLANATION_') or name in {'GEMINI_API_KEY', 'GOOGLE_API_KEY', 'OPENAI_API_KEY'}:
            monkeypatch.delenv(name)
    attempts = []

    def deny_connect(_socket, address):
        attempts.append(address)
        raise AssertionError('Unexpected outbound network connection')

    monkeypatch.setattr(socket.socket, 'connect', deny_connect)
    files = tmp_path / 'files'
    files.mkdir()
    (files / 'local.txt').write_bytes(b'local fixture')
    app = create_app({'TESTING': True, 'DATABASE': tmp_path / 'events.sqlite3', 'FILES_ROOT': files,
                      'ACCOUNT_SMTP_HOST': ''})
    try:
        client = app.test_client()
        assert client.get('/health').get_json()['model_status'] in {'ready', 'unavailable'}
        response = client.get('/download', query_string={'path': 'local.txt'})
        assert response.status_code == 200 and response.data == b'local fixture'
        assert not attempts
    finally:
        app.extensions['recovery_mail'].close()
