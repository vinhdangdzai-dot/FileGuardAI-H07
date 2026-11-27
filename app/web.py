"""H07 Path Traversal Lab – Flask application factory."""
from __future__ import annotations

import json
import math
import os
import re
import secrets
import time
import csv
import io
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import (Flask, abort, flash, jsonify, redirect, render_template, request,
                   send_file, session, url_for)
from .passwords import check_password_hash, password_hash as hash_password, PasswordBusy
from werkzeug.middleware.proxy_fix import ProxyFix

from .database import (init_db, insert_log, recent_logs, summary, insert_security_event,
                       recent_security_events, failed_login_count)
from .auth import configure_auth, roles_required
from .log_filters import normalize_filters
from .vietnam_time import filter_bounds, vietnam_format
from .evaluation_results import validate_evaluation
from .ml_features import FEATURE_NAMES,extract_features
from .training_view import read_dataset, dataset_stats, dataset_page, inspect_models, evaluation_history
from .security import RejectedPath, list_allowed_files, open_authorized
from .documents import catalog, visibility, enforce, LoginRequired

BASE = Path(__file__).resolve().parent.parent


class AIEnforcementBlock(PermissionError):
    """A configured IDS blocking policy denied an otherwise safe path."""


def create_app(config=None):
    from .alert_messages import (alert_label, alert_message, analysis_status,
                                 event_alert_codes, http_message, localized_text)
    from .i18n import browser_messages, display_locale, translate

    app = Flask(__name__)
    app.jinja_env.globals.update(tr=translate, display_locale=display_locale, browser_messages=browser_messages,
                                 alert_label=alert_label, alert_message=alert_message,
                                 analysis_status=analysis_status, event_alert_codes=event_alert_codes,
                                 http_message=http_message, localized_text=localized_text,
                                 vietnam_format=vietnam_format)
    # Opt in only behind one trusted, header-overwriting reverse proxy.
    # ProxyFix counts hops; it does not authenticate the connecting peer.
    if os.environ.get('TRUST_PROXY') == '1':
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1,
                               x_host=0, x_port=0, x_prefix=0)
    app.config.update(
        SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE') == '1',
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=15),
        FILES_ROOT=BASE / 'shared_files',
        DATABASE=BASE / 'instance' / 'events.sqlite3',
        MODEL_PATH=BASE / 'artifacts' / 'model.joblib',
        EVALUATION_ROOT=BASE / 'docs' / 'evaluations',
        TRAINING_DATA_PATH=BASE / 'data/paths_synthetic.csv',
        EXPERIMENTAL_MODEL_PATH=BASE / 'docs/evaluations/20261116T154448Z_7a27a7/improved_model.joblib',
        ADMIN_PASSWORD=os.environ.get('ADMIN_PASSWORD'),
        ADMIN_PASSWORD_HASH=os.environ.get('ADMIN_PASSWORD_HASH'),
        AUDITOR_PASSWORD_HASH=os.environ.get('AUDITOR_PASSWORD_HASH'),
        MAX_CONTENT_LENGTH=32 * 1024,
        AI_ENFORCEMENT_MODE=os.environ.get('AI_ENFORCEMENT_MODE','monitor'),
        AI_BLOCK_THRESHOLD=os.environ.get('AI_BLOCK_THRESHOLD','0.5'),
        AI_ANALYZE_RATE_LIMIT=os.environ.get('AI_ANALYZE_RATE_LIMIT','30'),
    )
    if config:
        app.config.update(config)
    enforcement_mode=str(app.config['AI_ENFORCEMENT_MODE']).strip().lower()
    if enforcement_mode not in {'monitor','block'}:
        raise ValueError('AI_ENFORCEMENT_MODE must be monitor or block')
    try:
        block_threshold=float(app.config['AI_BLOCK_THRESHOLD'])
        analyze_rate_limit=int(app.config['AI_ANALYZE_RATE_LIMIT'])
    except (TypeError,ValueError):
        raise ValueError('Invalid AI enforcement numeric configuration') from None
    if not 0 <= block_threshold <= 1 or not 1 <= analyze_rate_limit <= 300:
        raise ValueError('AI enforcement configuration outside safe limits')
    if app.config.get('TESTING') and 'ADMIN_PASSWORD' not in (config or {}):
        app.config['ADMIN_PASSWORD'] = 'test-only-secret'
    private_base = Path(app.config['DATABASE']).parent if app.testing else BASE / 'instance'
    app.config.setdefault('ADMIN_HASH_FILE', private_base / 'admin_password.hash')
    app.config.setdefault('AUDITOR_HASH_FILE', private_base / 'auditor_password.hash')
    app.config.setdefault('MFA_KEY_FILE', (os.environ.get('ACCOUNT_MFA_KEY_FILE') if not app.testing else None) or Path(app.config['DATABASE']).parent/'mfa_keys.json')
    app.config.setdefault('MFA_KEYS',os.environ.get('ACCOUNT_MFA_KEYS') if not app.testing else None)

    app.config.setdefault('AI_EXPLANATION_DATABASE',Path(app.config['DATABASE']).parent/'ai_explanations.sqlite3')
    if Path(app.config['AI_EXPLANATION_DATABASE']).resolve()==Path(app.config['DATABASE']).resolve():
        raise ValueError('AI explanation sidecar must be separate from business database')
    root = Path(app.config['FILES_ROOT'])
    for private in (app.config['AI_EXPLANATION_DATABASE'],app.config['DATABASE'], app.config['MODEL_PATH'], app.config['TRAINING_DATA_PATH'],
                    app.config['EXPERIMENTAL_MODEL_PATH'], app.config['EVALUATION_ROOT'],
                    app.config.get('ADMIN_HASH_FILE', BASE / 'instance/admin_password.hash'),
                    app.config.get('AUDITOR_HASH_FILE', BASE / 'instance/auditor_password.hash'),app.config['MFA_KEY_FILE']):
        if Path(private).resolve().is_relative_to(root.resolve()):
            raise ValueError('Private logs, credentials and model must be outside FILES_ROOT')
    configure_auth(app, BASE)
    root.mkdir(parents=True, exist_ok=True)
    init_db(Path(app.config['DATABASE']))
    from .mfa import MFAService, MFARejected, MFARateLimited, Principal
    from .mfa_keys import MFACryptoError
    from .mfa_views import bp as mfa_blueprint
    app.extensions['mfa']=MFAService(app)
    app.register_blueprint(mfa_blueprint)

    @app.errorhandler(PasswordBusy)
    @app.errorhandler(MFACryptoError)
    def authentication_unavailable(error):
        app.logger.error('Authentication service temporarily unavailable')
        return render_template('error.html',code=503,message='Dịch vụ xác thực tạm thời không khả dụng. Vui lòng thử lại hoặc liên hệ quản trị.'),503

    @app.errorhandler(MFARateLimited)
    def mfa_throttled(error):
        return render_template('error.html',code=429,message='Thử xác thực quá nhiều lần. Vui lòng thử lại sau.'),429,{'Retry-After':'300'}

    @app.errorhandler(MFARejected)
    def mfa_rejected(error):
        session.clear()
        return redirect(url_for('login'))
    app.config.setdefault('ACCOUNT_REGISTER_LIMIT',5)
    app.config.setdefault('ACCOUNT_RESET_ORIGIN',os.environ.get('ACCOUNT_RESET_ORIGIN'))
    for name in ('HOST','FROM','USERNAME','PASSWORD'):
        app.config.setdefault('ACCOUNT_SMTP_'+name,os.environ.get('ACCOUNT_SMTP_'+name))
    try:smtp_port=int(os.environ.get('ACCOUNT_SMTP_PORT','587'))
    except ValueError:smtp_port=587
    app.config.setdefault('ACCOUNT_SMTP_PORT',smtp_port)
    app.config.setdefault('ACCOUNT_SMTP_SSL',os.environ.get('ACCOUNT_SMTP_SSL')=='1')
    from .account_mail import RecoveryMail
    from .account_views import bp as account_blueprint
    app.extensions['recovery_mail']=RecoveryMail(app)
    app.register_blueprint(account_blueprint)

    from .ai_explanations import ExplanationService, ChatCompletionProvider, GeminiProvider, GeminiNativeProvider
    adapter = app.config.get('AI_EXPLANATION_ADAPTER')
    api_key = os.environ.get('AI_EXPLANATION_API_KEY')
    model = os.environ.get('AI_EXPLANATION_MODEL')
    if adapter is None and not app.testing and api_key and model:
        try:
            provider_name=os.environ.get('AI_EXPLANATION_PROVIDER','openai-compatible')
            if provider_name in {'gemini','gemini-native'}:
                provider_class=GeminiNativeProvider if provider_name=='gemini-native' else GeminiProvider
                adapter=provider_class(api_key,model,os.environ.get('AI_EXPLANATION_TIMEOUT','20'),
                                       max_tokens=os.environ.get('AI_EXPLANATION_MAX_TOKENS','2048'))
            elif provider_name=='openai-compatible':
                adapter = ChatCompletionProvider(api_key,os.environ.get('AI_EXPLANATION_ENDPOINT','https://api.openai.com/v1/chat/completions'),model,os.environ.get('AI_EXPLANATION_TIMEOUT','3'))
            else:
                raise ValueError('Unsupported AI provider')
        except (ValueError,TypeError):
            app.logger.error('AI explanation provider configuration invalid; offline mode retained')
    try:
        call_limit = int(os.environ.get('AI_EXPLANATION_HOURLY_LIMIT','20'))
    except ValueError:
        call_limit = 20
    explanations = ExplanationService(app.config['AI_EXPLANATION_DATABASE'],adapter,limit=call_limit)
    app.extensions['ai_explanations'] = explanations

    predictor = None
    model_status = 'unavailable'
    model_path = Path(app.config['MODEL_PATH'])
    if model_path.exists():
        import joblib
        # Only load locally produced artifacts; joblib is pickle-based.
        try:
            predictor = joblib.load(model_path)
            if not callable(getattr(predictor, 'predict_proba', None)):
                raise ValueError('Artifact does not implement predict_proba')
            model_status = 'ready'
        except Exception:
            # AI is advisory: a broken local artifact must not disable the
            # independent file boundary. Never load untrusted pickle files.
            model_status = 'error'
            predictor = None
            app.logger.exception('Cannot load advisory ML artifact')

    @app.context_processor
    def global_ai_status():
        """Expose honest, read-only engine states to the shared application shell."""
        snapshot=explanations.snapshot()
        if not snapshot['configured']:
            gemini={'code':'not_configured','label':localized_text('Chưa cấu hình','Not configured'),'tone':'muted'}
        elif snapshot['unavailable']:
            gemini={'code':'degraded','label':localized_text('Không khả dụng','Unavailable'),'tone':'danger'}
        elif not snapshot['enabled']:
            gemini={'code':'disabled','label':localized_text('Đã tắt','Disabled'),'tone':'muted'}
        elif not snapshot['rows']:
            gemini={'code':'configured','label':localized_text('Đã cấu hình · chưa kiểm tra','Configured · unverified'),'tone':'warning'}
        elif snapshot['rows'][0]['status'] in {'success','cached'}:
            gemini={'code':'connected','label':localized_text('Đã kết nối','Connected'),'tone':'success'}
        elif snapshot['rows'][0]['status'] in {'pending','waiting'}:
            gemini={'code':'configured','label':localized_text('Đã cấu hình · chưa kiểm tra','Configured · unverified'),'tone':'warning'}
        else:
            gemini={'code':'degraded','label':localized_text('Không khả dụng','Unavailable'),'tone':'danger'}
        gemini.update(provider=snapshot['provider'],model=snapshot['model'])
        return {'global_ai_status':{
            'local':{'ready':predictor is not None,'label':localized_text('Sẵn sàng','Ready') if predictor is not None else alert_label('unavailable'),
                     'alert_code':{'ready':'AI-003','error':'AI-004'}.get(model_status)},
            'gemini':gemini}}

    def score_path(text):
        if len(text) > 4096:
            return None, 'skipped'
        if predictor is None:
            return None, ('error' if model_status == 'error' else 'unavailable')
        try:
            probability = float(predictor.predict_proba([extract_features(text)])[0][1])
            if not math.isfinite(probability) or not 0 <= probability <= 1:
                raise ValueError('Invalid probability')
            return probability, ('suspicious' if probability >= 0.5 else 'benign')
        except Exception:
            app.logger.exception('Advisory ML inference failed')
            return None, 'error'

    admin_required = roles_required('admin')

    @app.after_request
    def secure_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; style-src 'self'; "
            "script-src 'self'; "
            "img-src 'self' data:; object-src 'none'; base-uri 'self'; form-action 'self'"
        )
        return response

    def public_http_error(error):
        response = error.get_response()
        response.set_data(render_template('error.html', code=error.code))
        return response

    for code in (400, 401, 403, 404, 429, 500, 503):
        app.register_error_handler(code, public_http_error)

    @app.errorhandler(sqlite3.Error)
    def storage_error(error):
        app.logger.error('SQLite operation unavailable', exc_info=True)
        return render_template('error.html', code=503, message='Kho nhật ký tạm thời không khả dụng.'), 503

    @app.get('/')
    def index():
        documents=catalog(root,authenticated=session.get('role') in {'admin','auditor','user'})
        return render_template('index.html', files=[r['path'] for r in documents],
                               document_access={r['path']:r['visibility'] for r in documents},
                               model_ready=predictor is not None)

    @app.get('/download')
    def download():
        start = time.perf_counter()
        # Flask decodes query transport once. Preserve this value for AI/logs;
        # security rejects residual structural escapes without decoding again.
        raw = request.args.get('path', '')
        ids_start = time.perf_counter()
        score, ml_label = score_path(raw)
        ids_ms = (time.perf_counter() - ids_start) * 1000
        ips_start = time.perf_counter()
        ip = request.remote_addr or 'unknown'
        f = None
        context={'path_outcome':'rejected','visibility':'unknown','access_outcome':'not_applicable'}
        decision_source='ips_policy'
        policy_code = None
        authenticated=session.get('role') in {'admin','auditor','user'}
        try:
            if len(request.args.getlist('path')) != 1:
                raise RejectedPath('Yêu cầu phải có đúng một tham số path')
            context['visibility']=visibility(root,raw)
            context['path_outcome']='permitted'
            enforce(context['visibility'],authenticated)
            if enforcement_mode=='block' and score is not None and score >= block_threshold:
                raise AIEnforcementBlock('Yêu cầu bị chặn bởi chế độ thực thi IDS đã cấu hình.')
            context['access_outcome']='allowed'
            f = open_authorized(root, raw)
            context['visibility']=visibility(root,raw,f)
            enforce(context['visibility'],authenticated)
            context['access_outcome']='allowed'
            # We send an *already opened* file handle, never an unchecked path.
            response = send_file(f, as_attachment=True,
                                 download_name=raw.split('/')[-1],
                                 mimetype='application/octet-stream')
            response.call_on_close(f.close)
            action, status, reason = 'ALLOW', 200, 'Nằm trong thư mục cho phép'
            decision_source='path_policy'
        except AIEnforcementBlock as exc:
            if f is not None:f.close();f=None
            action,status,reason='BLOCK',403,str(exc)
            decision_source='ids_enforcement'
        except LoginRequired as exc:
            if f is not None:f.close();f=None
            context['access_outcome']='login_required'
            action,status,reason='BLOCK',403,str(exc)
            decision_source='authorization'
        except (RejectedPath, PermissionError) as exc:
            if f is not None:
                f.close()
            action, status, reason = 'BLOCK', 403, (str(exc) if isinstance(exc,RejectedPath) else 'Không được phép truy cập tệp theo chính sách.')
            decision_source='ips_policy'
            context['path_outcome']='rejected'
            policy_code = getattr(exc, 'alert_code', None)
        except (FileNotFoundError, NotADirectoryError):
            if f is not None:f.close()
            context['path_outcome']='missing'
            action, status, reason = 'MISS', 404, 'Không tìm thấy tệp'
            decision_source='filesystem'
        except OSError:
            if f is not None:f.close()
            action, status, reason = 'BLOCK', 403, 'Yêu cầu không thể truy cập'
            decision_source='ips_policy'
            context['path_outcome']='rejected'
        except sqlite3.Error:
            if f is not None:f.close()
            raise
        ips_ms = (time.perf_counter() - ips_start) * 1000
        total_ms = (time.perf_counter() - start) * 1000
        try:
            event_id = insert_log(app.config['DATABASE'], ip, raw, score, ml_label,
                       action, status, reason, total_ms, context=context,
                       timing={'ids_ms':ids_ms,'ips_ms':ips_ms,'total_ms':total_ms},
                       decision_source=decision_source, policy_code=policy_code)
        except (sqlite3.Error, ValueError):
            if f is not None:
                f.close()
            app.logger.exception('Cannot persist access event; file response withheld')
            return render_template('error.html', code=503, message='Không thể ghi nhật ký. Vui lòng thử lại sau.'), 503
        try:
            if context['access_outcome']!='login_required':
                explanations.submit(event_id,raw,action,ml_label=='suspicious',display_locale())
        except Exception:
            # Supplementary processing must never withhold or alter the file response.
            pass
        if action != 'ALLOW':
            return render_template('error.html', code=status, event_id=event_id,
                                   login_required=decision_source == 'authorization',
                                   download_denied=action == 'BLOCK'), status
        return response

    @app.post('/api/v1/analyze')
    def analyze_path_api():
        role=session.get('role')
        if role not in {'admin','auditor','user'}:
            return jsonify(error='authentication_required'),401
        from .account_store import take_rate
        subject=str(session.get('user_id') or ('legacy:'+role))
        ip=request.remote_addr or 'unknown'
        if not take_rate(app.config['DATABASE'],'api_analyze',subject+':'+ip,analyze_rate_limit,60):
            return jsonify(error='rate_limited'),429,{'Retry-After':'60'}
        payload=request.get_json(silent=True)
        if not isinstance(payload,dict) or set(payload)!={'path'} or not isinstance(payload.get('path'),str):
            return jsonify(error='invalid_request'),400
        raw=payload['path']
        started=time.perf_counter()
        score,label=score_path(raw)
        action,status,reason,source='ALLOW',200,'Đường dẫn hợp lệ theo chính sách phân tích.','path_policy'
        try:
            access=visibility(root,raw)
            enforce(access,True)
        except LoginRequired:
            action,status,reason,source='BLOCK',403,'Không đủ quyền truy cập tài liệu hạn chế.','authorization'
        except (RejectedPath,PermissionError) as exc:
            action,status,reason,source='BLOCK',403,str(exc) if isinstance(exc,RejectedPath) else 'Vi phạm chính sách đường dẫn.','ips_policy'
        if action=='ALLOW' and enforcement_mode=='block' and score is not None and score>=block_threshold:
            action,status,reason,source='BLOCK',403,'Bị chặn bởi chế độ thực thi IDS đã cấu hình.','ids_enforcement'
        from .ai_explanations import safe_features
        indicators=safe_features(raw,action,label=='suspicious')
        duration=(time.perf_counter()-started)*1000
        from .database import insert_analysis_event
        try:
            event_id=insert_analysis_event(app.config['DATABASE'],ip,role,request.path,raw,indicators,
                                           score,label,action,status,reason,source,enforcement_mode,duration)
        except (sqlite3.Error,ValueError):
            app.logger.exception('Cannot persist API analysis event')
            return jsonify(error='audit_unavailable'),503
        return jsonify(event_id=event_id,label=label,score=score,action=action,reason=reason,
                       decision_source=source,enforcement_mode=enforcement_mode,
                       threshold=block_threshold,warning=label=='suspicious',
                       would_block=bool(score is not None and score>=block_threshold)),status

    @app.route('/login', methods=['GET','POST'])
    def login():
        if request.method == 'POST':
            ip = request.remote_addr or 'unknown'
            since = (datetime.now(timezone.utc) - timedelta(seconds=app.config['LOGIN_WINDOW_SECONDS'])).isoformat(timespec='seconds')
            if failed_login_count(app.config['DATABASE'], ip, since) >= app.config['LOGIN_MAX_FAILURES']:
                insert_security_event(app.config['DATABASE'], ip, 'anonymous', 'login_throttled')
                return 'Thử đăng nhập quá nhiều lần. Vui lòng thử lại sau.', 429, {'Retry-After': str(app.config['LOGIN_WINDOW_SECONDS'])}
            identifier=request.form.get('identifier','').strip()
            if identifier:
                from .account_store import authenticate,take_rate,identity,find
                candidate=find(app.config['DATABASE'],identifier=identifier) if len(identifier)<=254 else None
                rate_identity=candidate['username'] if candidate else identity(identifier)
                if len(identifier)>254 or not take_rate(app.config['DATABASE'],'login_identity',rate_identity,5,300):
                    insert_security_event(app.config['DATABASE'],ip,'anonymous','login_throttled')
                    return 'Thử đăng nhập quá nhiều lần. Vui lòng thử lại sau.',429,{'Retry-After':'300'}
                account=authenticate(app.config['DATABASE'],identifier,request.form.get('password',''))
                if account:
                    from .account_store import clear_login_rate
                    clear_login_rate(app.config['DATABASE'],rate_identity)
                    principal=app.extensions['mfa'].principal(user=account)
                    if account['role']=='admin':
                        app.extensions['mfa'].create_challenge(principal)
                        insert_security_event(app.config['DATABASE'],ip,'anonymous','login_password_verified')
                        return redirect(url_for('mfa.verify'))
                    app.extensions['mfa'].grant_password_session(principal,ip)
                    return redirect(url_for('accounts.profile'))
                insert_security_event(app.config['DATABASE'],ip,'anonymous','login_failed')
                flash('Thông tin đăng nhập không hợp lệ.','danger')
                return render_template('login.html')
            role = request.form.get('role', 'admin')
            if role in {'admin','auditor'}:
                from .account_store import take_rate
                if not take_rate(app.config['DATABASE'],'login_identity','legacy:'+role,5,300):
                    insert_security_event(app.config['DATABASE'],ip,'anonymous','login_throttled')
                    return render_template('error.html',code=429,message='Thử đăng nhập quá nhiều lần. Vui lòng thử lại sau.'),429,{'Retry-After':'300'}
            try:
                password_hash = app.extensions['credentials'].current(role) if role in {'admin','auditor'} else None
            except (OSError, ValueError):
                return render_template('error.html',code=503,message='Kho thông tin xác thực tạm thời không khả dụng.'),503
            supplied_password = request.form.get('password', '')
            if len(supplied_password) <= 128 and password_hash and check_password_hash(password_hash, supplied_password):
                from .account_store import clear_login_rate
                clear_login_rate(app.config['DATABASE'],'legacy:'+role)
                # Persist the authentication event BEFORE granting a role.
                try:
                    password_hash=app.extensions['credentials'].upgrade(role,password_hash,supplied_password)
                except OSError:
                    app.logger.warning('Credential algorithm upgrade deferred')
                except ValueError:
                    raise MFARejected('Credentials changed') from None
                principal=Principal('legacy:'+role,role,app.extensions['credentials'].version(role,password_hash))
                if role=='admin':
                    app.extensions['mfa'].create_challenge(principal)
                    insert_security_event(app.config['DATABASE'],ip,'anonymous','login_password_verified')
                    return redirect(url_for('mfa.verify'))
                app.extensions['mfa'].grant_password_session(principal,ip)
                return redirect(url_for('index'))
            insert_security_event(app.config['DATABASE'], ip, 'anonymous', 'login_failed')
            flash('Sai mật khẩu quản trị.')
        return render_template('login.html')

    @app.route('/account/password', methods=['GET', 'POST'])
    @roles_required('admin','auditor','user')
    def change_password():
        if session.get('user_id'):
            from .account_views import change_password as account_change_password
            return account_change_password()
        if session.get('role')!='admin':abort(403)
        from .credential_store import credential_lock, atomic_hash_write
        from .database import failed_password_change_count
        error, status, committed = None, 200, False
        if request.method == 'POST':
            ip = request.remote_addr or 'unknown'
            window = app.config['PASSWORD_CHANGE_WINDOW_SECONDS']
            since = (datetime.now(timezone.utc)-timedelta(seconds=window)).isoformat(timespec='seconds')
            if failed_password_change_count(app.config['DATABASE'],ip,since) >= app.config['PASSWORD_CHANGE_MAX_FAILURES']:
                insert_security_event(app.config['DATABASE'],ip,'admin','password_change_throttled')
                return render_template('change_password.html',error='Thử quá nhiều lần. Vui lòng thử lại sau.'),429,{'Retry-After':str(window)}
            current = request.form.get('current_password','')
            new = request.form.get('new_password','')
            confirmation = request.form.get('confirm_password','')
            try:
                with credential_lock(app.config['ADMIN_HASH_FILE']):
                    # Recheck under the cross-process lock; no stale worker may
                    # overwrite a concurrent password change with old credentials.
                    if len(current)>128 or not check_password_hash(app.extensions['credentials'].current('admin'),current):
                        error,status = 'Mật khẩu hiện tại không đúng.',403
                    elif not 6 <= len(new) <= 128 or new != confirmation:
                        error,status = 'Mật khẩu mới cần 6–128 ký tự và xác nhận trùng khớp.',400
                    elif check_password_hash(app.extensions['credentials'].current('admin'),new):
                        error,status = 'Hãy chọn mật khẩu khác mật khẩu hiện tại.',400
                    if error:
                        insert_security_event(app.config['DATABASE'],ip,'admin','password_change_failed')
                    else:
                        # Fail before mutation if the audit store is unavailable.
                        insert_security_event(app.config['DATABASE'],ip,'admin','password_change_requested')
                        atomic_hash_write(app.config['ADMIN_HASH_FILE'],hash_password(new))
                        committed = True
            except OSError:
                if not committed:
                    insert_security_event(app.config['DATABASE'],ip,'admin','password_change_write_failed')
                    return render_template('change_password.html',error='Không thể lưu thay đổi. Mật khẩu hiện có vẫn được giữ nguyên.'),503
                app.logger.error('Password changed; credential lock release unavailable')
            if not error:
                session.clear()
                try:
                    insert_security_event(app.config['DATABASE'],ip,'admin','password_change_success')
                except sqlite3.Error:
                    # File commit already happened: never report the old password
                    # as active or silently roll back the revocation.
                    app.logger.error('Password changed; success audit unavailable')
                flash('Đổi mật khẩu thành công. Vui lòng đăng nhập lại.','success')
                return redirect(url_for('login'))
        return render_template('change_password.html',error=error),status

    @app.post('/logout')
    @roles_required('admin', 'auditor','user')
    def logout():
        try:
            app.extensions['mfa'].revoke_current()
        except sqlite3.Error:
            session.clear()
            raise
        try:
            insert_security_event(app.config['DATABASE'], request.remote_addr or 'unknown', session['role'], 'logout')
            if session.get('user_id'):insert_security_event(app.config['DATABASE'],request.remote_addr or 'unknown',session['role'],'account_logout:'+str(session['user_id']))
        except sqlite3.Error:
            app.logger.exception('Logout audit unavailable; session will still be cleared')
        finally:
            session.clear()
        return redirect(url_for('index'))

    def dashboard_filters(values):
        start, end = filter_bounds(values.get('time_preset'), values.get('start'), values.get('end'))
        return normalize_filters(action=values.get('action'), ml_label=values.get('ml_label'),
                                 http_status=values.get('http_status'), start=start, end=end)

    @app.get('/admin',endpoint='admin_entry')
    @app.get('/dashboard')
    @admin_required
    def dashboard():
        try:
            filters = dashboard_filters(request.args)
        except ValueError:
            abort(400)
        logs = recent_logs(app.config['DATABASE'], **filters)
        counts = summary(app.config['DATABASE'], **filters)
        score_bins = [0] * 5
        block_sources = {}
        for event in logs:
            score = event['ml_score']
            if score is not None and 0 <= score <= 1:
                score_bins[min(4, int(score * 5))] += 1
            if event['action'] == 'BLOCK':
                source = event['decision_source'] or 'legacy'
                block_sources[source] = block_sources.get(source, 0) + 1
        from .database import automation_statistics,download_statistics
        return render_template('dashboard.html', logs=logs, counts=counts,
                               download_stats=download_statistics(app.config['DATABASE'],**filters),
                               automation=automation_statistics(app.config['DATABASE']),
                               score_bins=dict(zip(('[0, 0.2)', '[0.2, 0.4)', '[0.4, 0.6)', '[0.6, 0.8)', '[0.8, 1]'), score_bins)),
                               block_sources=block_sources,
                               security_events=recent_security_events(app.config['DATABASE']), filters=filters,
                               ai_explanations=explanations.snapshot())

    @app.get('/dashboard/overview-metrics')
    @admin_required
    def overview_metrics():
        from .database import download_statistics
        try:
            filters = dashboard_filters(request.args)
        except ValueError:
            abort(400)
        db = app.config['DATABASE']
        return render_template('components/_download_overview.html', counts=summary(db, **filters),
                               download_stats=download_statistics(db, **filters)), 200, {'Cache-Control':'no-store'}

    def page_number(name='page'):
        try:value=int(request.args.get(name,'1'))
        except (TypeError,ValueError):abort(400)
        if not 1<=value<=1000000:abort(400)
        return value

    @app.get('/dashboard/threat-logs')
    @admin_required
    def threat_logs():
        from .database import DECISION_SOURCES,paginated_logs
        from types import SimpleNamespace
        try:
            per_page=int(request.args.get('per_page','50'))
            data=SimpleNamespace(**paginated_logs(app.config['DATABASE'],page=page_number(),per_page=per_page,
                query=request.args.get('q','').strip(),action=request.args.get('action',''),
                ml_label=request.args.get('ml_label',''),source=request.args.get('source','')))
        except (TypeError,ValueError):abort(400)
        return render_template('threat_logs.html',logs=data,sources=sorted(DECISION_SOURCES))

    @app.get('/dashboard/ai-detection')
    @admin_required
    def ai_detection():
        from .database import DECISION_SOURCES,paginated_logs
        from types import SimpleNamespace
        try:
            label=request.args.get('risk','')
            if label not in {'','benign','suspicious','unavailable','error','skipped'}:raise ValueError
            data=SimpleNamespace(**paginated_logs(app.config['DATABASE'],page=page_number(),per_page=25,
                action=request.args.get('action',''),ml_label=label,source=request.args.get('source','')))
        except ValueError:abort(400)
        for event in data.items:
            event['features']=[{'name':name,'value':value} for name,value in zip(FEATURE_NAMES,extract_features(event['requested_path']))]
        return render_template('ai_detection.html',events=data,sources=sorted(DECISION_SOURCES))

    @app.get('/dashboard/gemini-intelligence')
    @admin_required
    def gemini_intelligence():
        from types import SimpleNamespace
        try:data=SimpleNamespace(**explanations.intelligence(page_number(),25))
        except ValueError:abort(400)
        return render_template('gemini_intelligence.html',intelligence=data,
                               ai_explanations=explanations.snapshot())

    @app.get('/admin/settings')
    @admin_required
    def admin_settings():
        from contextlib import closing
        from .database import connect
        database_ok=False
        try:
            with closing(connect(app.config['DATABASE'])) as db:
                database_ok=db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
        except sqlite3.Error:pass
        provider=explanations.provider
        gemini_limits={
            'timeout':getattr(provider,'timeout',None),
            'max_tokens':getattr(provider,'max_tokens',None),
            'hourly_limit':explanations.limit,
        }
        return render_template('settings.html',database_ok=database_ok,model_status=model_status,
                               enforcement_mode=enforcement_mode,ai_explanations=explanations.snapshot(),
                               gemini_limits=gemini_limits)

    @app.get('/dashboard/events/<int:event_id>')
    @admin_required
    def event_detail(event_id):
        from .database import connect
        from contextlib import closing
        from .ai_explanations import safe_features
        with closing(connect(app.config['DATABASE'])) as db:
            row=db.execute('SELECT * FROM access_logs WHERE id=?',(event_id,)).fetchone()
            linked_alert=db.execute('SELECT a.* FROM alerts a JOIN alert_events e ON e.alert_id=a.id WHERE e.event_id=?',(event_id,)).fetchone()
            context=db.execute('SELECT * FROM download_context WHERE event_id=?',(event_id,)).fetchone()
            timing=db.execute('SELECT * FROM processing_timings WHERE event_id=?',(event_id,)).fetchone()
            source=db.execute('SELECT source FROM decision_sources WHERE event_id=?',(event_id,)).fetchone()
            codes = [entry['code'] for entry in db.execute(
                'SELECT code FROM event_alert_codes WHERE event_id=? ORDER BY position', (event_id,))]
        if row is None:abort(404)
        event=dict(row)
        codes = codes or event_alert_codes(event, source['source'] if source else None)
        snapshot=explanations.snapshot(event_id)
        return render_template('event_detail.html',event=event,alert_codes=codes,download_context=dict(context) if context else None,
                               processing_timing=dict(timing) if timing else None,
                               decision_source=source['source'] if source else None,
                               linked_alert=dict(linked_alert) if linked_alert else None,ai_explanations=snapshot,
                               analysis=snapshot['rows'][0] if snapshot['rows'] else None,
                               indicators=safe_features(event['requested_path'],event['action'],event['ml_label']=='suspicious'))

    @app.get('/admin/documents')
    @admin_required
    def admin_documents():
        from .database import document_statistics
        documents=catalog(root,authenticated=True)
        stats=document_statistics(app.config['DATABASE'],[row['path'] for row in documents])
        for row in documents:row['statistics']=stats.get(row['path'],{'requests':0,'downloads':0,'blocked':0,'last_seen':None})
        return render_template('documents.html',documents=documents)

    @app.get('/admin/ips')
    @admin_required
    def application_ips():
        from .database import ips_statistics
        return render_template('ips.html', ips=ips_statistics(app.config['DATABASE']),
                               model_status=model_status)

    def decorate_alerts(db, rows):
        if not rows:
            return
        ids = [row['last_event_id'] for row in rows]
        placeholders = ','.join('?' for _ in ids)
        from .database import attach_alert_codes
        events = [dict(event) for event in db.execute(
            'SELECT l.*, s.source AS decision_source FROM access_logs l '
            'LEFT JOIN decision_sources s ON s.event_id=l.id WHERE l.id IN (' + placeholders + ')', ids)]
        attach_alert_codes(db, events)
        by_id = {event['id']: event for event in events}
        for row in rows:
            event = by_id.get(row['last_event_id'])
            if event is None:
                continue
            signals = event['alert_codes']
            primary = next((code for code in signals if not code.startswith('AI-')), None)
            if row['rule'] == 'ml_suspicious':
                primary = 'AI-001'
            if primary:
                row['message'] = alert_message(primary)
            row['action'] = event['action']
            row['source'] = event['decision_source']

    @app.get('/dashboard/alerts')
    @admin_required
    def alert_manager():
        from contextlib import closing
        from .database import connect
        from .alerts import listing,settings,RULES
        state=request.args.get('state','');priority=request.args.get('priority','')
        try:
            page=int(request.args.get('page','1'))
            with closing(connect(app.config['DATABASE'])) as db:
                rows,total=listing(db,state,priority,page)
                decorate_alerts(db, rows)
                enabled=settings(db)
        except ValueError:abort(400)
        return render_template('alerts.html',alerts=rows,total=total,page=page,state=state,
                               priority=priority,notifications=enabled,rules=RULES)

    @app.post('/dashboard/alerts/<int:alert_id>/state')
    @admin_required
    def alert_state(alert_id):
        from contextlib import closing
        from .database import connect
        state=request.form.get('state')
        if state not in {'new','seen','resolved'}:abort(400)
        with closing(connect(app.config['DATABASE'])) as db,db:
            if not db.execute('UPDATE alerts SET state=? WHERE id=?',(state,alert_id)).rowcount:abort(404)
            db.execute('INSERT INTO security_events(created_at,client_ip,actor_role,event) VALUES(?,?,?,?)',
                       (datetime.now(timezone.utc).isoformat(timespec='seconds'),request.remote_addr or 'unknown','admin',f'alert:{alert_id}:state:{state}'))
        return redirect(url_for('alert_manager'))

    @app.post('/dashboard/alerts/settings')
    @admin_required
    def alert_settings():
        from contextlib import closing
        from .database import connect
        value=request.form.get('enabled')
        if value not in {'0','1'}:abort(400)
        with closing(connect(app.config['DATABASE'])) as db,db:
            db.execute('INSERT INTO alert_settings VALUES(1,?) ON CONFLICT(id) DO UPDATE SET notifications=excluded.notifications',(int(value),))
            db.execute('INSERT INTO security_events(created_at,client_ip,actor_role,event) VALUES(?,?,?,?)',
                       (datetime.now(timezone.utc).isoformat(timespec='seconds'),request.remote_addr or 'unknown','admin','alert_notifications:'+value))
        return redirect(url_for('alert_manager'))

    @app.get('/dashboard/alerts/feed')
    @admin_required
    def alert_feed():
        from contextlib import closing
        from .database import connect
        from .alerts import settings
        after=request.args.get('after')
        try:
            cursor=int(after) if after is not None else None
            if cursor is not None and not 0<=cursor<=9223372036854775807:raise ValueError()
        except ValueError:abort(400)
        with closing(connect(app.config['DATABASE'])) as db:
            enabled=settings(db)
            latest=db.execute('SELECT COALESCE(MAX(id),0) FROM alerts').fetchone()[0]
            new=db.execute("SELECT COUNT(*) FROM alerts WHERE state='new'").fetchone()[0]
            items=[dict(r) for r in db.execute('SELECT id,last_event_id,priority,rule,occurrences FROM alerts WHERE id>? ORDER BY id LIMIT 20',(cursor,))] if cursor is not None and enabled else []
            decorate_alerts(db, items)
        return {'enabled':enabled,'new_count':new,'items':items,
                'cursor':items[-1]['id'] if items else latest}

    @app.post('/dashboard/ai-analysis/settings')
    @admin_required
    def ai_analysis_settings():
        value = request.form.get('enabled')
        if value not in {'0','1'}:abort(400)
        insert_security_event(app.config['DATABASE'],request.remote_addr or 'unknown','admin','ai_explanations_setting_change_requested')
        try:
            explanations.set_enabled(value=='1')
        except (sqlite3.Error,OSError):
            return render_template('error.html',code=503,message='Không thể lưu cấu hình phân tích AI.'),503
        flash('Đã lưu cấu hình phân tích AI. Thiếu key/model thì vẫn chạy offline.','success')
        return redirect(url_for('dashboard',_anchor='ai-analysis'))

    @app.post('/dashboard/logs/export')
    @roles_required('admin')
    def export_logs():
        fields = ['id', 'created_at', 'client_ip', 'requested_path', 'ml_score', 'ml_label', 'action', 'http_status', 'reason', 'decision_source', 'duration_ms']
        buffer = io.StringIO(newline='')
        writer = csv.writer(buffer)
        writer.writerow(fields)
        try:
            filters = dashboard_filters(request.form)
        except ValueError:
            abort(400)
        for row in recent_logs(app.config['DATABASE'], 500, **filters):
            writer.writerow([("'" + value if value.lstrip().startswith(('=', '+', '-', '@')) else value)
                             if isinstance(value := row[k], str) else value for k in fields])
        insert_security_event(app.config['DATABASE'], request.remote_addr or 'unknown', 'admin', 'logs_exported')
        return send_file(io.BytesIO(buffer.getvalue().encode('utf-8-sig')), as_attachment=True,
                         download_name='access_logs.csv', mimetype='text/csv')

    @app.get('/dashboard/ai-training')
    @admin_required
    def ai_training():
        page = None
        try:
            rows = read_dataset(app.config['TRAINING_DATA_PATH'])
            dataset = dataset_stats(rows, app.config['TRAINING_DATA_PATH'])
        except (OSError, ValueError, UnicodeError):
            dataset = None
        if dataset:
            try:
                page = dataset_page(rows, request.args)
            except ValueError:
                abort(400)
        history = evaluation_history(app.config['EVALUATION_ROOT'])
        # Prefer a validated strict run without changing the global latest pointer.
        selected = request.args.get('run')
        if selected is not None and selected not in {r['run'] for r in history}:
            abort(404)
        if selected is None:
            selected = next((r['run'] for r in history
                             if r.get('experiment_type') == 'canonical_grouped_validation'), None)
        evaluation, folder = evaluation_data(selected) if selected else (None, None)
        models = inspect_models(predictor, app.config['EXPERIMENTAL_MODEL_PATH'])
        return render_template('ai_training.html', dataset=dataset, models=models,
                               history=history, dataset_page=page, evaluation=evaluation,
                               run=folder.name if folder else None)

    @app.post('/dashboard/ai-training/export')
    @admin_required
    def export_training():
        kind = request.form.get('kind')
        if kind == 'dataset':
            try:
                records = read_dataset(app.config['TRAINING_DATA_PATH'])
            except (OSError, ValueError, UnicodeError):
                abort(404)
            columns = ['path', 'label', 'family']
        elif kind in {'v1', 'v2'}:
            metadata = inspect_models(predictor, app.config['EXPERIMENTAL_MODEL_PATH'])[kind]
            if metadata is None:
                abort(404)
            records, columns = metadata['weights'], ['feature', 'coefficient', 'train_mean', 'train_scale']
        else:
            abort(400)
        buffer = io.StringIO(newline='')
        writer = csv.DictWriter(buffer, fieldnames=columns)
        writer.writeheader()
        for row in records:
            writer.writerow({k: ("'" + v if isinstance(v, str) and v.lstrip().startswith(('=', '+', '-', '@')) else v)
                             for k, v in row.items()})
        insert_security_event(app.config['DATABASE'], request.remote_addr or 'unknown', 'admin', 'training_csv_exported')
        return send_file(io.BytesIO(buffer.getvalue().encode('utf-8-sig')), as_attachment=True,
                         download_name=f'{kind}.csv', mimetype='text/csv')

    @app.get('/health')
    def health():
        return {'status': 'ok', 'model_loaded': predictor is not None,
                'model_status': model_status,'ai_enforcement_mode':enforcement_mode}

    def evaluation_data(run=None):
        """Read only local evaluation artifacts; no model loading or training."""
        folder = Path(app.config['EVALUATION_ROOT'])
        try:
            if run is None:
                pointer = json.loads((folder / 'latest.json').read_text(encoding='utf-8'))
                run = pointer['run']
            if not isinstance(run, str) or not re.fullmatch(r'\d{8}T\d{6}Z_[0-9a-f]{6}', run):
                return None, None
            run_dir = (folder / run).resolve()
            if not run_dir.is_relative_to(folder.resolve()):
                return None, None
            result_file = run_dir / 'results.json'
            if result_file.stat().st_size > 2 * 1024 * 1024:
                return None, None
            data = validate_evaluation(json.loads(result_file.read_text(encoding='utf-8')))
            return data, run_dir
        except (OSError, ValueError, KeyError, TypeError):
            return None, None

    @app.get('/dashboard/ai-evaluation')
    @admin_required
    def ai_evaluation():
        data, folder = evaluation_data(request.args.get('run'))
        return render_template('ai_evaluation.html', evaluation=data,
                               run=folder.name if folder else None,
                               history=evaluation_history(app.config['EVALUATION_ROOT']))

    @app.get('/dashboard/ai-evaluation/chart/<name>')
    @admin_required
    def ai_evaluation_chart(name):
        if name not in {'confusion_matrix.png', 'metrics.png', 'latency.png'}:
            abort(404)
        run = request.args.get('run')
        if not run:
            abort(404)
        data, folder = evaluation_data(run)
        # Serve the exact archived run referenced by the page, even if latest
        # changes between the HTML response and image requests.
        if not folder:
            abort(404)
        chart = (folder / name).resolve()
        if not chart.is_relative_to(folder) or not chart.is_file():
            abort(404)
        return send_file(chart, mimetype='image/png')

    return app
