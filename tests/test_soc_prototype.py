from contextlib import closing

import pytest

from app import create_app
from app.database import connect
from tests.auth_support import login


@pytest.fixture
def soc(tmp_path):
    root=tmp_path/'shared';root.mkdir()
    app=create_app({'TESTING':True,'FILES_ROOT':root,'DATABASE':tmp_path/'events.sqlite3',
                    'MODEL_PATH':tmp_path/'missing-model.joblib',
                    'ADMIN_PASSWORD':'soc-prototype-secret'})
    client=app.test_client();login(client,password='soc-prototype-secret')
    yield app,client
    app.extensions['recovery_mail'].close()


def dashboard(client):
    return client.get('/dashboard').get_data(as_text=True)


def test_soc_shell_uses_local_assets_and_real_disabled_state(soc):
    _,client=soc;html=dashboard(client)
    assert 'id="sidebar"' in html and 'SECURITY OPERATIONS' in html and 'TRUNG TÂM VẬN HÀNH BẢO MẬT' in html
    assert 'AI cục bộ' in html and 'Không khả dụng' in html
    assert 'Gemini API' not in html
    for asset in ('/static/css/tokens.css','/static/css/soc-shell.css','/static/js/soc-shell.js'):
        assert asset in html and client.get(asset).status_code==200


def test_public_shell_does_not_expose_management_status(soc):
    _,client=soc
    client.get('/logout')  # GET cannot mutate the session.
    html=client.get('/').get_data(as_text=True)
    assert 'id="sidebar"' not in html and 'soc-engine-status' not in html
