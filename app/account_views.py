"""Account self-service and privileged administration."""
from contextlib import closing
import secrets
import sqlite3
from flask import Blueprint,abort,current_app,flash,g,redirect,render_template,request,session,url_for
from .passwords import check_password_hash
from .auth import roles_required
from .database import connect,insert_security_event
from . import account_store as store
from werkzeug.exceptions import HTTPException

bp=Blueprint('accounts',__name__)
GENERIC_RESET='Nếu thông tin phù hợp, hướng dẫn khôi phục sẽ được gửi đến email đăng ký.'


@bp.errorhandler(HTTPException)
def account_error(error):
    messages={400:'Biểu mẫu hoặc tham số không hợp lệ.',403:'Bạn không được phép thực hiện thao tác này.',
              404:'Không tìm thấy tài nguyên.',409:'Thao tác xung đột với chính sách bảo vệ tài khoản quản trị.',429:'Thử quá nhiều lần. Vui lòng thử lại sau.'}
    from .i18n import translate
    return render_template('error.html', code=error.code, message=translate(messages.get(error.code, 'Không thể hoàn tất thao tác.'))), error.code, ({'Retry-After':'300'} if error.code==429 else {})


def dbpath():return current_app.config['DATABASE']
def ip():return request.remote_addr or 'unknown'
def rate(scope,value,limit,seconds):return store.take_rate(dbpath(),scope,value,limit,seconds)
def event(name):insert_security_event(dbpath(),ip(),session.get('role','anonymous'),name)


@bp.route('/register',methods=['GET','POST'])
def register():
    error=None
    if request.method=='POST':
        if not rate('register_ip',ip(),current_app.config['ACCOUNT_REGISTER_LIMIT'],3600) or not rate('register_global','all',200,3600):
            event('registration_throttled');return render_template('register.html',error='Thử đăng ký quá nhiều lần. Vui lòng thử lại sau.'),429
        if any(k in request.form for k in ('role','active','user_id')):
            event('registration_privilege_rejected');abort(400)
        password=request.form.get('password','')
        try:
            if password!=request.form.get('confirm_password'):raise ValueError('confirmation')
            store.register(dbpath(),request.form.get('username',''),request.form.get('email',''),request.form.get('display_name',''),password,ip())
        except ValueError:
            error='Username 3–32 ký tự a–z, số, dấu . _ -; email hợp lệ; mật khẩu 6–128 ký tự và xác nhận phải trùng.'
        except sqlite3.IntegrityError:
            # Same response as success, no identifier enumeration or role assignment.
            pass
        if not error:
            flash('Yêu cầu đăng ký đã xử lý. Nếu thông tin phù hợp, bạn có thể đăng nhập.','success')
            return redirect(url_for('login'))
    return render_template('register.html',error=error),400 if error else 200


@bp.route('/forgot-password',methods=['GET','POST'])
def forgot_password():
    if request.method=='POST':
        identifier=request.form.get('identifier','')[:254]
        allowed=rate('reset_ip',ip(),5,900) and rate('reset_identity',store.identity(identifier),3,900) and rate('reset_global','all',60,3600)
        mail=current_app.extensions['recovery_mail']
        if allowed and mail.configured:
            issued=store.issue_reset(dbpath(),identifier,ip())
            if issued:
                address,token,digest=issued
                if not mail.submit(address,token,digest):
                    with closing(connect(dbpath())) as db,db:db.execute('UPDATE auth_reset_tokens SET used=1 WHERE digest=?',(digest,))
        else:event('password_reset_requested')
        return render_template('forgot_password.html',message=GENERIC_RESET)
    return render_template('forgot_password.html')


@bp.route('/reset-password',methods=['GET','POST'])
def reset_password():
    error=None
    if request.method=='POST':
        if not rate('reset_submit',ip(),10,900):return render_template('reset_password.html',error='Thử quá nhiều lần. Vui lòng thử lại sau.'),429
        new=request.form.get('new_password','')
        try:
            if new!=request.form.get('confirm_password'):raise ValueError('confirmation')
            valid=store.reset_password(dbpath(),request.form.get('token',''),new,ip())
        except ValueError:valid=False
        if valid:
            session.clear();flash('Đã đặt lại mật khẩu. Vui lòng đăng nhập lại.','success');return redirect(url_for('login'))
        event('password_reset_failed')
        error='Không thể đặt lại mật khẩu. Liên kết không hợp lệ, đã dùng hoặc hết hạn; kiểm tra mật khẩu và mở lại liên kết email.'
    return render_template('reset_password.html',error=error),400 if error else 200


