"""Тесты гибридного рекомендера: лимит выдачи и жанровый профиль."""

import networkx as nx
import pytest

from apps.catalog.models import Genre, Item
from apps.recommender.hybrid import (
    _min_max,
    _single_method_rows,
    content_scores,
    recommend,
    user_genre_weights,
)


def test_min_max_keeps_zeros_at_zero():
    """Отсутствие сигнала у всех кандидатов — ноль, а не максимум."""
    assert _min_max({1: 0.0, 2: 0.0}) == {1: 0.0, 2: 0.0}


def test_min_max_equal_positive_values_become_one():
    assert _min_max({1: 2.0, 2: 2.0}) == {1: 1.0, 2: 1.0}


def test_min_max_regular_scale():
    assert _min_max({1: 0.0, 2: 5.0}) == {1: 0.0, 2: 1.0}


@pytest.mark.django_db
def test_hybrid_content_component_is_zero_without_genres():
    """У книг без жанров жанровый компонент нулевой, а не максимальный."""
    liked = Item.objects.create(title="Без жанра")
    candidate = Item.objects.create(title="Тоже без жанра")

    graph = nx.Graph()
    graph.add_edge(("user", 1), ("item", liked.id), weight=1.0)
    graph.add_edge(("user", 2), ("item", liked.id), weight=1.0)
    graph.add_edge(("user", 2), ("item", candidate.id), weight=1.0)
    profiles = {1: {liked.id: 1.0}, 2: {liked.id: 1.0, candidate.id: 1.0}}

    rows = recommend(
        1, limit=5, method="hybrid", graph=graph, profiles=profiles, exclude={liked.id}
    )

    assert rows[0]["item_id"] == candidate.id
    assert rows[0]["components"]["content"] == 0.0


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


@pytest.mark.django_db
def test_content_method_returns_favourite_genre_books():
    fantasy = Genre.objects.create(name="Фантастика")
    detective = Genre.objects.create(name="Детектив")
    liked = Item.objects.create(title="Аэлита")
    similar = Item.objects.create(title="Туманность Андромеды")
    other = Item.objects.create(title="Убийство в доме викария")
    liked.genres.add(fantasy)
    similar.genres.add(fantasy)
    other.genres.add(detective)

    graph = nx.Graph()
    graph.add_edge(("user", 1), ("item", liked.id), weight=5.0)
    profiles = {1: {liked.id: 5.0}}

    rows = recommend(
        1,
        limit=5,
        method="content",
        graph=graph,
        profiles=profiles,
        exclude={liked.id},
    )

    assert [row["item_id"] for row in rows] == [similar.id]


@pytest.mark.django_db
def test_genre_weights_follow_profile_only():
    fantasy = Genre.objects.create(name="Фантастика")
    detective = Genre.objects.create(name="Детектив")
    fantasy_book = Item.objects.create(title="Аэлита")
    detective_book = Item.objects.create(title="Убийство в доме викария")
    fantasy_book.genres.add(fantasy)
    detective_book.genres.add(detective)

    weights = user_genre_weights({fantasy_book.id: 5.0})

    assert weights == {fantasy.id: 5.0}


@pytest.mark.django_db
def test_hidden_book_does_not_leak_into_content_scores():
    """Скрытая книга исключена из профиля — её жанры не добавляют ей очков."""
    fantasy = Genre.objects.create(name="Фантастика")
    detective = Genre.objects.create(name="Детектив")
    fantasy_book = Item.objects.create(title="Аэлита")
    hidden_book = Item.objects.create(title="Собака Баскервилей")
    fantasy_book.genres.add(fantasy)
    hidden_book.genres.add(detective)

    scores = content_scores({fantasy_book.id: 5.0}, {fantasy_book.id, hidden_book.id})

    assert set(scores) == {fantasy_book.id}
