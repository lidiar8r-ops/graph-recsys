"""Корневая маршрутизация проекта: админка, проверка работоспособности и API."""

from django.contrib import admin
from django.urls import include, path

from config.views import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("api/", include("apps.catalog.api_urls")),
]
