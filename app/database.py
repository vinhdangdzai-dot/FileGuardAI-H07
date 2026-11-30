"""Small SQLite event store. SQL queries use bound parameters."""
import sqlite3
import math
import hashlib
import json
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from .log_filters import LABELS, where_clause
from .alerts import DDL as ALERT_DDL, record as record_alert
from .alert_messages import event_alert_codes

DDL = '''
CREATE TABLE IF NOT EXISTS access_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    client_ip TEXT NOT NULL,
    requested_path TEXT NOT NULL,
    ml_score REAL,
    ml_label TEXT NOT NULL,
    action TEXT NOT NULL,
    http_status INTEGER NOT NULL,
    reason TEXT NOT NULL,
    duration_ms REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_access_logs_created ON access_logs(created_at);
CREATE TABLE IF NOT EXISTS download_context (
 event_id INTEGER PRIMARY KEY REFERENCES access_logs(id),
 path_outcome TEXT NOT NULL CHECK(path_outcome IN ('permitted','rejected','missing')),
 visibility TEXT NOT NULL CHECK(visibility IN ('public','authenticated','unknown')),
 access_outcome TEXT NOT NULL CHECK(access_outcome IN ('allowed','login_required','not_applicable')));
CREATE TABLE IF NOT EXISTS processing_timings (
 event_id INTEGER PRIMARY KEY REFERENCES access_logs(id),
 ids_ms REAL NOT NULL CHECK(ids_ms >= 0),
 ips_ms REAL NOT NULL CHECK(ips_ms >= 0),
 total_ms REAL NOT NULL CHECK(total_ms >= 0));
CREATE TRIGGER IF NOT EXISTS processing_timings_no_update BEFORE UPDATE ON processing_timings
BEGIN SELECT RAISE(ABORT, 'processing_timings is append-only'); END;
CREATE TABLE IF NOT EXISTS event_alert_codes (
    event_id INTEGER NOT NULL REFERENCES access_logs(id),
    position INTEGER NOT NULL,
    code TEXT NOT NULL,
    PRIMARY KEY (event_id, position)
);
CREATE TABLE IF NOT EXISTS decision_sources (
 event_id INTEGER PRIMARY KEY REFERENCES access_logs(id),
 source TEXT NOT NULL CHECK(source IN ('path_policy','ips_policy','authorization','filesystem','ids_enforcement')));
CREATE TRIGGER IF NOT EXISTS decision_sources_no_update BEFORE UPDATE ON decision_sources
BEGIN SELECT RAISE(ABORT, 'decision_sources is append-only'); END;
CREATE TRIGGER IF NOT EXISTS decision_sources_no_delete BEFORE DELETE ON decision_sources
BEGIN SELECT RAISE(ABORT, 'decision_sources is append-only'); END;
CREATE TABLE IF NOT EXISTS analysis_events (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 created_at TEXT NOT NULL,
 client_ip TEXT NOT NULL,
 actor_role TEXT NOT NULL CHECK(actor_role IN ('admin','auditor','user')),
 endpoint TEXT NOT NULL,
 path_digest TEXT NOT NULL,
 indicators_json TEXT NOT NULL,
 ml_score REAL,
 ml_label TEXT NOT NULL,
 action TEXT NOT NULL CHECK(action IN ('ALLOW','BLOCK')),
 http_status INTEGER NOT NULL CHECK(http_status IN (200,403)),
 reason TEXT NOT NULL,
 decision_source TEXT NOT NULL CHECK(decision_source IN ('path_policy','ips_policy','authorization','ids_enforcement')),
 enforcement_mode TEXT NOT NULL CHECK(enforcement_mode IN ('monitor','block')),
 duration_ms REAL NOT NULL CHECK(duration_ms >= 0));
CREATE INDEX IF NOT EXISTS idx_analysis_events_created ON analysis_events(created_at);
CREATE TRIGGER IF NOT EXISTS analysis_events_no_update BEFORE UPDATE ON analysis_events
BEGIN SELECT RAISE(ABORT, 'analysis_events is append-only'); END;
CREATE TRIGGER IF NOT EXISTS analysis_events_no_delete BEFORE DELETE ON analysis_events
BEGIN SELECT RAISE(ABORT, 'analysis_events is append-only'); END;
CREATE TRIGGER IF NOT EXISTS processing_timings_no_delete BEFORE DELETE ON processing_timings
BEGIN SELECT RAISE(ABORT, 'processing_timings is append-only'); END;
CREATE TRIGGER IF NOT EXISTS download_context_no_update BEFORE UPDATE ON download_context
BEGIN SELECT RAISE(ABORT, 'download_context is append-only'); END;
CREATE TRIGGER IF NOT EXISTS download_context_no_delete BEFORE DELETE ON download_context
BEGIN SELECT RAISE(ABORT, 'download_context is append-only'); END;
CREATE TABLE IF NOT EXISTS security_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    client_ip TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    event TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_security_events_ip_time ON security_events(client_ip,created_at);
CREATE TRIGGER IF NOT EXISTS access_logs_no_update BEFORE UPDATE ON access_logs
BEGIN SELECT RAISE(ABORT, 'access_logs is append-only'); END;
CREATE TRIGGER IF NOT EXISTS access_logs_no_delete BEFORE DELETE ON access_logs
BEGIN SELECT RAISE(ABORT, 'access_logs is append-only'); END;
CREATE TRIGGER IF NOT EXISTS security_events_no_update BEFORE UPDATE ON security_events
BEGIN SELECT RAISE(ABORT, 'security_events is append-only'); END;
CREATE TRIGGER IF NOT EXISTS security_events_no_delete BEFORE DELETE ON security_events
BEGIN SELECT RAISE(ABORT, 'security_events is append-only'); END;
'''


