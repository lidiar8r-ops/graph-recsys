"""PageRank на подграфе книг.

Двудольный граф «пользователь — книга» проецируется на книги: вес ребра между
двумя книгами — сумма произведений весов рёбер через общего пользователя.
На этой проекции запускается PageRank: книги, на которые «ссылаются» другие
книги через читателей, получают больший вес.

Персональный PageRank запускается с ``personalization`` по книгам профиля
пользователя: масса случайного перехода распределяется на знакомые книги,
поэтому скор отражает близость книги к интересам конкретного пользователя.
"""

from __future__ import annotations

import logging

import networkx as nx

from .graph import ITEM_NODE, USER_NODE, get_graph, user_node

logger = logging.getLogger(__name__)


def build_item_graph(graph: nx.Graph) -> nx.Graph:
    """Взвешенная проекция двудольного графа на книги."""
    item_graph = nx.Graph()
    for user in (node for node in graph if node[0] == USER_NODE):
        items = list(graph.neighbors(user))
        for index, first in enumerate(items):
            first_weight = graph[user][first]["weight"]
            item_graph.add_node(first[1])
            for second in items[index + 1 :]:
                second_weight = graph[user][second]["weight"]
                key = (first[1], second[1])
                previous = item_graph.get_edge_data(*key, {}).get("weight", 0.0)
                item_graph.add_edge(*key, weight=previous + first_weight * second_weight)
    return item_graph


def item_pagerank(
    item_graph: nx.Graph,
    *,
    personalization: dict[int, float] | None = None,
    alpha: float = 0.85,
) -> dict[int, float]:
    """PageRank на графе книг; при расходимости — с ослабленной точностью."""
    if item_graph.number_of_nodes() == 0:
        return {}

    try:
        return nx.pagerank(
            item_graph,
            alpha=alpha,
            weight="weight",
            personalization=personalization,
            max_iter=100,
            tol=1e-6,
        )
    except nx.PowerIterationFailedConvergence:
        logger.warning("PageRank не сошёлся за 100 итераций, повтор с tol=1e-4")
        return nx.pagerank(
            item_graph,
            alpha=alpha,
            weight="weight",
            personalization=personalization,
            max_iter=500,
            tol=1e-4,
        )


def personalized_pagerank(
    user_id: int,
    *,
    graph: nx.Graph | None = None,
    item_graph: nx.Graph | None = None,
) -> dict[int, float]:
    """PageRank с персональным распределением по книгам пользователя."""
    graph = graph if graph is not None else get_graph()
    item_graph = item_graph if item_graph is not None else build_item_graph(graph)
    if item_graph.number_of_nodes() == 0:
        return {}

    node = user_node(user_id)
    profile: dict[int, float] = {}
    if node in graph:
        profile = {
            neighbor[1]: graph[node][neighbor]["weight"]
            for neighbor in graph.neighbors(node)
            if neighbor[0] == ITEM_NODE and neighbor[1] in item_graph
        }
    if not profile:
        return item_pagerank(item_graph)

    personalization = {item_id: profile.get(item_id, 0.0) for item_id in item_graph}
    return item_pagerank(item_graph, personalization=personalization)
