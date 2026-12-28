import csv
from pathlib import Path
from zipfile import BadZipFile
from django.core.management.base import BaseCommand, CommandError
from measurements.ingestion import ingest, read_rows


class Command(BaseCommand):
    help = '匯入 CSV 或 XLSX，記錄成功、重複與錯誤資料'

    def add_arguments(self, parser):
        parser.add_argument('file')

    def handle(self, *args, **options):
        path = Path(options['file'])
        try:
            batch = ingest(read_rows(path), path.name)
        except (ValueError, OSError, ImportError, csv.Error, BadZipFile) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f'Batch={batch.pk} accepted={batch.accepted} duplicates={batch.duplicates} rejected={batch.rejected}'))
