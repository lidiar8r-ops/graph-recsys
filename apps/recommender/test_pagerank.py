"""Тесты PageRank на подграфе книг."""

import networkx as nx
import pytest

from apps.recommender.pagerank import (
    build_item_graph,
    item_pagerank,
    personalized_pagerank,
)


def make_graph(edges):
    graph = nx.Graph()
    for user_id, item_id, weight in edges:
        graph.add_edge(("user", user_id), ("item", item_id), weight=weight)
    return graph


def test_item_graph_projects_shared_users():
    graph = make_graph(
        [
            (1, 10, 2.0),
            (1, 11, 3.0),
            (2, 10, 4.0),
            (2, 12, 1.0),
        ]
    )

    item_graph = build_item_graph(graph)

    assert set(item_graph.nodes) == {10, 11, 12}
    assert item_graph[10][11]["weight"] == 6.0  # 2 * 3
    assert item_graph[10][12]["weight"] == 4.0  # 4 * 1
    assert not item_graph.has_edge(11, 12)


def test_item_pagerank_returns_distribution():
    graph = make_graph([(1, 10, 1.0), (1, 11, 1.0)])

    scores = item_pagerank(build_item_graph(graph))

    assert set(scores) == {10, 11}
    assert sum(scores.values()) == pytest.approx(1.0)


def test_personalized_pagerank_boosts_profile_items():
    graph = make_graph(
        [
            (1, 10, 5.0),
            (1, 11, 1.0),
            (2, 10, 1.0),
            (2, 12, 1.0),
        ]
    )
    item_graph = build_item_graph(graph)

    scores = personalized_pagerank(1, graph=graph, item_graph=item_graph)

    assert scores[10] == max(scores.values())
    assert scores[12] < scores[10]
