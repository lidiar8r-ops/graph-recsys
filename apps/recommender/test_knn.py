"""Тесты kNN: косинусная близость и рекомендации по соседям."""

import networkx as nx
import pytest

from apps.recommender.knn import (
    cosine_similarity,
    knn_scores,
    similar_users,
    user_profiles,
)


def make_graph(edges):
    graph = nx.Graph()
    for user_id, item_id, weight in edges:
        graph.add_edge(("user", user_id), ("item", item_id), weight=weight)
    return graph


def test_cosine_similarity_extremes():
    assert cosine_similarity({1: 5.0, 2: 3.0}, {1: 5.0, 2: 3.0}) == pytest.approx(1.0)
    assert cosine_similarity({1: 1.0}, {2: 1.0}) == 0.0
    assert cosine_similarity({}, {1: 1.0}) == 0.0


def test_similar_users_rank_by_shared_items():
    graph = make_graph(
        [
            (1, 10, 5.0),
            (1, 11, 4.0),
            (2, 10, 5.0),
            (2, 11, 4.0),
            (3, 10, 1.0),
        ]
    )

    neighbors = similar_users(user_profiles(graph), 1, limit=5)

    assert [row["user_id"] for row in neighbors] == [2, 3]
    assert neighbors[0]["similarity"] > neighbors[1]["similarity"]


def test_knn_scores_excludes_known_items_and_prefers_close_neighbor():
    graph = make_graph(
        [
            (1, 10, 5.0),
            (2, 10, 5.0),
            (2, 11, 5.0),
            (3, 10, 1.0),
            (3, 12, 1.0),
        ]
    )
    profiles = user_profiles(graph)

    scores = knn_scores(1, graph=graph, profiles=profiles, neighbors=5)

    assert 10 not in scores  # свою книгу не рекомендуем
    assert 11 in scores
    assert 12 in scores
    assert scores[11] > scores[12]  # сосед с похожим профилем весит больше