def connect(db_path: Path):
    con = sqlite3.connect(db_path, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def init_db(db_path: Path):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(db_path)) as con, con:
        con.executescript(DDL)
        con.executescript(ALERT_DDL)
    from .account_store import migrate
    migrate(db_path)


def _finite_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def insert_log(db_path, ip, path, score, ml_label, action, status, reason, duration_ms, *, context=None, timing=None,
               decision_source=None, policy_code=None):
    if not all(isinstance(x, str) for x in (ip, path, ml_label, action, reason)) or not ip or not reason:
        raise ValueError('Invalid log text fields')
    if ml_label not in LABELS or {'ALLOW': 200, 'BLOCK': 403, 'MISS': 404}.get(action) != status or type(status) is not int:
        raise ValueError('Invalid log label/action/status')
    if score is not None and (not _finite_number(score) or not 0 <= score <= 1):
        raise ValueError('Invalid probability in log')
    if not _finite_number(duration_ms) or duration_ms < 0:
        raise ValueError('Invalid duration in log')
    if context is not None and (not isinstance(context,dict) or set(context)!={'path_outcome','visibility','access_outcome'}
            or context['path_outcome'] not in {'permitted','rejected','missing'}
            or context['visibility'] not in {'public','authenticated','unknown'}
            or context['access_outcome'] not in {'allowed','login_required','not_applicable'}):
        raise ValueError('Invalid download context')
    if context is not None:
        if ((context['path_outcome']=='rejected' and action!='BLOCK')
                or (action=='MISS' and context['path_outcome']!='missing')
                or (action=='ALLOW' and (context['path_outcome']!='permitted' or context['access_outcome']!='allowed'))
                or (context['access_outcome']=='login_required' and
                    (action!='BLOCK' or context['path_outcome']!='permitted' or context['visibility']!='authenticated'))):
            raise ValueError('Inconsistent download context')
    if timing is not None:
        if (not isinstance(timing, dict) or set(timing) != {'ids_ms', 'ips_ms', 'total_ms'}
                or any(not _finite_number(timing[key]) or timing[key] < 0 for key in timing)
                or timing['total_ms'] + 1e-9 < timing['ids_ms'] + timing['ips_ms']):
            raise ValueError('Invalid processing timing')
    if decision_source is not None and decision_source not in {
            'path_policy','ips_policy','authorization','filesystem','ids_enforcement'}:
        raise ValueError('Invalid decision source')
    with closing(connect(db_path)) as con, con:
        cursor = con.execute('''INSERT INTO access_logs
            (created_at, client_ip, requested_path, ml_score, ml_label,
             action, http_status, reason, duration_ms)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            (datetime.now(timezone.utc).isoformat(timespec='seconds'), ip,
             path[:4096], score, ml_label, action, status, reason, duration_ms))
        event_id=cursor.lastrowid
        if context is not None:
            con.execute('INSERT INTO download_context VALUES(?,?,?,?)',
                        (event_id,context['path_outcome'],context['visibility'],context['access_outcome']))
        if timing is not None:
            con.execute('INSERT INTO processing_timings VALUES(?,?,?,?)',
                        (event_id,timing['ids_ms'],timing['ips_ms'],timing['total_ms']))
        if decision_source is not None:
            con.execute('INSERT INTO decision_sources VALUES(?,?)',(event_id,decision_source))
        codes = event_alert_codes({'action': action, 'ml_label': ml_label, 'reason': reason},
                                  decision_source, policy_code)
        con.executemany('INSERT INTO event_alert_codes VALUES (?,?,?)',
                        [(event_id, index, code) for index, code in enumerate(codes)])
        # Persist the alert in the same transaction as the access event.
        record_alert(con,event_id,ip,path,action,ml_label,
                     path_blocked=None if context is None else context['path_outcome']=='rejected')
        return event_id


def insert_analysis_event(db_path, ip, role, endpoint, path, indicators, score, label,
                          action, status, reason, source, mode, duration_ms):
    if (role not in {'admin','auditor','user'} or endpoint != '/api/v1/analyze'
            or label not in LABELS or action not in {'ALLOW','BLOCK'}
            or {'ALLOW':200,'BLOCK':403}[action] != status
            or source not in {'path_policy','ips_policy','authorization','ids_enforcement'}
            or mode not in {'monitor','block'} or not _finite_number(duration_ms) or duration_ms < 0
            or score is not None and (not _finite_number(score) or not 0 <= score <= 1)
            or not isinstance(path,str) or not isinstance(indicators,dict)):
        raise ValueError('Invalid analysis event')
    safe_indicators={key:value for key,value in indicators.items()
                     if key in {'parent_components','absolute_style','backslash','structural_encoding','remaining_decode_changes'}
                     and type(value) in {int,bool}}
    with closing(connect(db_path)) as db,db:
        cursor=db.execute('''INSERT INTO analysis_events
            (created_at,client_ip,actor_role,endpoint,path_digest,indicators_json,ml_score,ml_label,
             action,http_status,reason,decision_source,enforcement_mode,duration_ms)
             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (datetime.now(timezone.utc).isoformat(timespec='seconds'),ip,role,endpoint,
             hashlib.sha256(path.encode('utf-8')).hexdigest(),json.dumps(safe_indicators,sort_keys=True),
             score,label,action,status,reason,source,mode,duration_ms))
        return cursor.lastrowid