@bp.route('/account',methods=['GET','POST'])
@roles_required('admin','auditor','user')
def profile():
    account=getattr(g,'account',None);error=None
    if request.method=='POST':
        if not account:abort(403)
        if any(k in request.form for k in ('role','active','user_id','email','username')):abort(400)
        if not rate('profile',str(account['id']),10,300):abort(429)
        try:name=store.display(request.form.get('display_name',''))
        except ValueError:error='Tên hiển thị cần 1–100 ký tự, không chứa ký tự điều khiển.'
        if not error:
            with closing(connect(dbpath())) as db,db:
                changed=db.execute('UPDATE auth_users SET display_name=?,updated_at=? WHERE id=? AND session_version=? AND active=1',(name,store.stamp(),account['id'],account['session_version']))
                if not changed.rowcount:abort(403)
                store.audit(db,ip(),account['role'],'profile_updated:'+str(account['id']))
            return redirect(url_for('accounts.profile'))
    public = {key: account[key] for key in ('username', 'display_name', 'created_at', 'last_login_at', 'email')}
    public['role'] = store.effective_role(account)
    if account['legacy_subject']:
        public['email'] = None
    return render_template('account.html',account=public,error=error,mail_configured=current_app.extensions['recovery_mail'].configured),400 if error else 200


def change_password():
    account=getattr(g,'account',None)
    if not account:abort(403)
    error=None;status=200
    if request.method=='POST':
        window = current_app.config['PASSWORD_CHANGE_WINDOW_SECONDS']
        if not rate('change_password', str(account['id'])+':'+ip(), current_app.config['PASSWORD_CHANGE_MAX_FAILURES'], window):
            return render_template('change_password.html', error='Thử quá nhiều lần. Vui lòng thử lại sau.'), 429, {'Retry-After':str(window)}
        current=request.form.get('current_password','');new=request.form.get('new_password','')
        if len(current)>128 or not check_password_hash(account['password_hash'],current):error='Mật khẩu hiện tại không đúng.';status=403
        elif not 6<=len(new)<=128 or new!=request.form.get('confirm_password') or new==current:error='Mật khẩu mới cần 6–128 ký tự, khác mật khẩu cũ và xác nhận trùng khớp.';status=400
        hashed=store.password_hash(new) if not error else None
        with closing(connect(dbpath())) as db,db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM auth_users WHERE id=?',(account['id'],)).fetchone()
            if not row or row['session_version']!=account['session_version'] or not row['active']:abort(403)
            if error:store.audit(db,ip(),store.effective_role(row),'account_password_change_failed:'+str(row['id']))
            else:
                db.execute('UPDATE auth_users SET password_hash=?,session_version=?,updated_at=? WHERE id=?',(hashed,secrets.token_urlsafe(32),store.stamp(),row['id']))
                db.execute('UPDATE auth_reset_tokens SET used=1 WHERE user_id=?',(row['id'],))
                store.revoke_user_sessions(db,row['id'])
                store.audit(db,ip(),store.effective_role(row),'account_password_change_success:'+str(row['id']))
        if not error:
            session.clear();flash('Đổi mật khẩu thành công. Vui lòng đăng nhập lại.','success');return redirect(url_for('login'))
    return render_template('change_password.html',error=error),status


ACCOUNT_FIELDS = ('id', 'username', 'display_name', 'role', 'active', 'created_at',
                  'last_login_at', 'mfa_enabled')
AUDIT_FIELDS = ('id', 'created_at', 'actor', 'actor_role', 'action', 'target')
ACCOUNT_QUERY = """SELECT u.id,u.username,u.display_name,
    CASE WHEN u.is_super=1 THEN 'super_admin' ELSE u.role END AS role,
    u.active,u.created_at,u.last_login_at,COALESCE(m.enabled,0) AS mfa_enabled
    FROM auth_users u LEFT JOIN auth_mfa m
    ON m.subject=COALESCE(u.legacy_subject,'user:'||u.id)"""


def account_filters(values):
    role, active = values.get('role', ''), values.get('active', '')
    q = values.get('q', '').strip()[:100]
    if role not in ('', *store.ROLES) or active not in ('', '0', '1'):
        abort(400)
    clauses, params = [], []
    if role:
        clauses.append('role=?')
        params.append(role)
    if active:
        clauses.append('active=?')
        params.append(int(active))
    if q:
        clauses.append('(instr(lower(username),lower(?))>0 OR instr(lower(display_name),lower(?))>0)')
        params.extend((q, q))
    where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
    return where, params, dict(role=role, active=active, q=q)


def management_audit(db, actor, action, target):
    db.execute("""INSERT INTO account_admin_audit(created_at,actor,actor_role,action,target)
                  VALUES(?,?,?,?,?)""",
               (store.stamp(), actor['username'], store.effective_role(actor), action, target))


