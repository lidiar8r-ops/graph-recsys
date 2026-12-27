"""Тесты гибридного рекомендера: лимит выдачи и жанровый профиль."""

import networkx as nx

from apps.recommender.hybrid import _single_method_rows, recommend


def test_single_method_rows_excludes_before_limiting():
    """Знакомые книги не занимают места в выдаче."""
    scores = {item_id: float(10 - item_id) for item_id in range(1, 11)}

    rows = _single_method_rows(
        scores, limit=3, pool=10, name="pagerank", exclude=frozenset({1, 2, 3})
    )

    assert [row["item_id"] for row in rows] == [4, 5, 6]


def test_pagerank_keeps_requested_limit_with_wide_profile():
    """PageRank возвращает ровно limit книг, а не limit + число знакомых."""
    graph = nx.Graph()
    for item_id in range(10):
        graph.add_edge(("user", 1), ("item", item_id), weight=1.0)
    for item_id in range(30):
        graph.add_edge(("user", 2), ("item", item_id), weight=2.0)
    profiles = {1: {item_id: 1.0 for item_id in range(10)}}

    rows = recommend(
        1,
        limit=5,
        method="pagerank",
        graph=graph,
        profiles=profiles,
        exclude=set(range(10)),
    )

    assert len(rows) == 5
    assert {row["item_id"] for row in rows}.isdisjoint(range(10))