def automation_statistics(db_path):
    with closing(connect(db_path)) as db:
        downloads=db.execute("SELECT COUNT(*) AS total, COUNT(ml_score) AS scored, COALESCE(SUM(ml_label='suspicious'),0) AS suspicious FROM access_logs").fetchone()
        api=dict(db.execute('''SELECT COUNT(*) AS api_total,
            COUNT(ml_score) AS api_scored,
            COALESCE(SUM(action='BLOCK'),0) AS api_blocked,
            COALESCE(SUM(ml_label='suspicious'),0) AS api_suspicious,
            COALESCE(SUM(decision_source='ids_enforcement'),0) AS ai_blocks,
            COALESCE(SUM(decision_source='ips_policy'),0) AS policy_blocks
            FROM analysis_events''').fetchone())
        recent=[dict(row) for row in db.execute('SELECT * FROM analysis_events ORDER BY julianday(created_at) DESC,id DESC LIMIT 50')]
    return {'total_analyzed':downloads['scored']+api['api_scored'],'download_total':downloads['total'],'ids_alerts':downloads['suspicious']+api['api_suspicious'],**api,'recent':recent}


def dashboard_distributions(db_path, **filters):
    """Aggregate the filtered SQLite history independently of the visible log table."""
    where, params = where_clause(**filters)
    logs = ' FROM access_logs '
    with closing(connect(db_path)) as db, db:
        db.execute('BEGIN')
        trend = db.execute(
            "SELECT date(created_at, '+7 hours') AS day, COUNT(*) AS events" + logs + where
            + ' GROUP BY day HAVING day IS NOT NULL ORDER BY day DESC LIMIT 30', params).fetchall()
        scores = db.execute(
            'SELECT min(4, CAST(ml_score * 5 AS INTEGER)) AS bin, COUNT(*) AS events'
            + logs + where + ' GROUP BY bin HAVING bin IS NOT NULL', params).fetchall()
        sources = db.execute(
            "SELECT COALESCE(s.source,'legacy') AS source, COUNT(*) AS events"
            + logs + 'LEFT JOIN decision_sources s ON s.event_id=access_logs.id' + where
            + " GROUP BY source, action HAVING action='BLOCK' ORDER BY source", params).fetchall()
    score_counts = dict(scores)
    labels = ('[0, 0.2)', '[0.2, 0.4)', '[0.4, 0.6)', '[0.6, 0.8)', '[0.8, 1]')
    return {'daily_trend': [dict(row) for row in reversed(trend)],
            'score_bins': {label: score_counts.get(index, 0) for index, label in enumerate(labels)},
            'block_sources': dict(sources)}


