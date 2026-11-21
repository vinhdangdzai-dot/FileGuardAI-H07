import hashlib
import csv
import re
from contextlib import closing
from unittest.mock import Mock

import pytest

from app import create_app
from app.account_store import register
from app.database import connect
from tests.auth_support import login

PASSWORD='automatic-ai-fixture'


class Predictor:
    def __init__(self,score=None,error=False):self.score=score;self.error=error;self.calls=0
    def predict_proba(self,rows):
        self.calls+=1
        if self.error:raise RuntimeError('fixture inference failure')
        return [[1-self.score,self.score] for _ in rows]


@pytest.fixture
def factory(tmp_path,monkeypatch):
    applications=[];counter=0
    def make(score=.1,mode='monitor',error=False,rate=30):
        nonlocal counter;counter+=1
        folder=tmp_path/str(counter);files=folder/'shared';files.mkdir(parents=True)
        (files/'safe.txt').write_bytes(b'SAFE-CONTENT')
        (folder/'outside.txt').write_bytes(b'OUTSIDE-SECRET')
        model=folder/'model.joblib';model.write_bytes(b'fixture')
        predictor=Predictor(score,error)
        monkeypatch.setattr('joblib.load',lambda path:predictor)
        app=create_app({'TESTING':True,'CSRF_ENABLED':True,'SECRET_KEY':'automatic-ai-test',
            'DATABASE':folder/'events.sqlite3','FILES_ROOT':files,'MODEL_PATH':model,
            'ADMIN_PASSWORD':PASSWORD,'AI_ENFORCEMENT_MODE':mode,'AI_ANALYZE_RATE_LIMIT':rate})
        register(app.config['DATABASE'],'reader','reader@example.test','Reader',PASSWORD,'local')
        applications.append(app)
        return app,app.test_client(),predictor
    yield make
    for app in applications:
        app.extensions['recovery_mail'].close();app.extensions['ai_explanations'].close()


def csrf(client,path='/'):
    return re.search(rb'name="csrf_token" value="([^"]+)"',client.get(path).data)[1].decode()


def api(client,path,token=None):
    headers={'X-CSRF-Token':token} if token else {}
    return client.post('/api/v1/analyze',json={'path':path},headers=headers)


def rows(app,sql):
    with closing(connect(app.config['DATABASE'])) as db:return [tuple(row) for row in db.execute(sql)]


def test_api_requires_authentication_csrf_and_rate_limits(factory):
    app,client,_=factory(rate=2)
    assert api(client,'safe.txt').status_code==401
    login(client,password=PASSWORD,identifier='reader')
    assert api(client,'safe.txt').status_code==403
    token=csrf(client)
    assert api(client,'safe.txt',token).status_code==200
    assert api(client,'safe.txt',token).status_code==200
    limited=api(client,'safe.txt',token)
    assert limited.status_code==429 and limited.json['error']=='rate_limited'


def test_monitor_mode_warns_without_false_positive_block_and_never_stores_raw_api_path(factory):
    app,client,predictor=factory(score=.99,mode='monitor')
    login(client,password=PASSWORD,identifier='reader');token=csrf(client)
    response=api(client,'safe.txt',token)
    assert response.status_code==200
    assert response.json['label']=='suspicious'
    assert response.json['action']=='ALLOW'
    assert response.json['decision_source']=='path_policy'
    assert response.json['enforcement_mode']=='monitor'
    assert response.json['warning'] and response.json['would_block']
    assert client.get('/download?path=safe.txt').status_code==200
    stored=rows(app,'SELECT path_digest,indicators_json,ml_label,action,decision_source FROM analysis_events')[0]
    assert stored[0]==hashlib.sha256(b'safe.txt').hexdigest() and 'safe.txt' not in stored[1]
    assert stored[2:]==('suspicious','ALLOW','path_policy') and predictor.calls==2


