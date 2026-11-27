from app import create_app
from app.ai_explanations import GeminiNativeProvider, ExplanationService
from app.database import automation_statistics, download_statistics, init_db, insert_log, ips_statistics


def test_explanation_cache_keeps_languages_separate(tmp_path):
    prompts = []

    class RecordingProvider(GeminiNativeProvider):
        def analyze(self, features):
            prompts.append(self.payload(features)['messages'][0]['content'])
            return dict(why='fixture', traversal_type='fixture', risk='low', recommendations='fixture')

    service = ExplanationService(tmp_path / 'sidecar.db', RecordingProvider('fixture-only-key', 'demo'))
    try:
        service.set_enabled(True)
        for event_id, locale in enumerate(('vi', 'en', 'en'), start=1):
            assert service.submit(event_id, 'fixture.txt', 'ALLOW', True, locale)
            service.queue.join()
        assert [item['locale'] for item in service.intelligence()['items']] == ['en', 'en', 'vi']
        assert len(prompts) == 2
        assert 'Vietnamese' in prompts[0] and 'English' in prompts[1]
    finally:
        service.close()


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
        app.extensions['ai_explanations'].close()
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