def download_statistics(db_path, **filters):
    where,params=where_clause(**filters)
    with closing(connect(db_path)) as db:
        row=db.execute('''SELECT
            COALESCE(SUM(action='BLOCK' AND (s.source='ips_policy' OR (s.source IS NULL AND c.path_outcome='rejected'))),0) AS path_blocks,
            AVG(duration_ms) AS mean_duration_ms,
            COALESCE(SUM(CASE WHEN c.access_outcome='login_required' THEN 1 ELSE 0 END),0) AS login_required
            FROM access_logs l LEFT JOIN download_context c ON c.event_id=l.id
            LEFT JOIN decision_sources s ON s.event_id=l.id'''+where,params).fetchone()
        return dict(row)


def ips_statistics(db_path):
    """Return only persisted IPS observations; never synthesize dashboard data."""
    with closing(connect(db_path)) as db:
        totals = dict(db.execute('''SELECT COUNT(*) AS total,
            COALESCE(SUM(action='ALLOW'),0) AS allowed,
            COALESCE(SUM(action='MISS'),0) AS missing,
            COALESCE(SUM(action='BLOCK' AND (s.source='ips_policy' OR (s.source IS NULL AND c.path_outcome='rejected'))),0) AS blocked,
            COALESCE(SUM(c.access_outcome='login_required'),0) AS login_required,
            COALESCE(SUM(ml_label='suspicious'),0) AS ids_suspicious
            FROM access_logs l LEFT JOIN download_context c ON c.event_id=l.id
            LEFT JOIN decision_sources s ON s.event_id=l.id''').fetchone())
        reasons = [dict(row) for row in db.execute('''SELECT reason,COUNT(*) AS count
            FROM access_logs l LEFT JOIN download_context c ON c.event_id=l.id
            LEFT JOIN decision_sources s ON s.event_id=l.id
            WHERE action='BLOCK' AND (s.source='ips_policy' OR (s.source IS NULL AND c.path_outcome='rejected'))
            GROUP BY reason ORDER BY count DESC,reason LIMIT 20''')]
        timings = dict(db.execute('''SELECT COUNT(*) AS samples,
            COALESCE(AVG(ids_ms),0) AS ids_avg_ms,
            COALESCE(AVG(ips_ms),0) AS ips_avg_ms,
            COALESCE(AVG(total_ms),0) AS total_avg_ms,
            COALESCE(MAX(total_ms),0) AS total_max_ms FROM processing_timings''').fetchone())
        logs = [dict(row) for row in db.execute('''SELECT l.*,c.path_outcome,c.visibility,c.access_outcome,
            t.ids_ms,t.ips_ms,t.total_ms FROM access_logs l
            LEFT JOIN download_context c ON c.event_id=l.id
            LEFT JOIN decision_sources s ON s.event_id=l.id
            LEFT JOIN processing_timings t ON t.event_id=l.id
            WHERE l.action='BLOCK' AND (s.source='ips_policy' OR (s.source IS NULL AND c.path_outcome='rejected'))
            ORDER BY julianday(l.created_at) DESC,l.id DESC LIMIT 100''')]
        trend = [dict(row) for row in db.execute('''SELECT strftime('%Y-%m-%dT%H:%M',created_at) AS minute,
            COUNT(*) AS total,
            SUM(action='BLOCK' AND (s.source='ips_policy' OR (s.source IS NULL AND c.path_outcome='rejected'))) AS blocked
            FROM access_logs l LEFT JOIN download_context c ON c.event_id=l.id
            LEFT JOIN decision_sources s ON s.event_id=l.id
            GROUP BY minute ORDER BY minute DESC LIMIT 60''')]
    trend.reverse()
    return {'totals': totals, 'reasons': reasons, 'timings': timings, 'logs': logs, 'trend': trend}


