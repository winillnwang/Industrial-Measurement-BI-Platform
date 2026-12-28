from collections import Counter, defaultdict
from statistics import mean, stdev

from .models import Measurement


def summarize(queryset):
    rows = list(queryset.select_related('device', 'product').order_by('measured_at', 'id'))
    count = len(rows)
    failures = sum(not row.passed for row in rows)
    daily = defaultdict(lambda: [0, 0])
    devices = defaultdict(lambda: [0, 0])
    reasons = Counter()
    from django.utils.timezone import localtime
    for row in rows:
        day = localtime(row.measured_at).date().isoformat()
        for group in (daily[day], devices[row.device.code]):
            group[0] += 1
            group[1] += int(row.passed)
        if not row.passed:
            reasons[f'{row.metric} / {"偏低" if row.value < row.lower else "偏高"}'] += 1
    return {'total': count, 'passed': count - failures, 'failed': failures,
            'yield_rate': round((count - failures) / count * 100, 2) if count else None,
            'daily': [{'date': key, 'total': total, 'yield_rate': round(ok / total * 100, 2)}
                      for key, (total, ok) in sorted(daily.items())],
            'devices': [{'device': key, 'total': total, 'fail_rate': round((total-ok)/total*100, 2)}
                        for key, (total, ok) in sorted(devices.items())],
            'reasons': [{'reason': key, 'count': value} for key, value in reasons.most_common()]}


def statistics(queryset):
    """同產品、單指標、單設備、單一規格才計算個別值管制界線與能力指標。"""
    rows = list(queryset.order_by('measured_at', 'id'))
    if not rows:
        return None
    groups = {(r.product_id, r.metric, r.device_id, r.lower, r.upper, r.unit) for r in rows}
    if len(groups) != 1:
        raise ValueError('SPC 需選擇同產品、設備、量測項目與規格版本')
    values = [float(r.value) for r in rows]
    lower, upper = float(rows[0].lower), float(rows[0].upper)
    engine = 'statistics'
    try:
        import numpy as np
        center = float(np.mean(values))
        deviation = float(np.std(values, ddof=1)) if len(values) > 1 else None
        engine = 'numpy'
    except ImportError:
        center = mean(values)
        deviation = stdev(values) if len(values) > 1 else None
    # I-MR: 以相鄰移動全距估計組內標準差，d2=1.128。
    sigma = mean(abs(b-a) for a, b in zip(values, values[1:])) / 1.128 if len(values) > 1 else None
    cp = (upper - lower) / (6 * sigma) if sigma else None
    cpk = min(upper-center, center-lower)/(3*sigma) if sigma else None
    lcl, ucl = (center-3*sigma, center+3*sigma) if sigma else (None, None)
    ppk = min(upper-center, center-lower)/(3*deviation) if deviation else None
    points = [{'time': row.measured_at.isoformat(), 'value': value,
               'out_of_control': lcl is not None and (value < lcl or value > ucl)}
              for row, value in zip(rows, values)]
    return {'count': len(rows), 'unit': rows[0].unit, 'mean': center, 'std': deviation,
            'min': min(values), 'max': max(values), 'lsl': lower, 'usl': upper,
            'lcl': lcl, 'ucl': ucl, 'cp': cp, 'cpk': cpk, 'ppk': ppk,
            'stable': None if lcl is None else not any(p['out_of_control'] for p in points),
            'engine': engine, 'points': points}
