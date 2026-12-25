"""Рекомендации пользователю: сборка выдачи, объяснения, холодный старт."""

from __future__ import annotations

import networkx as nx

from apps.catalog.models import Item

from .graph import ITEM_NODE, USER_NODE, get_graph, item_node, user_node
from .hybrid import VALID_METHODS, recommend
from .popularity import top_popular

__all__ = ["VALID_METHODS", "recommendations_for_user"]


def _profile_item_ids(graph: nx.Graph, user_id: int) -> set[int]:
    node = user_node(user_id)
    if node not in graph:
        return set()
    return {neighbor[1] for neighbor in graph.neighbors(node) if neighbor[0] == ITEM_NODE}


def _items_by_id(item_ids: set[int]) -> dict[int, Item]:
    if not item_ids:
        return {}
    return Item.objects.prefetch_related("authors", "genres").in_bulk(item_ids)


def _explain(item_id: int, profile_items: set[int], graph: nx.Graph) -> int | None:
    """Найти книгу из профиля, наиболее связанную с рекомендацией.

    Связь — взвешенная совместная встречаемость через общих читателей: чем
    сильнее оба взаимодействия, тем весомее основание для рекомендации.
    """
    node = item_node(item_id)
    if node not in graph:
        return None

    best_source = None
    best_score = 0.0
    for user in (neighbor for neighbor in graph.neighbors(node) if neighbor[0] == USER_NODE):
        weight = graph[node][user]["weight"]
        for other in graph.neighbors(user):
            if other[0] != ITEM_NODE or other == node or other[1] not in profile_items:
                continue
            score = weight * graph[user][other]["weight"]
            if score > best_score:
                best_source, best_score = other[1], score
    return best_source


def _profile_genre_ids(profile_items: set[int]) -> set[int]:
    if not profile_items:
        return set()
    ids = Item.objects.filter(id__in=profile_items).values_list("genres__id", flat=True)
    return {genre_id for genre_id in ids if genre_id is not None}


def _shared_genre(item: Item, profile_genres: set[int]) -> str | None:
    for genre in item.genres.all():
        if genre.id in profile_genres:
            return genre.name
    return None


def _popular_results(*, limit: int, profile_items: set[int]) -> list[dict]:
    rows = top_popular(limit=limit + len(profile_items))
    rows = [row for row in rows if row["item_id"] not in profile_items][:limit]
    items = _items_by_id({row["item_id"] for row in rows})
    return [
        {
            "item": items[row["item_id"]],
            "score": row["score"],
            "method": "popular",
            "explanation": "Популярно у читателей",
            "source_item": None,
            "components": {},
        }
        for row in rows
        if row["item_id"] in items
    ]


def recommendations_for_user(user, *, limit: int = 10, method: str = "hybrid") -> list[dict]:
    """Рекомендации для пользователя.

    Если у пользователя нет взаимодействий (холодный старт) или запрошен метод
    ``popular`` — возвращаются самые популярные книги, которых он ещё не
    касался.
    """
    graph = get_graph()
    profile_items = _profile_item_ids(graph, user.id)

    if method == "popular" or not profile_items:
        return _popular_results(limit=limit, profile_items=profile_items)

    scored = recommend(user.id, limit=limit, method=method, graph=graph)
    scored = [row for row in scored if row["item_id"] not in profile_items][:limit]
    if not scored:
        return _popular_results(limit=limit, profile_items=profile_items)

    sources: dict[int, int | None] = {}
    item_ids = {row["item_id"] for row in scored}
    for row in scored:
        source_id = _explain(row["item_id"], profile_items, graph)
        sources[row["item_id"]] = source_id
        if source_id is not None:
            item_ids.add(source_id)

    items = _items_by_id(item_ids)
    profile_genres = _profile_genre_ids(profile_items)

    results = []
    for row in scored:
        item = items.get(row["item_id"])
        if item is None:
            continue

        source_id = sources[row["item_id"]]
        source_item = items.get(source_id) if source_id is not None else None
        if source_item is not None:
            explanation = f"Похоже на «{source_item.title}»"
        else:
            genre = _shared_genre(item, profile_genres)
            explanation = (
                f"Жанр, который вам нравится: {genre}" if genre else "Рекомендация по интересам"
            )

        results.append(
            {
                "item": item,
                "score": row["score"],
                "method": method,
                "explanation": explanation,
                "source_item": source_item,
                "components": row["components"],
            }
        )
    return results
