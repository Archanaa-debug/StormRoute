from django.urls import path
from .views import geocode, generate_routes

urlpatterns = [
    path("geocode/", geocode, name="geocode"),
    path("routes/", generate_routes, name="generate_routes"),
]