def test_ips_blocks_traversal_when_ids_misses(factory):
    app,client,_=factory(score=.01,mode='monitor')
    login(client,password=PASSWORD,identifier='reader');token=csrf(client)
    response=api(client,'../outside.txt',token)
    assert response.status_code==403 and response.json['label']=='benign'
    assert response.json['action']=='BLOCK' and response.json['decision_source']=='ips_policy'
    download=client.get('/download',query_string={'path':'../outside.txt'})
    assert download.status_code==403 and b'OUTSIDE-SECRET' not in download.data
    assert rows(app,'SELECT source FROM decision_sources ORDER BY event_id DESC LIMIT 1')==[('ips_policy',)]


def test_block_mode_can_add_denial_but_cannot_override_ips(factory):
    app,client,_=factory(score=.99,mode='block')
    login(client,password=PASSWORD,identifier='reader');token=csrf(client)
    response=api(client,'safe.txt',token)
    assert response.status_code==403 and response.json['decision_source']=='ids_enforcement'
    assert client.get('/download?path=safe.txt').status_code==403
    assert rows(app,'SELECT source FROM decision_sources')==[('ids_enforcement',)]
    # A policy violation remains an IPS decision, regardless of the high ML score.
    blocked=api(client,'../outside.txt',token)
    assert blocked.status_code==403 and blocked.json['decision_source']=='ips_policy'


def test_model_failure_does_not_disable_path_policy_or_valid_download(factory):
    app,client,_=factory(error=True,mode='block')
    login(client,password=PASSWORD,identifier='reader');token=csrf(client)
    valid=api(client,'safe.txt',token)
    assert valid.status_code==200 and valid.json['label']=='error' and valid.json['score'] is None
    assert client.get('/download?path=safe.txt').data==b'SAFE-CONTENT'
    attack=api(client,'%252e%252e%252foutside.txt',token)
    assert attack.status_code==403 and attack.json['decision_source']=='ips_policy'


def test_dashboard_reports_real_automation_rows_and_admin_only(factory):
    app,client,_=factory(score=.8)
    login(client,password=PASSWORD,identifier='reader');token=csrf(client)
    api(client,'safe.txt',token)
    assert client.get('/dashboard').status_code==403
    client.post('/logout',data={'csrf_token':token})
    login(client,password=PASSWORD,role='admin')
    page=client.get('/dashboard')
    assert page.status_code==200 and b'/api/v1/analyze' in page.data and b'#A1' in page.data


@pytest.mark.parametrize('value',[
    {'path':'safe.txt','extra':True},{'path':1},{},None,['safe.txt']])
def test_api_rejects_ambiguous_or_invalid_json(factory,value):
    app,client,_=factory();login(client,password=PASSWORD,identifier='reader');token=csrf(client)
    response=client.post('/api/v1/analyze',json=value,headers={'X-CSRF-Token':token})
    assert response.status_code==400


def test_reviewed_training_creates_isolated_candidate_without_touching_production(tmp_path):
    from ml.generate_dataset import create_rows
    from tools.train_reviewed_candidate import train_candidate
    source=tmp_path/'reviewed.csv';fields=['path','label','family','reviewed_by','reviewed_at']
    with source.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for row in create_rows(350):writer.writerow({**row,'reviewed_by':'security-reviewer','reviewed_at':'2026-11-21T00:00:00Z'})
    production=hashlib.sha256((__import__('pathlib').Path(__file__).parents[1]/'artifacts/model.joblib').read_bytes()).hexdigest()
    result=train_candidate(source,tmp_path/'candidate')
    assert result['candidate_only'] and result['production_model_unchanged']
    assert set(result['independent_test'])=={'accuracy','precision','recall','f1','confusion_matrix'}
    assert not result['split']['family_overlap'] and not result['split']['canonical_overlap']
    assert (tmp_path/'candidate/candidate_model.joblib').is_file()
    assert hashlib.sha256((__import__('pathlib').Path(__file__).parents[1]/'artifacts/model.joblib').read_bytes()).hexdigest()==production


def test_reviewed_training_rejects_missing_human_provenance(tmp_path):
    from tools.train_reviewed_candidate import train_candidate
    source=tmp_path/'unreviewed.csv'
    source.write_text('path,label,family\nsafe.txt,0,benign\n',encoding='utf-8')
    with pytest.raises(ValueError,match='provenance'):
        train_candidate(source,tmp_path/'candidate')
