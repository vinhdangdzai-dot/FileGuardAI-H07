from datetime import datetime, time, timedelta, timezone
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    VIETNAM = ZoneInfo('Asia/Ho_Chi_Minh')
except ZoneInfoNotFoundError:
    # Windows installations without IANA data still support the current UTC+7 offset.
    VIETNAM = timezone(timedelta(hours=7), 'Asia/Ho_Chi_Minh')
DATE = '%d/%m/%Y'
TIME = '%H:%M:%S'


def vietnam_format(value, part='datetime', missing='—'):
    try:
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace('Z', '+00:00'))
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            value = datetime.fromtimestamp(value, timezone.utc)
        if not isinstance(value, datetime):
            return missing
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(VIETNAM).strftime({'date': DATE, 'time': TIME, 'datetime': DATE + ' - ' + TIME}[part])
    except (ValueError, OverflowError, OSError):
        return missing


def filter_bounds(preset, start, end, *, now=None):
    if not preset:
        def boundary(value, clock):
            if value and re.fullmatch(r'[0-9]{2}/[0-9]{2}/[0-9]{4}', value):
                day = datetime.strptime(value, DATE).date()
                return datetime.combine(day, clock, VIETNAM).isoformat()
            return value
        return boundary(start, time.min), boundary(end, time(23, 59, 59))
    local = (now or datetime.now(timezone.utc)).astimezone(VIETNAM)
    midnight = datetime.combine(local.date(), time.min, VIETNAM)
    month = midnight.replace(day=1)
    if preset in {'last24','last7','last30'}:
        hours = {'last24':24,'last7':168,'last30':720}[preset]
        return (local - timedelta(hours=hours)).isoformat(), local.isoformat()
    next_month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
    intervals = {
        'today': (midnight, midnight + timedelta(days=1)),
        'yesterday': (midnight - timedelta(days=1), midnight),
        'this_month': (month, next_month),
        'last_month': ((month - timedelta(days=1)).replace(day=1), month),
    }
    if preset not in intervals:
        raise ValueError('Unknown calendar preset')
    first, after = intervals[preset]
    return first.isoformat(), (after - timedelta(seconds=1)).isoformat()
