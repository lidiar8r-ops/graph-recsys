"""Двудольный граф предпочтений «пользователь — книга».

Узлы графа — кортежи ``("user", id)`` и ``("item", id)``, рёбра — взаимодействия.
Вес ребра отражает силу интереса: просмотр — 1, «нравится» — 2, оценка — её
значение (1–5). Если по одной паре «пользователь — книга» накопилось несколько
действий, в граф попадает максимальный вес: оценка важнее лайка, лайк — просмотра.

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

GRAPH_CACHE_KEY = "recommender:preference-graph:v1"

USER_NODE = "user"
ITEM_NODE = "item"

VIEW_WEIGHT = 1.0
LIKE_WEIGHT = 2.0


def user_node(user_id: int) -> tuple[str, int]:
    """Узел графа, соответствующий пользователю."""
    return (USER_NODE, user_id)


def item_node(item_id: int) -> tuple[str, int]:
    """Узел графа, соответствующий книге."""
    return (ITEM_NODE, item_id)


def interaction_weight(kind: str, rating: int | None) -> float:
    """Вес ребра для одного взаимодействия."""
    if kind == Interaction.Kind.RATING and rating is not None:
        return float(rating)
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
