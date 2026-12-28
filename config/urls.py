from django.contrib import admin
from django.urls import include, path

from measurements.views import dashboard, export_csv

urlpatterns = [
    path('', dashboard, name='dashboard'),
    path('export/', export_csv, name='export'),
    path('admin/', admin.site.urls),
    path('api/', include('measurements.urls')),
]
