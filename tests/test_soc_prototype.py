from contextlib import closing

import pytest

from app import create_app
from app.database import connect
from tests.auth_support import login


class OfflineFixtureProvider:
    name='gemini-native'
    model='fixture-model'
    identity='fixture-provider'
    timeout=1
    def analyze(self,features):
        raise AssertionError('The presentation test must not call a provider')


@pytest.fixture
def soc(tmp_path):
    root=tmp_path/'shared';root.mkdir()
    app=create_app({'TESTING':True,'FILES_ROOT':root,'DATABASE':tmp_path/'events.sqlite3',
                    'MODEL_PATH':tmp_path/'missing-model.joblib',
                    'ADMIN_PASSWORD':'soc-prototype-secret','AI_EXPLANATION_ADAPTER':OfflineFixtureProvider()})
    client=app.test_client();login(client,password='soc-prototype-secret')
    yield app,client
    app.extensions['recovery_mail'].close();app.extensions['ai_explanations'].close()


def dashboard(client):
    return client.get('/dashboard').get_data(as_text=True)


def test_soc_shell_uses_local_assets_and_real_disabled_state(soc):
    _,client=soc;html=dashboard(client)
    assert 'KHÔNG GIAN SOC' in html and 'TRUNG TÂM VẬN HÀNH BẢO MẬT' in html
    assert 'AI cục bộ' in html and 'Không khả dụng' in html
    assert 'Gemini API' in html and 'Đã tắt' in html
    for asset in ('/static/css/tokens.css','/static/css/soc-shell.css','/static/js/soc-shell.js'):
        assert asset in html and client.get(asset).status_code==200


def test_gemini_header_state_machine_uses_latest_sidecar_result(soc):
    app,client=soc;service=app.extensions['ai_explanations'];service.set_enabled(True)
    assert 'Đã cấu hình · chưa kiểm tra' in dashboard(client)
    with service._connect() as db:
        db.execute("INSERT INTO cache VALUES('one',1,'success','{}')")
        db.execute("INSERT INTO analyses VALUES(1,1,'one','success','{}')")
        db.execute("INSERT INTO provenance VALUES(1,'gemini-native','fixture-model')")
    assert 'Đã kết nối' in dashboard(client)
    with service._connect() as db:
        db.execute("INSERT INTO cache VALUES('two',2,'timeout',NULL)")
        db.execute("INSERT INTO analyses VALUES(2,2,'two','timeout',NULL)")
        db.execute("INSERT INTO provenance VALUES(2,'gemini-native','fixture-model')")
    assert 'Không khả dụng' in dashboard(client)


def test_public_shell_does_not_expose_management_status(soc):
    _,client=soc
    client.get('/logout')  # GET cannot mutate the session.
    html=client.get('/').get_data(as_text=True)
    assert 'id="sidebar"' not in html and 'soc-engine-status' not in html


def test_not_configured_state_is_explicit(tmp_path):
    root=tmp_path/'shared';root.mkdir()
    app=create_app({'TESTING':True,'FILES_ROOT':root,'DATABASE':tmp_path/'events.sqlite3',
                    'MODEL_PATH':tmp_path/'missing.joblib','ADMIN_PASSWORD':'soc-prototype-secret'})
    client=app.test_client();login(client,password='soc-prototype-secret')
    assert 'Chưa cấu hình' in dashboard(client)
    client.set_cookie('cgs_locale', 'en')
    assert 'Not configured' in dashboard(client)
    app.extensions['recovery_mail'].close();app.extensions['ai_explanations'].close()
