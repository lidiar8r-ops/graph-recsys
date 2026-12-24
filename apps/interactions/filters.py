"""Фильтры списка взаимодействий текущего пользователя."""

import django_filters as filters

from apps.interactions.models import Interaction


class InteractionFilter(filters.FilterSet):
    """Фильтры предпочтений: тип действия, книга, минимальная оценка."""

    item = filters.NumberFilter(field_name="item_id", label="ID книги")
    rating_min = filters.NumberFilter(field_name="rating", lookup_expr="gte", label="Оценка от")

    class Meta:
        model = Interaction
        fields = ["kind", "item", "rating_min"]
