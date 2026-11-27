"""Capture SOC pages using a real localhost server and an isolated database."""
import json
import secrets
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / '.verification/ui_browser_lib')]

from app import create_app
from playwright.sync_api import sync_playwright
from tools.mfa_fixture import complete_browser
from werkzeug.serving import WSGIRequestHandler, make_server


class QuietHandler(WSGIRequestHandler):
    def log_request(self, *args, **kwargs):
        pass


def main(browser_path, matrix=False):
    out = ROOT / 'docs/evidence' / datetime.now(timezone.utc).strftime('step5_%Y%m%dT%H%M%S%fZ')
    if matrix:
        out = out.with_name(out.name.replace('step5_', 'acceptance_'))
    out.mkdir()
    checks, errors = [], []
    routes = {
        'public': '/', 'overview': '/dashboard', 'logs': '/dashboard/threat-logs',
        'ids': '/dashboard/ai-detection', 'gemini': '/dashboard/gemini-intelligence',
        'documents': '/admin/documents', 'evaluation': '/dashboard/ai-evaluation',
        'training': '/dashboard/ai-training', 'settings': '/admin/settings',
        'alerts': '/dashboard/alerts', 'ips': '/admin/ips', 'accounts': '/admin/accounts',
        'mfa': '/account/mfa', 'password': '/account/password',
    }
    try:
        with TemporaryDirectory(dir=ROOT) as runtime, sync_playwright() as playwright:
            tmp = Path(runtime)
            password = secrets.token_hex(24)
            app = create_app({'TESTING': True, 'CSRF_ENABLED': True, 'SECRET_KEY': secrets.token_hex(32),
                              'DATABASE': tmp / 'events.sqlite3', 'ADMIN_PASSWORD': password})
            server = make_server('127.0.0.1', 0, app, threaded=True, request_handler=QuietHandler)
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                origin = f'http://127.0.0.1:{server.server_port}'
                browser = playwright.chromium.launch(executable_path=browser_path, args=['--disable-gpu'])
                page = browser.new_page(viewport={'width': 1440, 'height': 1000})
                page.on('pageerror', lambda error: errors.append(type(error).__name__))
                page.on('console', lambda msg: errors.append('console error') if msg.type == 'error' else None)
                page.on('response', lambda response: errors.append(f'{response.status} {urlsplit(response.url).path}') if response.status >= 400 else None)
                page.goto(origin + '/login')
                page.screenshot(path=out / 'login-1440.png')
                page.locator('input[name=password]').fill(password)
                page.locator('form[data-navigation-form] button[type=submit]').click()
                complete_browser(page)
                # Record one genuine successful local request for the dashboard.
                response = page.request.get(origin + '/download', params={'path': 'tailieu/chuong1.pdf'})
                checks.append({'check': 'local download', 'pass': response.status == 200})
                widths = (1920, 1440, 768, 390) if matrix else (1440, 768, 390)
                combinations = [('en','light'), ('en','dark'), ('vi','light'), ('vi','dark')] if matrix else [('vi','dark')]
                for locale,theme in combinations:
                    prefix = f'{locale}-{theme}-' if matrix else ''
                    if matrix:
                        page.goto(origin + '/dashboard/threat-logs?q=chuong1.pdf')
                        if page.locator('html').get_attribute('lang') != locale:
                            page.locator('#display-locale').click()
                            page.locator(f'[data-locale-choice="{locale}"]').click()
                            page.wait_for_selector(f'html[lang="{locale}"]')
                        checks.append({'check':'locale preserves authenticated search','locale':locale,
                                       'pass':page.locator('#q').input_value() == 'chuong1.pdf'})
                        page.locator('#theme-toggle').click()
                        page.locator(f'[data-theme-choice="{theme}"]').click()
                    for width in widths:
                        page.set_viewport_size({'width': width, 'height': 1000})
                        for name, route in routes.items():
                            response = page.goto(origin + route, wait_until='networkidle')
                            overflow = page.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
                            charts = page.locator('canvas').evaluate_all(
                                '(nodes) => nodes.every(n => !!window.Chart?.getChart(n))')
                            checks.append({'page': name, 'width': width, 'locale': locale, 'theme': theme, 'status': response.status,
                                           'overflow': overflow, 'charts': charts,
                                           'pass': response.status == 200 and not overflow and charts
                                           and page.locator('html').get_attribute('lang') == locale
                                           and (not matrix or page.locator('html').get_attribute('data-bs-theme') == theme)})
                            if not matrix or (width == 1440 and name in {'public','overview','gemini'}):
                                page.screenshot(path=out / f'{prefix}{name}-{width}.png', full_page=True)
                page.goto(origin + '/dashboard/threat-logs')
                page.locator('#q').fill('chuong1.pdf')
                page.get_by_role('button', name='Áp dụng bộ lọc').click()
                page.wait_for_url('**/dashboard/threat-logs?q=**')
                matching_rows = page.locator('tbody tr').filter(has_text='tailieu/chuong1.pdf').count()
                checks.append({'check': 'path search', 'matching_rows': matching_rows,
                               'pass': matching_rows == 1})
                page.locator('.sidebar-toggle').click()
                checks.append({'check': 'mobile drawer opens', 'pass': page.locator('.sidebar-toggle').get_attribute('aria-expanded') == 'true'})
                page.keyboard.press('Escape')
                checks.append({'check': 'Escape closes drawer', 'pass': page.locator('.sidebar-toggle').get_attribute('aria-expanded') == 'false'})
                browser.close()
            finally:
                server.shutdown()
                worker.join()
                app.extensions['recovery_mail'].close()
                app.extensions['ai_explanations'].close()
    finally:
        (out / 'results.json').write_text(json.dumps({'checks': checks, 'errors': errors}, indent=2), encoding='utf-8')
        print(out.relative_to(ROOT))
        print(f'{sum(x["pass"] for x in checks)}/{len(checks)} passed, {len(errors)} browser errors')
    return 0 if checks and all(check['pass'] for check in checks) and not errors else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1], '--matrix' in sys.argv[2:]))
