"""Measure benign localhost downloads with the explanation worker enabled/disabled."""
import json
import os
import secrets
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from werkzeug.serving import WSGIRequestHandler, make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import create_app


class QuietHandler(WSGIRequestHandler):
    def log_request(self, *args, **kwargs):
        pass


class LocalProvider:
    identity = 'benchmark-mock'
    calls = 0

    def analyze(self, features):
        self.calls += 1
        return dict(why='Local fixture', traversal_type='unknown', risk='unknown',
                    recommendations='Review the local event.')


def peak_memory_bytes():
    if os.name == 'nt':
        return int(subprocess.check_output(['powershell', '-NoProfile', '-Command',
                   f'(Get-Process -Id {os.getpid()}).PeakWorkingSet64'], text=True))
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)


def measure(directory, enabled):
    db = directory / 'logs.sqlite3'
    vault = directory / 'vault'
    vault.mkdir(parents=True)
    marker = b'public benchmark fixture'
    (vault / 'sample.txt').write_bytes(marker)
    provider = LocalProvider()
    app = create_app(dict(TESTING=True, DATABASE=db, FILES_ROOT=vault, ADMIN_PASSWORD=secrets.token_hex(24),
                          AI_EXPLANATION_ADAPTER=provider))
    service = app.extensions['ai_explanations']
    server = make_server('127.0.0.1', 0, app, request_handler=QuietHandler)
    worker = threading.Thread(target=server.serve_forever)
    worker.start()
    try:
        service.set_enabled(enabled)
        client = build_opener(ProxyHandler({}))
        samples = []
        correct = 0
        started = time.perf_counter()
        cpu = time.process_time()
        for _ in range(100):
            begin = time.perf_counter()
            with client.open(f'http://127.0.0.1:{server.server_port}/download?path=sample.txt', timeout=10) as response:
                correct += response.status == 200 and response.read() == marker
            samples.append(1000 * (time.perf_counter() - begin))
        cpu_seconds = time.process_time() - cpu
        wall_seconds = time.perf_counter() - started
        service.queue.join()
        with closing(sqlite3.connect(db)) as con:
            ids, ips = con.execute('SELECT AVG(ids_ms), AVG(ips_ms) FROM processing_timings').fetchone()
            suspicious, scored = con.execute("SELECT SUM(ml_label='suspicious'),COUNT(ml_score) FROM access_logs").fetchone()
        cuts = statistics.quantiles(samples, n=100, method='inclusive')
        return dict(worker_enabled=enabled, requests=len(samples), correct_downloads=correct,
                    model_scored=scored, benign_flagged=suspicious, mock_calls=provider.calls,
                    mean_ms=statistics.mean(samples), median_ms=statistics.median(samples),
                    p95_ms=cuts[94], p99_ms=cuts[98], mean_ids_ms=ids, mean_ips_ms=ips,
                    process_cpu_seconds=cpu_seconds, wall_seconds=wall_seconds,
                    process_peak_working_set_bytes=peak_memory_bytes())
    finally:
        server.shutdown()
        worker.join()
        server.server_close()
        service.close()
        app.extensions['recovery_mail'].close()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        results = [measure(Path(tmp) / str(enabled), enabled) for enabled in (False, True)]
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out = ROOT / 'docs' / 'evidence' / f'download_benchmark_{stamp}.json'
    out.write_text(json.dumps(results, indent=2), encoding='utf8')
    print(out.name)
