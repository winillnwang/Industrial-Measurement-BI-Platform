import csv
import io
import json
from datetime import date
from unittest.mock import MagicMock

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from measurements.models import ImportBatch, Measurement, RejectedRow
from measurements.ingestion import ingest
from measurements.simulator import simulate
from measurements.analytics import summarize, statistics

pytestmark = pytest.mark.django_db


@pytest.fixture
def seeded():
    call_command('seed_demo', start='2026-12-01', days=2, samples=3)


def test_seed_is_idempotent(seeded):
    count = Measurement.objects.count()
    assert count == 120
    call_command('seed_demo', start='2026-12-01', days=2, samples=3)
    assert Measurement.objects.count() == count


def test_seed_preserves_existing_readings_when_window_or_sample_count_changes(seeded):
    row = Measurement.objects.get(source_id='SIM-42-2026-12-02-1-0-voltage')
    Measurement.objects.filter(pk=row.pk).update(value='5.0000')
    call_command('seed_demo', start='2026-12-02', days=2, samples=4)
    batch = ImportBatch.objects.latest('id')
    assert (batch.accepted, batch.duplicates, batch.rejected) == (100, 60, 0)
    row.refresh_from_db()
    assert row.value == 5
    call_command('seed_demo', if_empty=True)
    assert ImportBatch.objects.latest('id') == batch
    original = list(simulate(date(2026, 12, 1), days=2, per_device=3))
    overlap = {r['source_id']: r for r in simulate(date(2026, 12, 2), days=2, per_device=4)}
    assert all(overlap[r['source_id']] == r for r in original if r['source_id'] in overlap)


def test_invalid_and_conflicting_rows(seeded):
    row = next(simulate(date(2026, 12, 1), 1, 3))
    assert ingest([row], 'duplicate').duplicates == 1
    bad_row = dict(row, value='NaN')
    conflicting = dict(row, value='9.0000')
    invalid_unit = dict(row, source_id='new-id', unit='BAD')
    batch = ingest([bad_row, conflicting, invalid_unit], 'invalid')
    assert batch.rejected == 3
    assert RejectedRow.objects.filter(batch=batch).count() == 3


def test_invalid_text_is_audited_without_rolling_back_valid_rows(seeded):
    original = next(simulate(date(2026, 12, 1), 1, 3))
    malformed = dict(original, source_id='malformed', lot='lot\x00\ud800')
    valid = dict(original, source_id='valid')
    batch = ingest([malformed, valid], 'invalid text')
    assert (batch.accepted, batch.rejected) == (1, 1)
    assert batch.errors.get().raw['lot'] == r'lot\u0000\ud800'


def test_malformed_csv_rolls_back_batch(tmp_path, seeded):
    file = tmp_path / 'malformed.csv'
    with file.open('w', newline='', encoding='utf-8') as handle:
        row = next(simulate(date(2026, 12, 1), 1, 3))
        row['source_id'] = 'csv-before-error'
        writer = csv.DictWriter(handle, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)
        handle.write('"unterminated')
    with pytest.raises(CommandError, match='unexpected end of data'):
        call_command('import_measurements', str(file))
    assert not Measurement.objects.filter(source_id='csv-before-error').exists()
    assert not ImportBatch.objects.filter(source=file.name).exists()


def test_quality_and_spc(seeded):
    result = summarize(Measurement.objects.all())
    assert result['passed'] + result['failed'] == result['total'] == 120
    qs = Measurement.objects.filter(device__code='EQ-001', metric='voltage')
    stats = statistics(qs)
    assert stats['count'] == 6
    assert stats['cp'] > 0
    with pytest.raises(ValueError):
        statistics(Measurement.objects.all())


def test_empty_and_constant(seeded):
    assert summarize(Measurement.objects.none())['yield_rate'] is None
    qs = Measurement.objects.filter(device__code='EQ-001', metric='voltage')
    qs.update(value=5)
    assert statistics(qs)['cpk'] is None


def test_dashboard_and_export(client, seeded):
    user = get_user_model().objects.create_user(username='viewer', password='test-secret')
    client.force_login(user)
    response = client.get('/')
    assert response.status_code == 200
    assert '120' in response.content.decode()
    assert client.get('/?start=invalid').status_code == 400
    assert client.get('/export/?device=EQ-001').content.count(b'\n') == 25


