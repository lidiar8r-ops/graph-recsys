"""Двудольный граф предпочтений «пользователь — книга».

Узлы графа — кортежи ``("user", id)`` и ``("item", id)``, рёбра — взаимодействия.
Вес ребра — сила интереса: просмотр — 0.2, «нравится» — 1, оценка — по шкале
0/0.5/0.8/1. Если по одной паре «пользователь — книга» накопилось несколько
действий, в граф попадает максимальный вес: оценка 5 важнее лайка, лайк важнее
просмотра.

Низкие оценки (1 и 2) интереса не выражают: ребра для них не создаётся. Такие
книги остаются в истории читателя и исключаются из выдачи, но на профиль
интересов и рекомендации не влияют.

Граф строится из таблицы взаимодействий и кэшируется целиком в Redis (или в
памяти процесса, если Redis не настроен). Актуальность кэша определяется
сигнатурой состояния взаимодействий: при добавлении, удалении или изменении
любого действия сигнатура меняется, и граф пересобирается.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable

import networkx as nx
from django.core.cache import cache
from django.db.models import Count, Max, Q, Sum

from apps.interactions.models import Interaction

logger = logging.getLogger(__name__)

GRAPH_CACHE_KEY = "recommender:preference-graph:v2"

USER_NODE = "user"
ITEM_NODE = "item"

VIEW_WEIGHT = 0.2
LIKE_WEIGHT = 1.0
RATING_WEIGHTS = {1: 0.0, 2: 0.0, 3: 0.5, 4: 0.8, 5: 1.0}


def user_node(user_id: int) -> tuple[str, int]:
    """Узел графа, соответствующий пользователю."""
    return (USER_NODE, user_id)


def item_node(item_id: int) -> tuple[str, int]:
    """Узел графа, соответствующий книге."""
    return (ITEM_NODE, item_id)


def interaction_weight(kind: str, rating: int | None) -> float:
    """Сила интереса для одного взаимодействия.

    Оценки 1 и 2 дают нулевой вес: читателю книга не понравилась, и ребро
    в граф не добавляется. Просмотр — слабый сигнал, оценка 3 — средний,
    оценки 4–5 и «нравится» — сильный.
    """
    if kind == Interaction.Kind.RATING and rating is not None:
        return RATING_WEIGHTS.get(rating, 0.0)
    if kind == Interaction.Kind.LIKE:
        return LIKE_WEIGHT
    return VIEW_WEIGHT


def graph_signature() -> str:
    """Отпечаток состояния взаимодействий, от которого зависит граф.

    Учитывает число записей, число действий каждого вида, сумму оценок и время
    последнего действия: этого достаточно, чтобы заметить добавление, удаление
    и изменение любого взаимодействия (включая смену оценки или вида действия).
    """
    totals = Interaction.objects.aggregate(
        count=Count("id"),
        views=Count("id", filter=Q(kind=Interaction.Kind.VIEW)),
        likes=Count("id", filter=Q(kind=Interaction.Kind.LIKE)),
        rated=Count("rating"),
        rating_sum=Sum("rating"),
        last_created=Max("created_at"),
    )
    return "|".join(
        str(totals[name])
        for name in ("count", "views", "likes", "rated", "rating_sum", "last_created")
    )


def build_graph(
    interactions: Iterable[tuple[int, int, str, int | None]] | None = None,
) -> nx.Graph:
    """Собрать двудольный граф из взаимодействий.

    ``interactions`` — последовательность ``(user_id, item_id, kind, rating)``;
    по умолчанию читается вся таблица взаимодействий.
    """
    if interactions is None:
        interactions = Interaction.objects.values_list("user_id", "item_id", "kind", "rating")

    pair_weights: dict[tuple[int, int], float] = {}
    for user_id, item_id, kind, rating in interactions:
        weight = interaction_weight(kind, rating)
        key = (user_id, item_id)
        if weight > pair_weights.get(key, 0.0):
            pair_weights[key] = weight

    graph = nx.Graph()
    for (user_id, item_id), weight in pair_weights.items():
        if weight <= 0:
            continue
        graph.add_edge(user_node(user_id), item_node(item_id), weight=weight)

    logger.info(
        "Граф предпочтений собран: %d узлов, %d рёбер",
        graph.number_of_nodes(),
        graph.number_of_edges(),
    )
    return graph


def get_graph(*, use_cache: bool = True) -> nx.Graph:
    """Вернуть граф предпочтений.

    С ``use_cache=True`` (по умолчанию) граф берётся из кэша, если он собран для
    того же состояния взаимодействий; иначе собирается заново и кэшируется.
    С ``use_cache=False`` граф всегда собирается из базы.
    """
    if not use_cache:
        return build_graph()

    signature = graph_signature()
    cached = cache.get(GRAPH_CACHE_KEY)
    if isinstance(cached, dict) and cached.get("signature") == signature:
        return cached["graph"]

    graph = build_graph()
    cache.set(GRAPH_CACHE_KEY, {"signature": signature, "graph": graph})
    return graph


def invalidate_graph_cache() -> None:
    """Сбросить кэш графа (например, после массового импорта данных)."""
    cache.delete(GRAPH_CACHE_KEY)