def mutate(actor):
    action = request.form.get('action')
    role = request.form.get('role')
    if action not in {'create', 'name', 'role', 'lock', 'unlock', 'reset'}:
        abort(400)
    if action in {'create', 'role'} and role not in store.ROLES:
        abort(400)
    supplied = request.form.get('current_password', '')
    if len(supplied) > 128 or not check_password_hash(actor['password_hash'], supplied):
        event('account_admin_reauth_failed')
        abort(403)
    if store.effective_role(actor) != 'super_admin' and action in {'create', 'role'} and role in store.PRIVILEGED:
        abort(403)
    hashed = None
    if action in {'create', 'reset'}:
        password = request.form.get('new_password', '')
        if password != request.form.get('confirm_password'):
            abort(400)
        hashed = store.password_hash(password)
    with closing(connect(dbpath())) as db, db:
        db.execute('BEGIN IMMEDIATE')
        fresh = db.execute('SELECT * FROM auth_users WHERE id=?', (actor['id'],)).fetchone()
        if not fresh or not fresh['active'] or fresh['session_version'] != actor['session_version']:
            abort(403)
        actor_role = store.effective_role(fresh)
        if actor_role not in store.PRIVILEGED:
            abort(403)
        super_admin = actor_role == 'super_admin'
        if action in {'create', 'role'} and not super_admin and role in store.PRIVILEGED:
            abort(403)
        now = store.stamp()
        if action == 'create':
            username, email = store.validate_identity(request.form.get('username', ''), request.form.get('email', ''))
            name = store.display(request.form.get('display_name', ''))
            db.execute("""INSERT INTO auth_users
                (username,email,display_name,password_hash,role,session_version,created_at,updated_at,is_super)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (username, email, name, hashed, 'admin' if role=='super_admin' else role,
                 secrets.token_urlsafe(32), now, now, int(role=='super_admin')))
            management_audit(db, fresh, action, username)
            return
        target = int(request.form.get('user_id', ''))
        if not 0 < target <= 9223372036854775807:
            abort(400)
        row = db.execute('SELECT * FROM auth_users WHERE id=?', (target,)).fetchone()
        if not row:
            abort(404)
        target_role = store.effective_role(row)
        if target == fresh['id']:
            abort(409)
        if target_role in store.PRIVILEGED and not super_admin:
            abort(403)
        if row['active'] and target_role == 'super_admin' and (action == 'lock' or (action=='role' and role!='super_admin')):
            if db.execute('SELECT COUNT(*) FROM auth_users WHERE active=1 AND is_super=1').fetchone()[0] <= 1:
                abort(409)
        if action == 'name':
            db.execute('UPDATE auth_users SET display_name=?,updated_at=? WHERE id=?',
                       (store.display(request.form.get('display_name', '')), now, target))
        else:
            if action == 'role':
                db.execute('UPDATE auth_users SET role=?,is_super=? WHERE id=?',
                           ('admin' if role=='super_admin' else role, int(role=='super_admin'), target))
            elif action == 'reset':
                db.execute('UPDATE auth_users SET password_hash=? WHERE id=?', (hashed, target))
            else:
                db.execute('UPDATE auth_users SET active=? WHERE id=?', (int(action=='unlock'), target))
            db.execute('UPDATE auth_users SET session_version=?,updated_at=? WHERE id=?',
                       (secrets.token_urlsafe(32), now, target))
            db.execute('UPDATE auth_reset_tokens SET used=1 WHERE user_id=?', (target,))
            store.revoke_user_sessions(db, target)
        management_audit(db, fresh, action if action!='role' else f'role:{role}', row['username'])


def list_page(query, params):
    try:
        page = int(request.args.get('page', '1'))
    except ValueError:
        abort(400)
    if not 1 <= page <= 1000000:
        abort(400)
    with closing(connect(dbpath())) as db:
        total = db.execute(f'SELECT COUNT(*) FROM ({query})', params).fetchone()[0]
        rows = db.execute(query + ' ORDER BY id DESC LIMIT 50 OFFSET ?', [*params, (page-1)*50]).fetchall()
    return rows, page, total


@bp.route('/admin/accounts', methods=['GET','POST'])
@roles_required('admin')
def manage():
    if request.method == 'POST':
        if not rate('admin_accounts', ip(), 10, 60):
            abort(429)
        try:
            mutate(g.account)
        except ValueError:
            abort(400)
        except sqlite3.IntegrityError:
            abort(409)
        return redirect(url_for('accounts.manage'))
    where, params, filters = account_filters(request.args)
    rows, page, total = list_page(f'SELECT * FROM ({ACCOUNT_QUERY})'+where, params)
    return render_template('accounts_manage.html', users=rows, page=page, total=total,
                           filters=filters, roles=store.ROLES)


@bp.get('/admin/accounts/audit')
@roles_required('admin', 'auditor')
def admin_audit():
    rows, page, total = list_page('SELECT * FROM account_admin_audit', [])
    return render_template('accounts_audit.html', rows=rows, page=page, total=total, fields=AUDIT_FIELDS)


@bp.post('/admin/accounts/export')
@roles_required('admin', 'auditor')
def export():
    from .exports import download_report, export_filters
    kind = request.form.get('kind')
    if kind == 'accounts':
        if session['role'] not in store.PRIVILEGED:
            abort(403)
        where, params, _ = account_filters(export_filters())
        query, fields = f'SELECT * FROM ({ACCOUNT_QUERY})'+where, ACCOUNT_FIELDS
    elif kind == 'audit':
        query, params, fields = 'SELECT * FROM account_admin_audit', [], AUDIT_FIELDS
    else:
        abort(400)
    with closing(connect(dbpath())) as db:
        result = download_report(kind, fields, db.execute(query+' ORDER BY id DESC', params))
    event('account_admin_export:'+kind)
    return result
