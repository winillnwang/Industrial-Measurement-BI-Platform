import json
import os
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.core.management.base import BaseCommand, CommandError
from measurements.ingestion import ingest


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Command(BaseCommand):
    help = '從操作人員指定的 HTTP(S) JSON API 讀取量測資料陣列'

    def add_arguments(self, parser):
        parser.add_argument('url')

    def handle(self, *args, **options):
        url = options['url']
        parsed = urlparse(url)
        if parsed.scheme != 'https' or not parsed.hostname:
            raise CommandError('請使用受信任的 HTTPS API')
        headers = {'Accept': 'application/json'}
        if os.getenv('MEASUREMENT_API_TOKEN'):
            headers['Authorization'] = 'Bearer ' + os.environ['MEASUREMENT_API_TOKEN']
        try:
            with build_opener(NoRedirect()).open(Request(url, headers=headers), timeout=15) as response:
                if urlparse(response.geturl()).hostname != parsed.hostname:
                    raise ValueError('API 重新導向到不同主機')
                payload = response.read(10_000_001)
                if len(payload) > 10_000_000:
                    raise ValueError('API 回應超過 10 MB')
            rows = json.loads(payload)
            if isinstance(rows, dict):
                rows = rows.get('results')
            if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
                raise ValueError('API 需提供 JSON 物件陣列或 results 陣列')
        except (OSError, ValueError) as exc:
            raise CommandError('讀取 API 失敗，請檢查來源與資料格式') from exc
        batch = ingest(rows, f'API:{parsed.hostname}')
        self.stdout.write(self.style.SUCCESS(f'Accepted={batch.accepted} duplicates={batch.duplicates} rejected={batch.rejected}'))
