"""Оценка методов рекомендаций: leave-one-out, hit@k, precision, recall, NDCG и MRR.

Схема: у каждого читателя скрывается одно положительное действие (последнее по
времени). Для оценки из графа удаляется только ребро этого пользователя —
книги остальных остаются, поэтому скрытая книга не исчезает из пула кандидатов.
Затем top-k каждого метода проверяется на попадание скрытой книги.

Скрытая книга — единственный релевантный ответ, поэтому recall@k совпадает
с hit@k, precision@k равен hit@k, делённому на k, а NDCG@k — это обратный
логарифм позиции найденной книги.

«Положительное» действие — лайк или оценка от 4 и выше: нейтральные просмотры
и низкие оценки качество рекомендаций не характеризуют.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict

from django.db.models import Count, Q

from apps.interactions.models import Interaction

from .graph import ITEM_NODE, build_graph, item_node, user_node
from .hybrid import recommend
from .knn import user_profiles

POSITIVE_RATING = 4
METHODS = ("random", "popularity", "knn", "pagerank", "content", "hybrid")


def hit_at_k(rank: int | None, k: int) -> int:
    """1, если правильный ответ оказался в top-k."""
    return 1 if rank is not None and rank <= k else 0


def precision_at_k(rank: int | None, k: int) -> float:
    """Доля релевантных книг в выдаче: один правильный ответ из k позиций."""
    return hit_at_k(rank, k) / k


def recall_at_k(rank: int | None, k: int) -> float:
    """Доля найденных релевантных книг: скрытая книга одна, поэтому 0 или 1."""
    return float(hit_at_k(rank, k))


def ndcg_at_k(rank: int | None, k: int) -> float:
    """NDCG с одним релевантным ответом: 1/log2(позиция + 1)."""
    if not hit_at_k(rank, k):
        return 0.0
    return 1.0 / math.log2(rank + 1)


def reciprocal_rank(rank: int | None) -> float:
    """Обратный ранг правильного ответа (0, если его нет в выдаче)."""
    return 1.0 / rank if rank else 0.0


def _positive_interactions():
    return Interaction.objects.filter(
        Q(kind=Interaction.Kind.LIKE)
        | Q(kind=Interaction.Kind.RATING, rating__gte=POSITIVE_RATING)
    ).select_related("item")


def choose_holdouts(*, max_users: int, min_total: int = 2) -> dict[int, int]:
    """Последнее положительное действие каждого читателя — скрытый ответ."""
    totals = dict(
        Interaction.objects.values("user_id")
        .annotate(total=Count("id"))
        .values_list("user_id", "total")
    )
    holdouts: dict[int, int] = {}
    rows = _positive_interactions().order_by("user_id", "created_at")
    for interaction in rows:
        if totals.get(interaction.user_id, 0) >= min_total:
            holdouts[interaction.user_id] = interaction.item_id
    return dict(sorted(holdouts.items())[:max_users])


def popular_from_graph(graph) -> dict[int, float]:
    """Взвешенная степень книг — популярность без обращения к БД."""
    scores: dict[int, float] = {}
    for node in graph:
        if node[0] != ITEM_NODE:
            continue
        scores[node[1]] = sum(data["weight"] for _, _, data in graph.edges(node, data=True))
    return scores


def _top_ids(scores: dict[int, float], candidates: set[int], limit: int) -> list[int]:
    ranked = sorted(
        (item_id for item_id in candidates if item_id in scores),
        key=lambda item_id: (-scores[item_id], item_id),
    )
    return ranked[:limit]


def _method_ids(
    user_id: int,
    *,
    candidates: set[int],
    limit: int,
    graph,
    profiles,
    popular: dict[int, float],
    rng: random.Random,
    exclude: frozenset[int],
) -> dict[str, list[int]]:
    def ids(method: str) -> list[int]:
        return [
            row["item_id"]
            for row in recommend(
                user_id,
                limit=limit,
                method=method,
                graph=graph,
                profiles=profiles,
                exclude=exclude,
            )
        ]

    return {
        "random": rng.sample(sorted(candidates), limit),
        "popularity": _top_ids(popular, candidates, limit),
        "knn": ids("knn"),
        "pagerank": ids("pagerank"),
        "content": ids("content"),
        "hybrid": ids("hybrid"),
    }


def evaluate_methods(*, max_users: int = 100, k: int = 10, seed: int = 42) -> dict[str, dict]:
    """Посчитать hit, precision, recall, NDCG и MRR для методов рекомендаций."""
    holdouts = choose_holdouts(max_users=max_users)
    if not holdouts:
        return {}

    graph = build_graph()
    profiles = user_profiles(graph)
    pool = {node[1] for node in graph if node[0] == ITEM_NODE}
    rng = random.Random(seed)

    seen_by_user: dict[int, set[int]] = defaultdict(set)
    for user_id, item_id in Interaction.objects.values_list("user_id", "item_id"):
        seen_by_user[user_id].add(item_id)

    stats = {
        name: {"hits5": 0, "hits10": 0, "rr": 0.0, "ndcg5": 0.0, "ndcg10": 0.0, "evaluated": 0}
        for name in METHODS
    }

    for user_id, hidden_item in holdouts.items():
        profile = dict(profiles.get(user_id, {}))
        if hidden_item not in profile:
            continue
        profile.pop(hidden_item)
        if hidden_item not in pool or not profile:
            continue

        # Скрытая книга остаётся кандидатом — её и нужно найти; остальные,
        # с которыми читатель уже взаимодействовал, из выдачи убираются.
        seen = seen_by_user[user_id] - {hidden_item}
        candidates = (pool - seen) | {hidden_item}
        if not candidates:
            continue

        user_graph = graph.copy()
        user_graph.remove_edge(user_node(user_id), item_node(hidden_item))
        user_profiles_copy = dict(profiles)
        user_profiles_copy[user_id] = profile
        popular = popular_from_graph(user_graph)

        limit = min(k, len(candidates))
        outputs = _method_ids(
            user_id,
            candidates=candidates,
            limit=limit,
            graph=user_graph,
            profiles=user_profiles_copy,
            popular=popular,
            rng=rng,
            exclude=frozenset(seen),
        )

        for name, ids in outputs.items():
            rank = ids.index(hidden_item) + 1 if hidden_item in ids else None
            stats[name]["hits5"] += hit_at_k(rank, 5)
            stats[name]["hits10"] += hit_at_k(rank, 10)
            stats[name]["rr"] += reciprocal_rank(rank)
            stats[name]["ndcg5"] += ndcg_at_k(rank, 5)
            stats[name]["ndcg10"] += ndcg_at_k(rank, 10)
            stats[name]["evaluated"] += 1

    results = {}
    for name, row in stats.items():
        evaluated = row["evaluated"] or 1
        results[name] = {
            "hit@5": row["hits5"] / evaluated,
            "hit@10": row["hits10"] / evaluated,
            "precision@5": row["hits5"] / evaluated / 5,
            "precision@10": row["hits10"] / evaluated / 10,
            "recall@5": row["hits5"] / evaluated,
            "recall@10": row["hits10"] / evaluated,
            "ndcg@5": row["ndcg5"] / evaluated,
            "ndcg@10": row["ndcg10"] / evaluated,
            "mrr": row["rr"] / evaluated,
            "evaluated": row["evaluated"],
        }
    return results
