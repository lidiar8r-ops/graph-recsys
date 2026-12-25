"""Совместная встречаемость книг — основа item-item коллаборативной фильтрации.

Две книги «похожи», если их читали одни и те же пользователи. Совместность
считается по двудольному графу: для каждой пары книг складываются произведения
весов рёбер через общего пользователя. Такая взвешенная проекция даёт более
осмысленный сигнал, чем просто число общих пользователей: сильное
взаимодействие с обеими книгами весит больше.
"""

from __future__ import annotations

import networkx as nx

from .graph import ITEM_NODE, USER_NODE, get_graph


def item_neighbors(
    item_id: int, *, graph: nx.Graph | None = None, limit: int = 10
) -> list[dict]:
    """Книги, которые читали вместе с указанной, по убыванию совместности."""
    if limit <= 0:
        return []
    graph = graph if graph is not None else get_graph()

    node = (ITEM_NODE, item_id)
    if node not in graph:
        return []

    scores: dict[int, float] = {}
    for user in (neighbor for neighbor in graph.neighbors(node) if neighbor[0] == USER_NODE):
        node_weight = graph[node][user]["weight"]
        for other in graph.neighbors(user):
            if other[0] != ITEM_NODE or other == node:
                continue
            edge_weight = graph[user][other]["weight"]
            scores[other[1]] = scores.get(other[1], 0.0) + node_weight * edge_weight

    ranked = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]
    return [{"item_id": other_id, "score": round(score, 3)} for other_id, score in ranked]


def top_pairs(*, graph: nx.Graph | None = None, limit: int = 10) -> list[dict]:
    """Пары книг с наибольшей совместной встречаемостью."""
    if limit <= 0:
        return []
    graph = graph if graph is not None else get_graph()

    scores: dict[tuple[int, int], float] = {}
    for user in (node for node in graph if node[0] == USER_NODE):
        items = list(graph.neighbors(user))
        for index, first in enumerate(items):
            first_weight = graph[user][first]["weight"]
            for second in items[index + 1 :]:
                second_weight = graph[user][second]["weight"]
                key = (min(first[1], second[1]), max(first[1], second[1]))
                scores[key] = scores.get(key, 0.0) + first_weight * second_weight

    ranked = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]
    return [
        {"item_a": first_id, "item_b": second_id, "score": round(score, 3)}
        for (first_id, second_id), score in ranked
    ]
