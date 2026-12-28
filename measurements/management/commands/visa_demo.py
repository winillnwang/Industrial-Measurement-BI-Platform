from pathlib import Path
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = '使用 PyVISA-sim 本機模擬器讀取儀器；不接觸實體儀器'

    def handle(self, *args, **options):
        try:
            import pyvisa
        except ImportError as exc:
            raise CommandError('請先安裝 PyVISA 和 PyVISA-sim') from exc
        path = Path(__file__).resolve().parents[3] / 'data' / 'visa_sim.yaml'
        manager = pyvisa.ResourceManager(f'{path}@sim')
        try:
            instrument = manager.open_resource('USB0::0x1111::0x2222::0x0001::INSTR')
            try:
                instrument.read_termination = '\n'
                instrument.write_termination = '\n'
                self.stdout.write(f'IDN: {instrument.query("*IDN?")}')
                self.stdout.write(f'Voltage: {float(instrument.query("MEAS:VOLT?")):.4f} V')
            finally:
                instrument.close()
        finally:
            manager.close()
