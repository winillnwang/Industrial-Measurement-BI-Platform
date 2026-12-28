import csv
from pathlib import Path
from datetime import date, timedelta
from django.core.management.base import BaseCommand, CommandError
from django.utils.timezone import localdate
from measurements.analytics import summarize
from measurements.spreadsheet import safe_text
from measurements.views import filtered


class Command(BaseCommand):
    help = '將量測品質摘要輸出成每日、每週或每月 CSV / Excel 報表'

    def add_arguments(self, parser):
        parser.add_argument('--period', choices=['daily', 'weekly', 'monthly'], default='daily')
        parser.add_argument('--end')
        parser.add_argument('--output', default='reports')
        parser.add_argument('--excel', action='store_true')

    def handle(self, *args, **options):
        try:
            end = date.fromisoformat(options['end']) if options['end'] else localdate()
            period = options['period']
            start = end if period == 'daily' else end - timedelta(days=6) if period == 'weekly' else end.replace(day=1)
            queryset = filtered({'start': str(start), 'end': str(end)})
        except (ValueError, OverflowError) as exc:
            raise CommandError('日期格式為 YYYY-MM-DD，且日期區間須在支援範圍內') from exc
        result = summarize(queryset)
        folder = Path(options['output'])
        folder.mkdir(parents=True, exist_ok=True)
        base = folder / f'{period}_{start}_{end}'
        datasets = {'summary': [{k: result[k] for k in ('total', 'passed', 'failed', 'yield_rate')}],
                    'daily': result['daily'], 'devices': result['devices'], 'reasons': result['reasons']}
        fields = {'summary': ['total','passed','failed','yield_rate'], 'daily': ['date','total','yield_rate'],
                  'devices': ['device','total','fail_rate'], 'reasons': ['reason','count']}
        for rows in datasets.values():
            for row in rows:
                row.update({key: safe_text(value) for key, value in row.items()})
        if options['excel']:
            try:
                import pandas as pd
                with pd.ExcelWriter(base.with_suffix('.xlsx'), engine='openpyxl') as writer:
                    for name, rows in datasets.items():
                        pd.DataFrame(rows, columns=fields[name]).to_excel(writer, sheet_name=name, index=False)
            except ImportError as exc:
                raise CommandError('Excel 輸出需要 pandas 與 openpyxl') from exc
        else:
            for name, rows in datasets.items():
                with Path(f'{base}_{name}.csv').open('w', encoding='utf-8-sig', newline='') as handle:
                    writer = csv.DictWriter(handle, fieldnames=fields[name])
                    writer.writeheader()
                    writer.writerows(rows)
        self.stdout.write(self.style.SUCCESS(str(base)))
