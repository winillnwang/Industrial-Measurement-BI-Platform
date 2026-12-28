import csv
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .analytics import statistics, summarize
from .models import Device, ImportBatch, Measurement, Product, Specification
from .serializers import BatchSerializer, DeviceSerializer, MeasurementSerializer
from .spreadsheet import safe_text


def filtered(params):
    qs = Measurement.objects.all()
    for key, field in [('device', 'device__code'), ('product', 'product__code'), ('metric', 'metric')]:
        if params.get(key):
            qs = qs.filter(**{field: params[key]})
    tz = ZoneInfo('Asia/Taipei')
    try:
        start = date.fromisoformat(params['start']) if params.get('start') else None
        end = date.fromisoformat(params['end']) if params.get('end') else None
        if start and end and start > end:
            raise ValueError('日期區間錯誤')
        if start:
            qs = qs.filter(measured_at__gte=datetime.combine(start, time.min, tz))
        if end:
            qs = qs.filter(measured_at__lt=datetime.combine(end + timedelta(days=1), time.min, tz))
    except (ValueError, OverflowError) as exc:
        raise ValueError('日期格式或區間不正確') from exc
    return qs


def api_filtered(params):
    try:
        return filtered(params)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc


def demo_or_login(view):
    def wrapped(request, *args, **kwargs):
        if settings.DEBUG:
            return view(request, *args, **kwargs)
        return login_required(view)(request, *args, **kwargs)
    return wrapped


@demo_or_login
def dashboard(request):
    try:
        qs = filtered(request.GET)
    except ValueError as exc:
        return HttpResponseBadRequest(str(exc))
    summary = summarize(qs)
    spc, spc_error = None, ''
    if request.GET.get('device') and request.GET.get('metric') and request.GET.get('product'):
        try:
            spc = statistics(qs)
        except ValueError as exc:
            spc_error = str(exc)
    return render(request, 'dashboard.html', {'summary': summary, 'spc': spc, 'spc_error': spc_error,
                   'devices': Device.objects.all(), 'products': Product.objects.all(),
                   'metrics': Specification.objects.values_list('metric', flat=True).distinct(),
                   'params': request.GET, 'recent': qs.select_related('device').order_by('-measured_at', '-id')[:12],
                   'query': request.GET.urlencode(), 'batches': ImportBatch.objects.order_by('-id')[:5]})


@demo_or_login
def export_csv(request):
    try:
        qs = filtered(request.GET)
    except ValueError as exc:
        return HttpResponseBadRequest(str(exc))
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="measurements.csv"'
    response.write('\ufeff')
    writer = csv.writer(response)
    fields = MeasurementSerializer.Meta.fields
    writer.writerow(fields)
    for row in qs.select_related('device', 'product').order_by('measured_at').iterator():
        data = MeasurementSerializer(row).data
        # 避免匯出到試算表時，來自外部資料的字串被當成公式。
        writer.writerow([data[key] if key in ('value', 'lower', 'upper') else safe_text(data[key])
                         for key in fields])
    return response


class DevicesView(generics.ListAPIView):
    queryset = Device.objects.order_by('code')
    serializer_class = DeviceSerializer


class MeasurementsView(generics.ListAPIView):
    serializer_class = MeasurementSerializer

    def get_queryset(self):
        return api_filtered(self.request.query_params).select_related('device', 'product').order_by('-measured_at', '-id')


class BatchesView(generics.ListAPIView):
    queryset = ImportBatch.objects.order_by('-id')
    serializer_class = BatchSerializer


class SummaryView(APIView):
    def get(self, request):
        return Response(summarize(api_filtered(request.query_params)))


class SPCView(APIView):
    def get(self, request):
        try:
            return Response(statistics(api_filtered(request.query_params)))
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
