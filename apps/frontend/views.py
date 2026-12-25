"""Веб-интерфейс: вход, регистрация и страницы с предпочтениями и рекомендациями."""

from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Q
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView

from apps.catalog.models import Item
from apps.interactions.models import Interaction
from apps.recommender.services import VALID_METHODS, recommendations_for_user

RATING_VALUES = [5, 4, 3, 2, 1]
METHOD_LABELS = [
    ("hybrid", "Гибрид"),
    ("knn", "Похожие читатели"),
    ("pagerank", "PageRank"),
    ("popular", "Популярное"),
]


def home(request):
    """Главная страница — сразу к вводу предпочтений."""
    return redirect("frontend:preferences")


class SignUpView(CreateView):
    """Регистрация нового читателя."""

    form_class = UserCreationForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("login")


@login_required
def preferences(request):
    """Каталог с оценкой книг и список своих оценок."""
    query = request.GET.get("q", "").strip()

    if request.method == "POST":
        return _rate_item(request, query)

    items = Item.objects.prefetch_related("authors", "genres").all()
    if query:
        items = items.filter(
            Q(title__icontains=query)
            | Q(authors__name__icontains=query)
            | Q(genres__name__icontains=query)
        ).distinct()
    items = items[:30]

    ratings = dict(
        Interaction.objects.filter(user=request.user, kind=Interaction.Kind.RATING)
        .values_list("item_id", "rating")
    )
    rows = [{"item": item, "rating": ratings.get(item.id)} for item in items]
    my_ratings = (
        Interaction.objects.filter(user=request.user, kind=Interaction.Kind.RATING)
        .select_related("item")
        .order_by("-created_at")[:20]
    )
    return render(
        request,
        "frontend/preferences.html",
        {
            "query": query,
            "rows": rows,
            "my_ratings": my_ratings,
            "rating_values": RATING_VALUES,
        },
    )


def _rate_item(request, query):
    """Сохранить оценку книги: повторная оценка обновляет прежнюю."""
    item_id = request.POST.get("item")
    raw_rating = request.POST.get("rating")
    try:
        item = Item.objects.get(pk=item_id)
        rating = int(raw_rating)
    except (Item.DoesNotExist, TypeError, ValueError):
        messages.error(request, "Не удалось сохранить оценку: проверьте книгу и оценку.")
    else:
        if 1 <= rating <= 5:
            Interaction.objects.update_or_create(
                user=request.user,
                item=item,
                kind=Interaction.Kind.RATING,
                defaults={"rating": rating},
            )
            messages.success(request, f"Оценка «{item.title}» сохранена.")
        else:
            messages.error(request, "Оценка должна быть от 1 до 5.")

    target = reverse("frontend:preferences")
    if query:
        target = f"{target}?{urlencode({'q': query})}"
    return redirect(target)


@login_required
def recommendations(request):
    """Персональная выдача с объяснением и переключением метода."""
    method = request.GET.get("method", "hybrid")
    if method not in VALID_METHODS:
        method = "hybrid"

    results = recommendations_for_user(request.user, limit=10, method=method)
    return render(
        request,
        "frontend/recommendations.html",
        {"results": results, "method": method, "methods": METHOD_LABELS},
    )
