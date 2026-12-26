"""REST API каталога: книги, авторы и жанры — только чтение.

Список книг поддерживает:
- поиск `?search=...` по названию, авторам и жанрам;
- фильтры `?genres=...`, `?authors=...` (через запятую), `?year_min=`, `?year_max=`,
  `?has_description=true|false`;
- сортировку `?ordering=title|-year|id`;
- постраничный вывод (20 на страницу по настройкам DRF).
"""

from django.db.models import Count
from rest_framework import viewsets

from apps.catalog.filters import ItemFilter
from apps.catalog.models import Author, Genre, Item
from apps.catalog.search import filter_items_by_text
from apps.catalog.serializers import AuthorSerializer, GenreSerializer, ItemSerializer


class ItemViewSet(viewsets.ReadOnlyModelViewSet):
    """Каталог книг: поиск, фильтры и сортировка."""

    queryset = Item.objects.prefetch_related("authors", "genres").all()
    serializer_class = ItemSerializer
    filterset_class = ItemFilter
    ordering_fields = ["title", "year", "id"]
    ordering = ["title"]

    def get_queryset(self):
        """Поиск по названию, авторам и жанрам — регистронезависимый."""
        queryset = super().get_queryset()
        search = self.request.query_params.get("search", "").strip()
        return filter_items_by_text(queryset, search)


class AuthorViewSet(viewsets.ReadOnlyModelViewSet):
    """Справочник авторов с числом книг."""

    queryset = Author.objects.annotate(items_count=Count("items")).all()
    serializer_class = AuthorSerializer
    search_fields = ["name"]
    ordering_fields = ["name", "items_count"]
    ordering = ["name"]


class GenreViewSet(viewsets.ReadOnlyModelViewSet):
    """Справочник жанров с числом книг."""

    queryset = Genre.objects.annotate(items_count=Count("items")).all()
    serializer_class = GenreSerializer
    search_fields = ["name"]
    ordering_fields = ["name", "items_count"]
    ordering = ["name"]
