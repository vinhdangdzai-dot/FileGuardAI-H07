from app import create_app
from app.database import automation_statistics, download_statistics, init_db, insert_log, ips_statistics


def test_locale_preserves_filename_and_access(tmp_path):
    root = tmp_path / 'vault'
    root.mkdir()
    (root / 'Tài khoản.txt').write_text('public', encoding='utf8')
    app = create_app({'TESTING': True, 'DATABASE': tmp_path / 'events.db', 'FILES_ROOT': root})
    try:
        client = app.test_client()
        client.set_cookie('cgs_locale', 'en')
        page = client.get('/').get_data(as_text=True)
        assert '/static/flags/en.svg' in page and 'data-locale-choice="vi"' in page
        assert client.get('/static/flags/vi.svg').mimetype == 'image/svg+xml'
        assert client.get('/static/flags/en.svg').mimetype == 'image/svg+xml'
        assert 'lang="en"' in page and 'Protected file vault' in page and 'Tài khoản.txt' in page
        assert client.get('/admin/settings').status_code in (302, 403)
        assert client.get('/dashboard/overview-metrics').status_code in (302, 403)
        client.set_cookie('cgs_locale', 'unsupported')
        assert 'lang="vi"' in client.get('/').get_data(as_text=True)
    finally:
        app.extensions['recovery_mail'].close()


def test_dashboard_counts_observed_scores_and_block_sources(tmp_path):
    db = tmp_path / 'events.db'
    init_db(db)
    for source, score, label in [('ips_policy', None, 'error'), ('ids_enforcement', .99, 'suspicious')]:
        insert_log(db, 'localhost', 'fixture.txt', score, label, 'BLOCK', 403, 'test', 2,
                   decision_source=source)
    assert download_statistics(db)['path_blocks'] == 1
    ips = ips_statistics(db)
    assert ips['totals']['blocked'] == 1
    assert len(ips['logs']) == 1
    assert ips['trend'][0]['blocked'] == 1
    assert automation_statistics(db)['total_analyzed'] == 1

def test_dashboard_distributions_aggregate_history_and_bucket_vietnam_days(tmp_path):
    from contextlib import closing
    from app.database import connect, dashboard_distributions

    db = tmp_path / 'history.sqlite3'
    init_db(db)
    with closing(connect(db)) as con, con:
        con.executemany(
            "INSERT INTO access_logs(created_at,client_ip,requested_path,ml_score,ml_label,action,http_status,reason,duration_ms)"
            " VALUES(?,'localhost','fixture.txt',.7,'suspicious',?,?,'fixture',1)",
            [('2026-11-26T17:00:00Z', 'BLOCK', 403)] * 101
            + [('2026-11-26T16:59:59Z', 'ALLOW', 200)],
        )
    result = dashboard_distributions(db)
    assert result['daily_trend'] == [{'day': '2026-11-26', 'events': 1}, {'day': '2026-11-27', 'events': 101}]
    assert result['score_bins']['[0.6, 0.8)'] == 102
    assert result['block_sources'] == {'legacy': 101}
    assert dashboard_distributions(db, action='ALLOW')['block_sources'] == {}
