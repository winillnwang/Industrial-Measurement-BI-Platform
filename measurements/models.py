from django.db import models
from django.db.models import F, Q


class Device(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.code


class Product(models.Model):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.code


class Specification(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    metric = models.CharField(max_length=30)
    unit = models.CharField(max_length=12)
    lower = models.DecimalField(max_digits=14, decimal_places=4)
    upper = models.DecimalField(max_digits=14, decimal_places=4)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['product', 'metric'], name='unique_product_metric'),
            models.CheckConstraint(condition=Q(upper__gt=F('lower')), name='valid_spec_limits'),
        ]

    def __str__(self):
        return f'{self.product} / {self.metric}'


class ImportBatch(models.Model):
    source = models.CharField(max_length=255)
    started_at = models.DateTimeField(auto_now_add=True)
    accepted = models.PositiveIntegerField(default=0)
    duplicates = models.PositiveIntegerField(default=0)
    rejected = models.PositiveIntegerField(default=0)


class Measurement(models.Model):
    source_id = models.CharField(max_length=80, unique=True)
    device = models.ForeignKey(Device, on_delete=models.PROTECT)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    metric = models.CharField(max_length=30)
    unit = models.CharField(max_length=12)
    measured_at = models.DateTimeField(db_index=True)
    lot = models.CharField(max_length=50)
    value = models.DecimalField(max_digits=14, decimal_places=4)
    lower = models.DecimalField(max_digits=14, decimal_places=4)
    upper = models.DecimalField(max_digits=14, decimal_places=4)
    passed = models.BooleanField(db_index=True)
    batch = models.ForeignKey(ImportBatch, on_delete=models.PROTECT)

    class Meta:
        indexes = [models.Index(fields=['product', 'metric', 'measured_at']),
                   models.Index(fields=['device', 'measured_at'])]
        constraints = [models.CheckConstraint(condition=Q(upper__gt=F('lower')), name='valid_measurement_limits')]


class RejectedRow(models.Model):
    batch = models.ForeignKey(ImportBatch, on_delete=models.CASCADE, related_name='errors')
    row_number = models.PositiveIntegerField()
    reason = models.CharField(max_length=255)
    raw = models.JSONField()
