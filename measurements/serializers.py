from rest_framework import serializers
from .models import Device, Measurement, ImportBatch


class DeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Device
        fields = ('code', 'name', 'active')


class MeasurementSerializer(serializers.ModelSerializer):
    device = serializers.CharField(source='device.code')
    product = serializers.CharField(source='product.code')

    class Meta:
        model = Measurement
        fields = ('source_id', 'device', 'product', 'metric', 'unit', 'lot', 'measured_at',
                  'value', 'lower', 'upper', 'passed')


class BatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportBatch
        fields = ('id', 'source', 'started_at', 'accepted', 'duplicates', 'rejected')
