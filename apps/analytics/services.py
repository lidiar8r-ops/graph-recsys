"""Статистика для страницы аналитики: популярность, жанры, активность, покрытие."""

from __future__ import annotations

from django.db.models import Count

from apps.catalog.genres import display_genre
from apps.catalog.models import Genre, Item
from apps.interactions.models import Interaction
from apps.recommender.popularity import top_popular


def overview() -> dict:
    """Ключевые показатели каталога и активности читателей."""
    total_items = Item.objects.count()
    total_users = Interaction.objects.values("user_id").distinct().count()
    total_interactions = Interaction.objects.count()
    items_with_interactions = Interaction.objects.values("item_id").distinct().count()
    coverage = (items_with_interactions / total_items * 100) if total_items else 0.0
    return {
        "items": total_items,
        "users": total_users,
        "interactions": total_interactions,
        "items_with_interactions": items_with_interactions,
        "coverage_percent": round(coverage, 1),
    }


def popular_titles(limit: int = 10) -> list[dict]:
    """Популярные книги с названиями — для графика и таблицы."""
    rows = top_popular(limit=limit)
    ids = [row["item_id"] for row in rows]
    titles = dict(Item.objects.filter(id__in=ids).values_list("id", "title"))
    return [
        {
            "item_id": row["item_id"],
            "title": titles.get(row["item_id"], f"#{row['item_id']}"),
            "score": row["score"],
            "interactions": row["interactions"],
        }
        for row in rows
    ]


def genre_distribution(limit: int = 10) -> list[dict]:
    """Самые крупные жанры каталога по числу книг.

    Разные коды FB2 с одинаковым русским названием (например, `popadanec`
    и `popadancy`) объединяются в один жанр.
    """
    rows = Genre.objects.annotate(items_count=Count("items")).filter(items_count__gt=0)
    counts: dict[str, int] = {}
    for genre in rows:
        name = display_genre(genre.name)
        counts[name] = counts.get(name, 0) + genre.items_count
    top = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]
    return [{"name": name, "items": count} for name, count in top]


def interaction_breakdown() -> list[dict]:
    """Сколько действий каждого вида: оценки, лайки, просмотры."""
    labels = dict(Interaction.Kind.choices)
    rows = Interaction.objects.values("kind").annotate(count=Count("id")).order_by("kind")
    return [
        {"kind": row["kind"], "label": labels.get(row["kind"], row["kind"]), "count": row["count"]}
        for row in rows
    ]


def rating_distribution() -> list[dict]:
    """Распределение оценок от 1 до 5."""
    rows = (
        Interaction.objects.filter(kind=Interaction.Kind.RATING, rating__isnull=False)
        .values("rating")
        .annotate(count=Count("id"))
    )
    counts = {row["rating"]: row["count"] for row in rows}
    return [{"rating": value, "count": counts.get(value, 0)} for value in range(1, 6)]
