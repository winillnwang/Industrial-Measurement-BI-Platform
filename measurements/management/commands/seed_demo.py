from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.core.management.base import BaseCommand, CommandError
from django.utils.timezone import localdate

from measurements.ingestion import ingest
from measurements.models import Device, Measurement, Product, Specification
from measurements.simulator import METRICS, simulate


class Command(BaseCommand):
    help = '建立可重現的模擬設備、產品規格與量測資料'

    def add_arguments(self, parser):
        parser.add_argument('--start')
        parser.add_argument('--days', type=int, default=14)
        parser.add_argument('--samples', type=int, default=12)
        parser.add_argument('--if-empty', action='store_true', help='資料庫已有量測資料時略過')

    @transaction.atomic
    def handle(self, *args, **options):
        if options['if_empty'] and Measurement.objects.exists():
            return
        days, samples = options['days'], options['samples']
        if not 1 <= days <= 365 or not 1 <= samples <= 100:
            raise CommandError('days 1–365；samples 1–100')
        try:
            start = date.fromisoformat(options['start']) if options['start'] else localdate() - timedelta(days=days-1)
            stop = start + timedelta(days=days)
        except (ValueError, OverflowError) as exc:
            raise CommandError('日期格式為 YYYY-MM-DD，且日期區間須在支援範圍內') from exc
        for number in range(1, 6):
            Device.objects.get_or_create(code=f'EQ-{number:03}', defaults={'name': f'模擬測試設備 {number}'})
        product, _ = Product.objects.get_or_create(code='P-001', defaults={'name': '模擬電源模組'})
        for metric, (unit, lower, upper) in METRICS.items():
            Specification.objects.get_or_create(product=product, metric=metric,
                                                defaults={'unit': unit, 'lower': lower, 'upper': upper})
        tz = ZoneInfo('Asia/Taipei')
        saved_values = dict(Measurement.objects.filter(
            batch__source='SIMULATED', source_id__startswith='SIM-42-',
            measured_at__gte=datetime.combine(start, time.min, tz),
            measured_at__lt=datetime.combine(stop, time.min, tz),
        ).values_list('source_id', 'value'))
        rows = simulate(start, days, samples)
        # 保留舊版模擬器已寫入的讀值，仍由 ETL 比對其餘欄位。
        batch = ingest((dict(row, value=saved_values.get(row['source_id'], row['value']))
                        for row in rows), 'SIMULATED')
        self.stdout.write(self.style.SUCCESS(f'Accepted={batch.accepted} duplicates={batch.duplicates} rejected={batch.rejected}'))
