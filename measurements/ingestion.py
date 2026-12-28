import csv
import logging
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

from django.db import transaction

from .models import Device, ImportBatch, Measurement, Product, RejectedRow, Specification

logger = logging.getLogger(__name__)
FIELDS = ('source_id', 'device', 'product', 'metric', 'unit', 'measured_at', 'lot', 'value')


def read_rows(path):
    path = Path(path)
    if path.suffix.lower() == '.csv':
        with path.open(encoding='utf-8-sig', newline='') as handle:
            reader = csv.DictReader(handle, strict=True)
            headers = reader.fieldnames or []
            if not set(FIELDS).issubset(headers) or len(set(headers)) != len(headers):
                raise ValueError('CSV 欄位不完整或重複')
            yield from reader
    elif path.suffix.lower() == '.xlsx':
        try:
            import pandas as pd
        except ImportError as exc:
            raise ValueError('Excel 匯入需要 pandas 與 openpyxl') from exc
        frame = pd.read_excel(path, dtype=str, keep_default_na=False)
        if not set(FIELDS).issubset(frame.columns):
            raise ValueError('Excel 欄位不完整')
        yield from frame.to_dict(orient='records')
    else:
        raise ValueError('僅支援 CSV 與 XLSX')


def normalize(row):
    limits = {'source_id': 80, 'device': 20, 'product': 30, 'metric': 30,
              'unit': 12, 'measured_at': 80, 'lot': 50, 'value': 40}
    result = {}
    for field in FIELDS:
        raw = row.get(field)
        value = '' if raw is None else str(raw).strip()
        if not value or len(value) > limits[field]:
            raise ValueError(f'{field}: 缺少資料或長度超限')
        if '\x00' in value or any(0xD800 <= ord(char) <= 0xDFFF for char in value):
            raise ValueError(f'{field}: 含無效字元')
        result[field] = value
    try:
        value = Decimal(result['value'])
        if not value.is_finite() or abs(value) >= Decimal('10000000000'):
            raise ValueError('value: 非有限或超出範圍')
        rounded = value.quantize(Decimal('0.0001'))
        if rounded != value:
            raise ValueError('value: 最多四位小數')
        result['value'] = rounded
    except InvalidOperation as exc:
        raise ValueError('value: 數值格式錯誤') from exc
    try:
        dt = datetime.fromisoformat(result['measured_at'])
        result['measured_at'] = dt.replace(tzinfo=ZoneInfo('Asia/Taipei')) if dt.tzinfo is None else dt
        result['measured_at'].astimezone(timezone.utc).astimezone(ZoneInfo('Asia/Taipei'))
    except (ValueError, OverflowError) as exc:
        raise ValueError('measured_at: 時間格式錯誤') from exc
    return result


@transaction.atomic
def ingest(rows, source):
    batch = ImportBatch.objects.create(source=str(source)[:255])
    devices = {d.code: d for d in Device.objects.filter(active=True)}
    products = {p.code: p for p in Product.objects.all()}
    specs = {(s.product_id, s.metric): s for s in Specification.objects.all()}
    for number, row in enumerate(rows, start=2):
        try:
            data = normalize(row)
            device = devices.get(data['device'])
            product = products.get(data['product'])
            if not device or not product:
                raise ValueError('未知產品或無效設備')
            spec = specs.get((product.pk, data['metric']))
            if not spec or spec.unit != data['unit']:
                raise ValueError('規格不存在或單位不符')
            defaults = dict(device=device, product=product, metric=data['metric'], unit=data['unit'],
                            measured_at=data['measured_at'], lot=data['lot'], value=data['value'],
                            lower=spec.lower, upper=spec.upper,
                            passed=spec.lower <= data['value'] <= spec.upper, batch=batch)
            existing, created = Measurement.objects.get_or_create(source_id=data['source_id'], defaults=defaults)
            if created:
                batch.accepted += 1
            else:
                identity = ('device', 'product', 'metric', 'unit', 'measured_at', 'lot', 'value')
                if any(getattr(existing, field) != defaults[field] for field in identity):
                    raise ValueError('source_id 重複但資料內容不同')
                batch.duplicates += 1
        except ValueError as exc:
            batch.rejected += 1
            RejectedRow.objects.create(batch=batch, row_number=number, reason=str(exc)[:255],
                                       raw={audit_text(k): audit_text(v) for k, v in row.items()})
    batch.save(update_fields=['accepted', 'duplicates', 'rejected'])
    logger.info('Import %s: accepted=%s duplicates=%s rejected=%s', batch.pk, batch.accepted,
                batch.duplicates, batch.rejected)
    return batch


def audit_text(value):
    # PostgreSQL JSONB 拒絕 NUL 與無效 Unicode，將原字元保留為可見的跳脫文字。
    return str(value)[:1000].replace('\x00', r'\u0000').encode(
        'utf-8', errors='backslashreplace',
    ).decode('utf-8')
