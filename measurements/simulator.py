import random
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

METRICS = {'voltage': ('V', 4.5, 5.5), 'current': ('A', 0.8, 1.2),
           'resistance': ('ohm', 95, 105), 'temperature': ('C', 20, 40)}


def simulate(start: date, days=14, per_device=12, seed=42):
    """可重現的模擬讀值；不連線、不操作真實儀器。"""
    tz = ZoneInfo('Asia/Taipei')
    for day in range(days):
        current = start + timedelta(days=day)
        base = datetime.combine(current, time(8), tzinfo=tz)
        for device in range(1, 6):
            # 同一設備每天有自己的序列，日期區間與樣本數不會改變既有讀值。
            rng = random.Random(f'{seed}:{current}:{device}')
            for sample in range(per_device):
                for metric, (unit, lower, upper) in METRICS.items():
                    center = (lower + upper) / 2
                    sigma = (upper - lower) / 8
                    value = rng.gauss(center, sigma)
                    if rng.random() < (0.07 if device == 3 else 0.02):
                        value = upper + sigma * rng.random() + 0.0001
                    yield {'source_id': f'SIM-{seed}-{current}-{device}-{sample}-{metric}',
                           'device': f'EQ-{device:03}', 'product': 'P-001', 'metric': metric,
                           'unit': unit, 'lot': f'LOT-{current:%Y%m%d}',
                           'measured_at': (base + timedelta(minutes=sample * 5)).isoformat(),
                           'value': f'{value:.4f}'}
