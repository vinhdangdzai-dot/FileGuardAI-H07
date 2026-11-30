"""Allowlisted CSV and XLSX reporting for authenticated SOC users."""
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
import io
import re

from flask import abort, g, request, send_file

VIETNAM = timezone(timedelta(hours=7))
DANGEROUS = ('=', '+', '-', '@', '＝', '＋', '－', '＠')
INVALID_XML = re.compile(r'[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]')


def export_filters():
    selection = request.form.get('selection', 'filtered')
    if selection not in {'filtered', 'all'}:
        abort(400)
    return request.form if selection == 'filtered' else {}


def csv_value(value):
    if isinstance(value, str) and (value.startswith(('\t', '\r', '\n')) or
                                   value.lstrip().lstrip('\ufeff').lstrip().startswith(DANGEROUS)):
        return "'" + value
    return value


def download_report(name, fields, rows):
    kind = request.form.get('format', 'csv')
    if kind == 'csv':
        buf = io.StringIO(newline='')
        writer = csv.writer(buf, quoting=csv.QUOTE_ALL)
        writer.writerow(fields)
        writer.writerows([csv_value(row[key]) for key in fields] for row in rows)
        output = io.BytesIO(buf.getvalue().encode('utf-8-sig'))
        mime = 'text/csv'
    elif kind == 'xlsx':
        output = workbook(name, fields, rows)
        mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    else:
        abort(400)
    return send_file(output, as_attachment=True, download_name=f'{name}.{kind}', mimetype=mime)


def workbook(name, fields, rows):
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    book = Workbook(write_only=True)
    summary = book.create_sheet('Tổng hợp')
    summary.column_dimensions['A'].width = 29
    summary.column_dimensions['B'].width = 45
    colors = {'ALLOW': ('DCFCE7', '166534'), 'BLOCK': ('FEE2E2', '991B1B'),
              'NOT FOUND': ('FEF3C7', '92400E')}
    header_style = PatternFill('solid', fgColor='163554'), Font(color='FFFFFF', bold=True)
    action_styles = {label: (PatternFill('solid', fgColor=fill), Font(color=font, bold=True))
                     for label, (fill, font) in colors.items()}
    action_totals = Counter()
    count = 0

    def cell(target, value, key='', header=False):
        if isinstance(value, str):
            value = INVALID_XML.sub('�', value)[:32767]
        result = WriteOnlyCell(target, value=value)
        if isinstance(value, str):
            result.data_type = 's'
        if header:
            result.fill, result.font = header_style
        elif key == 'action' and value in action_styles:
            result.fill, result.font = action_styles[value]
        elif key in {'ml_score', 'score'} or key.endswith(('_ms', '_us_per_path')):
            result.number_format = '0.000'
        elif isinstance(value, datetime):
            result.number_format = 'dd/mm/yyyy hh:mm:ss'
        return result

    def detail(index):
        target = book.create_sheet('Chi tiết' if index == 1 else f'Chi tiết {index}')
        target.freeze_panes = 'A2'
        for i, key in enumerate(fields, 1):
            target.column_dimensions[get_column_letter(i)].width = (
                58 if key in {'path', 'requested_path', 'reason', 'display_name'} else max(16, min(36, len(key) + 5)))
        target.append([cell(target, key, header=True) for key in fields])
        return target

    sheet = detail(1)
    detail_count = 0
    for row in rows:
        if detail_count == 1048575:
            sheet.auto_filter.ref = f'A1:{get_column_letter(len(fields))}{detail_count + 1}'
            sheet = detail(len(book.worksheets))
            detail_count = 0
        values = []
        for key in fields:
            value = row[key]
            if key == 'action':
                if value == 'MISS':
                    value = 'NOT FOUND'
                if value in colors:
                    action_totals[value] += 1
            if key in {'created', 'updated'} and isinstance(value, (int, float)):
                value = datetime.fromtimestamp(value, VIETNAM).replace(tzinfo=None)
            if isinstance(value, str) and key.endswith('_at'):
                try:
                    timestamp = datetime.fromisoformat(value)
                    value = (timestamp.replace(tzinfo=timestamp.tzinfo or timezone.utc)
                             .astimezone(VIETNAM).replace(tzinfo=None))
                except ValueError:
                    pass
            values.append(cell(sheet, value, key))
        sheet.append(values)
        count += 1
        detail_count += 1
    sheet.auto_filter.ref = f'A1:{get_column_letter(len(fields))}{detail_count + 1}'
    summary.freeze_panes = 'A2'
    summary.append([cell(summary, 'CANH GÁC SỐ', header=True), cell(summary, name, header=True)])
    summary.append([cell(summary, 'Người xuất'), cell(summary, g.account['display_name'])])
    summary.append([cell(summary, 'Thời gian xuất (UTC+7)'), cell(summary, datetime.now(VIETNAM).replace(tzinfo=None))])
    summary.append([cell(summary, 'Tổng số dòng'), cell(summary, count)])
    if 'action' in fields and action_totals:
        for label in colors:
            summary.append([cell(summary, label, 'action'), cell(summary, action_totals[label])])
    output = io.BytesIO()
    book.save(output)
    output.seek(0)
    return output
