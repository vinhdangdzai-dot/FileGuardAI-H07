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
    app.extensions['ai_explanations'].close()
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


def test_gemini_without_provider_describes_unavailability(app):
    client = app.test_client()
    login(client)
    client.set_cookie('cgs_locale', 'en')
    response = client.get('/dashboard/gemini-intelligence')
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'Gemini analysis is currently unavailable.' in body
    assert 'Intrusion detection and prevention remain operational.' not in body
