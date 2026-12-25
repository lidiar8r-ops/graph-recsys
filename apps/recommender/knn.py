"""k-Nearest Neighbors по профилям пользователей.

Профиль — набор книг с весами взаимодействий. Похожесть двух пользователей
считается косинусной близостью профилей: чем больше общих книг и чем сильнее
взаимодействие с ними, тем выше близость. Рекомендации формируются из книг
ближайших соседей, которые сам пользователь ещё не читал; вклад соседа
пропорционален его близости и весу его взаимодействия с книгой.
"""

from __future__ import annotations

import math
from collections import defaultdict

import networkx as nx

from .graph import ITEM_NODE, USER_NODE, get_graph


def user_profiles(graph: nx.Graph) -> dict[int, dict[int, float]]:
    """Профили пользователей: ``user_id -> {item_id: вес}``."""
    profiles: dict[int, dict[int, float]] = defaultdict(dict)
    for node in graph:
        if node[0] != USER_NODE:
            continue
        for neighbor in graph.neighbors(node):
            if neighbor[0] == ITEM_NODE:
                profiles[node[1]][neighbor[1]] = graph[node][neighbor]["weight"]
    return dict(profiles)


def cosine_similarity(first: dict[int, float], second: dict[int, float]) -> float:
    """Косинусная близость двух профилей (0 — общих книг нет)."""
    if not first or not second:
        return 0.0
    if len(first) > len(second):
        first, second = second, first

    dot = sum(weight * second.get(item_id, 0.0) for item_id, weight in first.items())
    if dot == 0.0:
        return 0.0

    norm_first = math.sqrt(sum(weight * weight for weight in first.values()))
    norm_second = math.sqrt(sum(weight * weight for weight in second.values()))
    return dot / (norm_first * norm_second)


def similar_users(
    profiles: dict[int, dict[int, float]], user_id: int, *, limit: int = 10
) -> list[dict]:
    """Ближайшие соседи пользователя по косинусной близости профилей."""
    if limit <= 0:
        return []
    target = profiles.get(user_id)
    if not target:
        return []

    scored = [
        (other_id, cosine_similarity(target, profile))
        for other_id, profile in profiles.items()
        if other_id != user_id
    ]
    scored = [row for row in scored if row[1] > 0]
    scored.sort(key=lambda row: (-row[1], row[0]))
    return [
        {"user_id": other_id, "similarity": round(similarity, 4)}
        for other_id, similarity in scored[:limit]
    ]


def knn_scores(
    user_id: int,
    *,
    graph: nx.Graph | None = None,
    profiles: dict[int, dict[int, float]] | None = None,
    neighbors: int = 10,
) -> dict[int, float]:
    """Оценки книг от kNN: вклад соседей, взвешенный по близости.

    Книги, с которыми пользователь уже взаимодействовал, в результат не
    попадают — рекомендовать прочитанное бессмысленно.
    """
    graph = graph if graph is not None else get_graph()
    profiles = profiles if profiles is not None else user_profiles(graph)
    target = profiles.get(user_id)
    if not target:
        return {}

    scores: dict[int, float] = {}
    for row in similar_users(profiles, user_id, limit=neighbors):
        similarity = row["similarity"]
        for item_id, weight in profiles[row["user_id"]].items():
            if item_id in target:
                continue
            scores[item_id] = scores.get(item_id, 0.0) + similarity * weight
    return scores
