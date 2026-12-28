from django.urls import path
from .views import BatchesView, DevicesView, MeasurementsView, SummaryView, SPCView

urlpatterns = [path('devices/', DevicesView.as_view()), path('measurements/', MeasurementsView.as_view()),
               path('batches/', BatchesView.as_view()), path('summary/', SummaryView.as_view()),
               path('spc/', SPCView.as_view())]
