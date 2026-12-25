"""Популярность книг — базовый неперсонализированный сигнал.

Используется как fallback для холодного старта (новый пользователь, ещё нет
взаимодействий) и как baseline при оценке качества рекомендаций.
"""

from __future__ import annotations

from django.db.models import Avg, Case, Count, FloatField, Sum, Value, When
from django.db.models.functions import Cast

from apps.interactions.models import Interaction

from .graph import LIKE_WEIGHT, VIEW_WEIGHT


def interaction_weight_expr():
    """Вес одного взаимодействия в SQL — тот же, что у рёбер графа."""
    return Case(
        When(kind=Interaction.Kind.RATING, then=Cast("rating", FloatField())),
        When(kind=Interaction.Kind.LIKE, then=Value(LIKE_WEIGHT, output_field=FloatField())),
        default=Value(VIEW_WEIGHT, output_field=FloatField()),
        output_field=FloatField(),
    )


def top_popular(limit: int = 10) -> list[dict]:
    """Самые популярные книги по взвешенной сумме действий.

    Возвращает список словарей: ``item_id``, ``score`` (сумма весов действий),
    ``interactions`` (число действий), ``average_rating`` (средняя оценка или
    ``None``). Сортировка — по убыванию веса, затем по числу действий.
    """
    if limit <= 0:
        return []

    rows = (
        Interaction.objects.values("item_id")
        .annotate(
            score=Sum(interaction_weight_expr()),
            interactions=Count("id"),
            average_rating=Avg("rating"),
        )
        .order_by("-score", "-interactions", "item_id")[:limit]
    )
    return [
        {
            "item_id": row["item_id"],
            "score": round(float(row["score"]), 3),
            "interactions": row["interactions"],
            "average_rating": (
                round(float(row["average_rating"]), 2)
                if row["average_rating"] is not None
                else None
            ),
        }
        for row in rows
    ]
