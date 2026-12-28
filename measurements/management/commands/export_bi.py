import csv
from pathlib import Path
from django.core.management.base import BaseCommand
from django.utils.timezone import localtime
from measurements.models import ImportBatch, Measurement
from measurements.spreadsheet import safe_text


class Command(BaseCommand):
    help = '匯出與 PostgreSQL BI 視圖同欄位的 CSV，適用離線 Power BI 展示'

    def add_arguments(self, parser):
        parser.add_argument('--output', default='reports/bi')

    def handle(self, *args, **options):
        folder = Path(options['output'])
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / 'bi_measurement_fact.csv').open('w', encoding='utf-8-sig', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(['source_id','device_code','product_code','metric','unit','lot','measured_at',
                             'local_date','value','lsl','usl','passed','result'])
            for m in Measurement.objects.select_related('device', 'product').order_by('id').iterator():
                result = 'PASS' if m.passed else 'Below LSL' if m.value < m.lower else 'Above USL'
                local = localtime(m.measured_at)
                writer.writerow([safe_text(s) for s in (m.source_id, m.device.code, m.product.code, m.metric, m.unit, m.lot)]
                                + [local.isoformat(), local.date(), m.value, m.lower, m.upper, m.passed, result])
        with (folder / 'bi_import_quality.csv').open('w', encoding='utf-8-sig', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(['id','source','started_at','accepted','duplicates','rejected'])
            for b in ImportBatch.objects.order_by('id').iterator():
                writer.writerow([b.pk, safe_text(b.source), localtime(b.started_at).isoformat(),
                                 b.accepted, b.duplicates, b.rejected])
        self.stdout.write(self.style.SUCCESS(str(folder)))
