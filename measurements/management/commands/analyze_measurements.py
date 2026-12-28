import json
from django.core.management.base import BaseCommand, CommandError
from measurements.views import filtered


class Command(BaseCommand):
    help = '使用 Pandas / NumPy / SciPy 產出分組量測統計與常態性初步檢查'

    def add_arguments(self, parser):
        for field in ('product', 'device', 'metric', 'start', 'end'):
            parser.add_argument(f'--{field}')

    def handle(self, *args, **options):
        try:
            import numpy as np
            import pandas as pd
            from scipy.stats import normaltest
        except ImportError as exc:
            raise CommandError('請先安裝 pandas、numpy、scipy') from exc
        try:
            rows = list(filtered(options).values('device__code', 'product__code', 'metric', 'unit',
                                                'lower', 'upper', 'value', 'passed'))
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        if not rows:
            self.stdout.write('[]')
            return
        frame = pd.DataFrame(rows)
        frame['value'] = frame['value'].astype(float)
        keys = ['device__code', 'product__code', 'metric', 'unit', 'lower', 'upper']
        results = []
        for group, values in frame.groupby(keys):
            array = values['value'].to_numpy()
            count = len(array)
            result = dict(zip(keys, map(str, group)))
            result.update(count=count, mean=float(np.mean(array)), minimum=float(np.min(array)),
                          maximum=float(np.max(array)), std=float(np.std(array, ddof=1)) if count > 1 else None,
                          yield_rate=float(values['passed'].mean() * 100), normality_p=None)
            if count >= 20 and np.std(array) > 0:
                p = float(normaltest(array).pvalue)
                result['normality_p'] = p if np.isfinite(p) else None
            results.append(result)
        self.stdout.write(json.dumps(results, ensure_ascii=False, indent=2, allow_nan=False))
