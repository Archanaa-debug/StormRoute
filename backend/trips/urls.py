from django.urls import path

from .views import health_check, analyze_trip


urlpatterns = [
    path('health/', health_check, name='health_check'),

    path('trips/analyze/', analyze_trip, name='analyze_trip'),
]