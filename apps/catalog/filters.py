"""Фильтры списка книг для REST API.

Фильтры по жанрам и авторам принимают несколько значений через запятую:
`?genres=roman,fantasy` или `?authors=Толкин`. Поиск по подстроке
(`?search=...`) выполняет `SearchFilter` из настроек DRF.
"""

import django_filters as filters

from apps.catalog.models import Item


class ItemFilter(filters.FilterSet):
    """Фильтры каталога: жанры, авторы, диапазон года, наличие аннотации."""

    genres = filters.CharFilter(
        method="filter_genres",
        label="Жанры через запятую",
    )
    authors = filters.CharFilter(
        method="filter_authors",
        label="Авторы через запятую",
    )
    year_min = filters.NumberFilter(field_name="year", lookup_expr="gte", label="Год от")
    year_max = filters.NumberFilter(field_name="year", lookup_expr="lte", label="Год до")
    has_description = filters.BooleanFilter(
        method="filter_has_description",
        label="Есть аннотация",
    )

    class Meta:
        model = Item
        fields = ["genres", "authors", "year_min", "year_max", "has_description"]

    @staticmethod
    def _split(value: str) -> list[str]:
        """Разбивает строку фильтра на значения, отбрасывая пустые."""
        return [part.strip() for part in value.split(",") if part.strip()]

    def filter_genres(self, queryset, name, value):
        """Книга, у которой есть хотя бы один из перечисленных жанров."""
        names = self._split(value)
        return queryset.filter(genres__name__in=names) if names else queryset

    def filter_authors(self, queryset, name, value):
        """Книга, у которой есть хотя бы один из перечисленных авторов."""
        names = self._split(value)
        return queryset.filter(authors__name__in=names) if names else queryset

    def filter_has_description(self, queryset, name, value):
        """Книги с непустой аннотацией (или без неё при has_description=false)."""
        if value:
            return queryset.exclude(description="")
        return queryset.filter(description="")