def attach_alert_codes(con, events):
    if not events:
        return
    ids = [event['id'] for event in events]
    marks = ','.join('?' for _ in ids)
    codes = {}
    for row in con.execute(
            'SELECT event_id, code FROM event_alert_codes WHERE event_id IN ('
            + marks + ') ORDER BY position', ids):
        codes.setdefault(row['event_id'], []).append(row['code'])
    for event in events:
        event['alert_codes'] = codes.get(event['id']) or event_alert_codes(
            event, event.get('decision_source'))


def recent_logs(db_path, limit=100, action=None, ml_label=None, http_status=None, start=None, end=None):
    where, params = where_clause(action=action, ml_label=ml_label, http_status=http_status, start=start, end=end)
    with closing(connect(db_path)) as con, con:
        query = '''SELECT access_logs.*,decision_sources.source AS decision_source
            FROM access_logs LEFT JOIN decision_sources ON decision_sources.event_id=access_logs.id''' + where + ' ORDER BY julianday(access_logs.created_at) DESC, access_logs.id DESC LIMIT ?'
        params.append(max(1, min(int(limit), 500)))
        rows = [dict(row) for row in con.execute(query, params)]
        attach_alert_codes(con, rows)
        return rows


def insert_security_event(db_path, ip, role, event):
    with closing(connect(db_path)) as con, con:
        con.execute('INSERT INTO security_events(created_at,client_ip,actor_role,event) VALUES (?,?,?,?)',
                    (datetime.now(timezone.utc).isoformat(timespec='seconds'), ip, role, event))


def failed_login_count(db_path, ip, since):
    with closing(connect(db_path)) as con:
        return con.execute("SELECT COUNT(*) FROM security_events WHERE client_ip=? AND event='login_failed' AND created_at>=?",
                           (ip, since)).fetchone()[0]


def recent_security_events(db_path):
    with closing(connect(db_path)) as con:
        return [dict(r) for r in con.execute('SELECT * FROM security_events ORDER BY julianday(created_at) DESC,id DESC LIMIT 30')]


