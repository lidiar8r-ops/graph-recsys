"""Веб-интерфейс: вход, регистрация и страницы с предпочтениями и рекомендациями."""

from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView


def home(request):
    """Главная страница — вход в сервис."""
    return redirect("login")


class SignUpView(CreateView):
    """Регистрация нового читателя."""

    form_class = UserCreationForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("login")
