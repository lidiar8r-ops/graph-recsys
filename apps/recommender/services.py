"""Рекомендации пользователю: сборка выдачи, объяснения, холодный старт, кэш."""

from __future__ import annotations

import networkx as nx
from django.core.cache import cache

from apps.catalog.models import Item
from apps.catalog.titles import is_compilation
from apps.interactions.models import Interaction

from .graph import ITEM_NODE, USER_NODE, get_graph, item_node, user_node
from .hybrid import VALID_METHODS, recommend
from .popularity import top_popular

__all__ = [
    "VALID_METHODS",
    "bump_recommendation_cache_version",
    "recommendation_cache_key",
    "recommendations_for_user",
]

RECOMMENDATION_CACHE_TTL = 60 * 60
RECOMMENDATION_CACHE_PREFIX = "recommender:recommendations:v2"
RECOMMENDATION_VERSION_KEY = "recommender:recommendations:version"


def recommendation_cache_version() -> int:
    """Текущая версия кэша выдачи (0 — версии ещё нет)."""
    version = cache.get(RECOMMENDATION_VERSION_KEY)
    return int(version) if version is not None else 0


def bump_recommendation_cache_version() -> None:
    """Поднять версию кэша выдачи после изменения взаимодействий."""
    try:
        cache.incr(RECOMMENDATION_VERSION_KEY)
    except ValueError:
        cache.set(RECOMMENDATION_VERSION_KEY, 1, None)


def recommendation_cache_key(user_id: int, limit: int, method: str) -> str:
    """Ключ кэша выдачи.

    Версия в ключе — это и есть инвалидация: сигналы после сохранения или
    удаления действия увеличивают версию, а старые записи истекают по TTL.
    Версия меняется и при правке записи (например, замена книги), когда
    сводные счётчики по таблице остаются прежними.
    """
    version = recommendation_cache_version()
    return f"{RECOMMENDATION_CACHE_PREFIX}:{user_id}:{method}:{limit}:{version}"


def _profile_item_ids(graph: nx.Graph, user_id: int) -> set[int]:
    """Книги профиля интересов — с положительным весом в графе."""
    node = user_node(user_id)
    if node not in graph:
        return set()
    return {neighbor[1] for neighbor in graph.neighbors(node) if neighbor[0] == ITEM_NODE}


def _seen_item_ids(user_id: int) -> set[int]:
    """Все книги, с которыми у читателя было любое действие.

    Берётся из базы, а не из графа: низкие оценки в граф не попадают, но эти
    книги читатель уже видел — рекомендовать их повторно нельзя.
    """
    return set(
        Interaction.objects.filter(user_id=user_id)
        .values_list("item_id", flat=True)
        .distinct()
    )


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
            return genre.display_name
    return None


def _popular_results(*, limit: int, seen_items: set[int]) -> list[dict]:
    """Популярные книги, которых читатель ещё не касался.

    Компиляции пропускаются: рекомендация должна вести к книге, а не к сборнику.
    """
    rows = top_popular(limit=limit + len(seen_items) + 50)
    rows = [row for row in rows if row["item_id"] not in seen_items]
    items = _items_by_id({row["item_id"] for row in rows})
    results = []
    for row in rows:
        item = items.get(row["item_id"])
        if item is None or is_compilation(item.title):
            continue
        results.append(
            {
                "item": item,
                "score": row["score"],
                "method": "popular",
                "explanation": "Популярно у читателей",
                "source_item": None,
                "components": {},
            }
        )
        if len(results) >= limit:
            break
    return results


def _build_recommendations(user, *, limit: int, method: str) -> list[dict]:
    """Собрать рекомендации без кэша.

    Если у пользователя нет ни одного действия (холодный старт), нет книг
    с положительным интересом (например, одни низкие оценки) или запрошен метод
    ``popular`` — возвращаются самые популярные книги, которых он ещё не касался.
    """
    graph = get_graph()
    profile_items = _profile_item_ids(graph, user.id)
    seen_items = _seen_item_ids(user.id)

    if method == "popular" or not profile_items:
        return _popular_results(limit=limit, seen_items=seen_items)

    # Запас на компиляции: их отсеиваем ниже, а выдача должна остаться длиной limit.
    wanted = limit + 40
    scored = recommend(
        user.id, limit=wanted, method=method, graph=graph, exclude=seen_items
    )
    scored = [row for row in scored if row["item_id"] not in seen_items][:wanted]
    if not scored:
        return _popular_results(limit=limit, seen_items=seen_items)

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
        if item is None or is_compilation(item.title):
            continue

        source_id = sources[row["item_id"]]
        source_item = items.get(source_id) if source_id is not None else None
        if method == "content" or (
            source_item is not None and is_compilation(source_item.title)
        ):
            # Жанровый метод объясняется жанром; компиляция источником не годится.
            source_item = None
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
        if len(results) >= limit:
            break
    return results


def recommendations_for_user(
    user, *, limit: int = 10, method: str = "hybrid", use_cache: bool = True
) -> list[dict]:
    """Рекомендации для пользователя с кэшированием.

    Результат кэшируется целиком на ``RECOMMENDATION_CACHE_TTL`` секунд. Ключ
    включает сигнатуру взаимодействий, поэтому новые действия автоматически
    дают другой ключ. С ``use_cache=False`` выдача всегда пересчитывается —
    это нужно для замеров и отладки.
    """
    key = None
    if use_cache:
        key = recommendation_cache_key(user.id, limit, method)
        cached = cache.get(key)
        if cached is not None:
            return cached

    results = _build_recommendations(user, limit=limit, method=method)
    if key is not None:
        cache.set(key, results, RECOMMENDATION_CACHE_TTL)
    return results
