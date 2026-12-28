from django.contrib import admin
from .models import Device, Product, Specification, ImportBatch, Measurement, RejectedRow

admin.site.register([Device, Product, Specification])


@admin.register(Measurement)
class MeasurementAdmin(admin.ModelAdmin):
    list_display = ('source_id', 'device', 'product', 'metric', 'value', 'passed', 'measured_at')
    list_filter = ('device', 'product', 'metric', 'passed')
    search_fields = ('source_id', 'lot')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ImportBatch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ('source', 'started_at', 'accepted', 'duplicates', 'rejected')
    readonly_fields = ('source', 'started_at', 'accepted', 'duplicates', 'rejected')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RejectedRow)
class RejectedAdmin(admin.ModelAdmin):
    list_display = ('batch', 'row_number', 'reason')
    readonly_fields = ('batch', 'row_number', 'reason', 'raw')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
