"""Веб-интерфейс: вход, регистрация и страницы с предпочтениями и рекомендациями."""

from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView

from apps.catalog.models import Item
from apps.catalog.search import filter_items_by_text
from apps.catalog.titles import exclude_compilations, is_compilation
from apps.interactions.models import Interaction
from apps.recommender.popularity import top_popular
from apps.recommender.services import VALID_METHODS, recommendations_for_user

RATING_VALUES = [5, 4, 3, 2, 1]
CATALOG_PAGE_SIZE = 20
METHOD_LABELS = [
    ("hybrid", "Гибрид"),
    ("knn", "Похожие читатели"),
    ("pagerank", "PageRank"),
    ("popular", "Популярное"),
]


def _popular_books(limit: int = 6) -> list[Item]:
    """Популярные книги для гостевой главной — без компиляций."""
    rows = top_popular(limit=limit * 6)
    items = Item.objects.prefetch_related("authors", "genres").in_bulk(
        {row["item_id"] for row in rows}
    )
    books: list[Item] = []
    for row in rows:
        item = items.get(row["item_id"])
        if item is None or is_compilation(item.title):
            continue
        books.append(item)
        if len(books) >= limit:
            break
    return books


def home(request):
    """Главная: гостям — описание сервиса и популярные книги."""
    if request.user.is_authenticated:
        return redirect("frontend:preferences")
    return render(request, "frontend/home.html", {"popular_books": _popular_books()})


class SignUpView(CreateView):
    """Регистрация нового читателя."""

    form_class = UserCreationForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("login")


@login_required
def preferences(request):
    """Каталог с оценкой книг и список своих оценок.

    Каталог листается постранично; сборники-компиляции скрыты на уровне
    запроса, поэтому страницы и счётчик не «худеют» из-за фильтрации
    в Python. В данных записи не меняются.
    """
    query = request.GET.get("q", "").strip()
    page_number = request.GET.get("page", 1)

    if request.method == "POST":
        return _rate_item(request, query, page_number)

    catalog = filter_items_by_text(
        Item.objects.prefetch_related("authors", "genres"), query
    )
    catalog = exclude_compilations(catalog).order_by("id")
    page = Paginator(catalog, CATALOG_PAGE_SIZE).get_page(page_number)
    items = list(page.object_list)

    ratings = dict(
        Interaction.objects.filter(user=request.user, kind=Interaction.Kind.RATING)
        .values_list("item_id", "rating")
    )
    rows = [{"item": item, "rating": ratings.get(item.id)} for item in items]
    my_ratings = [
        interaction
        for interaction in Interaction.objects.filter(
            user=request.user, kind=Interaction.Kind.RATING
        )
        .select_related("item")
        .order_by("-created_at")[:40]
        if not is_compilation(interaction.item.title)
    ][:20]
    return render(
        request,
        "frontend/preferences.html",
        {
            "query": query,
            "page": page,
            "rows": rows,
            "my_ratings": my_ratings,
            "rating_values": RATING_VALUES,
        },
    )


def _rate_item(request, query, page_number=1):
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
    params = {}
    if query:
        params["q"] = query
    if str(page_number) not in ("", "1"):
        params["page"] = page_number
    if params:
        target = f"{target}?{urlencode(params)}"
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
