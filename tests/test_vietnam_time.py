from datetime import datetime, timezone

import pytest

from app.log_filters import normalize_filters
from app.vietnam_time import filter_bounds, vietnam_format


@pytest.mark.parametrize(('raw', 'expected'), [
    ('2026-11-26T08:56:30.000Z', '26/11/2026 - 15:56:30'),
    ('2026-11-26T15:56:30+07:00', '26/11/2026 - 15:56:30'),
    ('2026-12-31T17:00:00Z', '01/01/2027 - 00:00:00'),
    ('2024-02-29T16:59:59Z', '29/02/2024 - 23:59:59'),
    ('2024-02-29T17:00:00Z', '01/03/2024 - 00:00:00'),
    ('bad value', '—'),
    (None, '—'),
])
def test_vietnam_format(raw, expected):
    assert vietnam_format(raw) == expected


def test_local_day_and_month_filters_at_utc_previous_day():
    now = datetime(2024, 2, 29, 18, tzinfo=timezone.utc)
    assert filter_bounds('today', None, None, now=now) == (
        '2024-03-01T00:00:00+07:00', '2024-03-01T23:59:59+07:00')
    assert filter_bounds('last_month', None, None, now=now) == (
        '2024-02-01T00:00:00+07:00', '2024-02-29T23:59:59+07:00')
    start, end = filter_bounds('', '29/02/2024', '29/02/2024')
    result = normalize_filters(start=start, end=end)
    assert result['start'] == '2024-02-28T17:00:00+00:00'
    assert result['end'] == '2024-02-29T16:59:59+00:00'


def test_invalid_calendar_dates_and_presets():
    with pytest.raises(ValueError):
        filter_bounds('', '29/02/2026', '')
    with pytest.raises(ValueError):
        filter_bounds('unknown', None, None)

def test_calendar_filter_preserves_history_and_orders_by_instant(tmp_path):
    from contextlib import closing
    from app.database import connect, init_db, recent_logs

    db = tmp_path / 'events.sqlite3'
    init_db(db)
    samples = [
        ('2026-11-27T01:00:00+07:00', 'later.txt'),
        ('2026-11-26T17:00:00Z', 'boundary.txt'),
        ('2026-11-26T16:59:59+00:00', 'previous-day.txt'),
    ]
    with closing(connect(db)) as conn, conn:
        conn.executemany(
            'INSERT INTO access_logs(created_at,client_ip,requested_path,ml_label,action,http_status,reason,duration_ms)'
            " VALUES (?,'localhost',?,'unavailable','ALLOW',200,'fixture',0)", samples)
    start, end = filter_bounds('', '27/11/2026', '27/11/2026')
    rows = recent_logs(db, start=start, end=end)
    assert [(row['created_at'], row['requested_path']) for row in rows] == samples[:2]


@pytest.mark.parametrize(('preset', 'first', 'last'), [
    ('yesterday', '2026-11-26T00:00:00+07:00', '2026-11-26T23:59:59+07:00'),
    ('last24', '2026-11-26T01:00:00+07:00', '2026-11-27T01:00:00+07:00'),
    ('last7', '2026-11-20T01:00:00+07:00', '2026-11-27T01:00:00+07:00'),
    ('last30', '2026-10-28T01:00:00+07:00', '2026-11-27T01:00:00+07:00'),
    ('this_month', '2026-11-01T00:00:00+07:00', '2026-11-30T23:59:59+07:00'),
])
def test_vietnam_date_presets(preset, first, last):
    now = datetime(2026, 11, 26, 18, tzinfo=timezone.utc)
    assert filter_bounds(preset, None, None, now=now) == (first, last)