def test_api_auth_and_filter(client, seeded):
    assert client.get('/api/summary/').status_code in (401, 403)
    user = get_user_model().objects.create_user(username='tester', password='test-secret')
    client.force_login(user)
    assert client.get('/api/measurements/').status_code == 200
    assert client.get('/api/summary/?device=EQ-001').json()['total'] == 24
    assert client.get('/api/summary/?start=2026-12-02&end=2026-12-02').json()['total'] == 60
    assert client.get('/api/summary/?end=wrong').status_code == 400
    assert client.get('/api/spc/').status_code == 400
    assert client.get('/api/spc/?device=EQ-001&metric=voltage').json()['count'] == 6


def test_csv_reports(tmp_path, seeded):
    call_command('export_report', period='weekly', end='2026-12-02', output=str(tmp_path))
    files = list(tmp_path.glob('*.csv'))
    assert len(files) == 4
    assert '120' in next(tmp_path.glob('*summary.csv')).read_text(encoding='utf-8-sig')


def test_bi_export(tmp_path, seeded):
    call_command('export_bi', output=str(tmp_path))
    with (tmp_path / 'bi_measurement_fact.csv').open(encoding='utf-8-sig', newline='') as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 120
    assert {'local_date', 'device_code', 'passed', 'lsl', 'usl'}.issubset(rows[0])


def test_sample_csv_import(seeded):
    call_command('import_measurements', 'data/sample_measurements.csv')
    batch = ImportBatch.objects.latest('id')
    assert (batch.accepted, batch.duplicates, batch.rejected) == (3, 1, 1)


def test_https_json_import(monkeypatch, seeded):
    response = MagicMock()
    response.__enter__.return_value = response
    response.geturl.return_value = 'https://authorized.example/readings'
    row = dict(next(simulate(date(2026, 12, 1), 1, 3)), source_id='external-reading')
    response.read.return_value = json.dumps({'results': [row]}).encode()
    connection = MagicMock()
    connection.open.return_value = response
    monkeypatch.setattr('measurements.management.commands.import_api.build_opener', lambda *_: connection)
    call_command('import_api', 'https://authorized.example/readings')
    assert Measurement.objects.filter(source_id='external-reading').exists()


def test_excel_import_and_report(tmp_path, seeded):
    pd = pytest.importorskip('pandas')
    openpyxl = pytest.importorskip('openpyxl')
    from measurements.models import Device

    Device.objects.filter(code='EQ-001').update(code='=external')
    row = dict(next(simulate(date(2026, 12, 1), 1, 3)), source_id='excel-reading', device='EQ-002')
    input_file = tmp_path / 'input.xlsx'
    pd.DataFrame([row]).to_excel(input_file, index=False)
    call_command('import_measurements', str(input_file))
    assert Measurement.objects.filter(source_id='excel-reading').exists()
    call_command('export_report', period='weekly', end='2026-12-02', output=str(tmp_path), excel=True)
    with next(tmp_path.glob('weekly_*.xlsx')).open('rb') as report:
        workbook = openpyxl.load_workbook(report, read_only=True)
        assert workbook.sheetnames == ['summary', 'daily', 'devices', 'reasons']
        assert workbook['summary']['A2'].value == 121
        assert workbook['devices']['A2'].value == "'=external"
        workbook.close()


def test_scientific_analysis():
    pytest.importorskip('pandas')
    pytest.importorskip('scipy')
    call_command('seed_demo', start='2026-12-01', days=2, samples=10)
    output = io.StringIO()
    call_command('analyze_measurements', metric='voltage', stdout=output)
    results = json.loads(output.getvalue())
    assert len(results) == 5
    assert all(row['count'] == 20 and 0 <= row['normality_p'] <= 1 for row in results)


def test_visa_sim():
    pytest.importorskip('pyvisa_sim')
    output = io.StringIO()
    call_command('visa_demo', stdout=output)
    assert 'Demo,VirtualMeter,0001,1.0' in output.getvalue()
    assert '5.0123 V' in output.getvalue()