def summary(db_path, **filters):
    where, params = where_clause(**filters)
    with closing(connect(db_path)) as con, con:
        result = dict(con.execute('''SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN action='BLOCK' THEN 1 ELSE 0 END) AS blocked,
            SUM(CASE WHEN action='ALLOW' THEN 1 ELSE 0 END) AS allowed,
            SUM(CASE WHEN ml_label='suspicious' THEN 1 ELSE 0 END) AS suspicious
            FROM access_logs''' + where, params).fetchone())
        return {key: value or 0 for key, value in result.items()}

def failed_password_change_count(db_path, ip, since):
    with closing(connect(db_path)) as con:
        return con.execute("SELECT COUNT(*) FROM security_events WHERE client_ip=? AND event='password_change_failed' AND created_at>=?",(ip,since)).fetchone()[0]


DECISION_SOURCES={'path_policy','ips_policy','authorization','filesystem','ids_enforcement'}


def threat_log_query(query='', action='', ml_label='', source=''):
    if (not isinstance(query,str) or len(query)>500 or action not in {'','ALLOW','BLOCK','MISS'}
            or ml_label not in ({''}|LABELS) or source not in ({''}|DECISION_SOURCES)):
        raise ValueError('Invalid threat log filter')
    clauses=[];params=[]
    if query:
        escaped=query.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')
        clauses.append("(l.requested_path LIKE ? ESCAPE '\\' OR l.client_ip LIKE ? ESCAPE '\\')")
        params.extend(['%'+escaped+'%']*2)
    if action:clauses.append('l.action=?');params.append(action)
    if ml_label:clauses.append('l.ml_label=?');params.append(ml_label)
    if source:clauses.append('s.source=?');params.append(source)
    where=' WHERE '+' AND '.join(clauses) if clauses else ''
    joins=' FROM access_logs l LEFT JOIN decision_sources s ON s.event_id=l.id LEFT JOIN processing_timings t ON t.event_id=l.id'
    return joins, where, params


def paginated_logs(db_path, *, page=1, per_page=50, query='', action='', ml_label='', source=''):
    if type(page) is not int or page < 1 or type(per_page) is not int or per_page not in {25,50,100}:
        raise ValueError('Invalid threat log pagination')
    joins, where, params = threat_log_query(query, action, ml_label, source)
    with closing(connect(db_path)) as db:
        total=db.execute('SELECT COUNT(*)'+joins+where,params).fetchone()[0]
        pages=max(1,math.ceil(total/per_page));page=min(page,pages)
        rows=[dict(row) for row in db.execute('''SELECT l.*,s.source AS decision_source,
            t.ids_ms,t.ips_ms,t.total_ms'''+joins+where+' ORDER BY julianday(l.created_at) DESC,l.id DESC LIMIT ? OFFSET ?',params+[per_page,(page-1)*per_page])]
        attach_alert_codes(db, rows)
    return {'items':rows,'total':total,'page':page,'pages':pages,'per_page':per_page,
            'query':query,'action':action,'ml_label':ml_label,'source':source}


def document_statistics(db_path, paths):
    """Aggregate actual access observations for the read-only document catalog."""
    paths=list(paths)
    if not paths:return {}
    if len(paths)>10000 or any(not isinstance(path,str) for path in paths):raise ValueError('Invalid document catalog')
    marks=','.join('?' for _ in paths)
    with closing(connect(db_path)) as db:
        rows=db.execute('''SELECT requested_path,COUNT(*) AS requests,
            COALESCE(SUM(action='ALLOW'),0) AS downloads,
            COALESCE(SUM(action='BLOCK'),0) AS blocked,
            MAX(created_at) AS last_seen FROM access_logs WHERE requested_path IN ('''+marks+
            ') GROUP BY requested_path',paths)
        return {row['requested_path']:dict(row) for row in rows}
