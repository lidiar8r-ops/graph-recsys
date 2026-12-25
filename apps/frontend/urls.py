"""Маршруты веб-интерфейса."""

from django.urls import path

from . import views

app_name = "frontend"

urlpatterns = [
    path("", views.home, name="home"),
    path("preferences/", views.preferences, name="preferences"),
    path("recommendations/", views.recommendations, name="recommendations"),
    path("signup/", views.SignUpView.as_view(), name="signup"),
]
