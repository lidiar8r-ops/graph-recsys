"""Тесты построения и кэширования двудольного графа предпочтений."""

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache

from apps.catalog.models import Item
from apps.interactions.models import Interaction
from apps.recommender import graph as graph_module
from apps.recommender.graph import (
    GRAPH_CACHE_KEY,
    build_graph,
    get_graph,
    graph_signature,
    invalidate_graph_cache,
    item_node,
    user_node,
)

User = get_user_model()


@pytest.fixture
def alice(db):
    return User.objects.create_user(username="alice", password="pass-1")


@pytest.fixture
def boris(db):
    return User.objects.create_user(username="boris", password="pass-2")


@pytest.fixture
def books(db):
    return [Item.objects.create(title=f"Книга {number}") for number in range(1, 4)]


@pytest.mark.django_db
def test_build_graph_has_users_items_and_weights(alice, boris, books):
    Interaction.objects.create(user=alice, item=books[0], kind=Interaction.Kind.VIEW)
    Interaction.objects.create(user=alice, item=books[1], kind=Interaction.Kind.LIKE)
    Interaction.objects.create(
        user=boris, item=books[2], kind=Interaction.Kind.RATING, rating=5
    )

    graph = build_graph()

    assert graph.number_of_nodes() == 5
    assert graph.number_of_edges() == 3
    assert graph[user_node(alice.id)][item_node(books[0].id)]["weight"] == 0.2
    assert graph[user_node(alice.id)][item_node(books[1].id)]["weight"] == 1.0
    assert graph[user_node(boris.id)][item_node(books[2].id)]["weight"] == 1.0


@pytest.mark.django_db
def test_multiple_actions_on_one_pair_keep_max_weight(alice, books):
    Interaction.objects.create(user=alice, item=books[0], kind=Interaction.Kind.VIEW)
    Interaction.objects.create(user=alice, item=books[0], kind=Interaction.Kind.LIKE)
    Interaction.objects.create(
        user=alice, item=books[0], kind=Interaction.Kind.RATING, rating=4
    )

    graph = build_graph()

    assert graph.number_of_edges() == 1
    assert graph[user_node(alice.id)][item_node(books[0].id)]["weight"] == 1.0


@pytest.mark.django_db
def test_low_ratings_do_not_create_edges(alice, books):
    """Оценки 1 и 2 интереса не выражают: книга в истории, но не в графе."""
    Interaction.objects.create(
        user=alice, item=books[0], kind=Interaction.Kind.RATING, rating=1
    )
    Interaction.objects.create(
        user=alice, item=books[1], kind=Interaction.Kind.RATING, rating=2
    )

    assert build_graph().number_of_edges() == 0


@pytest.mark.django_db
def test_rating_3_has_medium_weight(alice, books):
    Interaction.objects.create(
        user=alice, item=books[0], kind=Interaction.Kind.RATING, rating=3
    )

    graph = build_graph()

    assert graph[user_node(alice.id)][item_node(books[0].id)]["weight"] == 0.5


@pytest.mark.django_db
def test_graph_is_cached_between_calls(alice, books, monkeypatch):
    Interaction.objects.create(user=alice, item=books[0], kind=Interaction.Kind.LIKE)
    get_graph()

    assert cache.get(GRAPH_CACHE_KEY) is not None

    def fail_build():
        pytest.fail("граф не должен пересобираться при неизменных данных")

    monkeypatch.setattr(graph_module, "build_graph", fail_build)
    assert get_graph().number_of_edges() == 1


@pytest.mark.django_db
def test_graph_rebuilds_when_interactions_change(alice, books):
    Interaction.objects.create(user=alice, item=books[0], kind=Interaction.Kind.VIEW)
    assert get_graph().number_of_edges() == 1

    Interaction.objects.create(user=alice, item=books[1], kind=Interaction.Kind.LIKE)
    assert get_graph().number_of_edges() == 2


@pytest.mark.django_db
def test_signature_changes_when_rating_updated(alice, books):
    interaction = Interaction.objects.create(
        user=alice, item=books[0], kind=Interaction.Kind.RATING, rating=2
    )
    before = graph_signature()

    interaction.rating = 5
    interaction.save()

    assert graph_signature() != before


@pytest.mark.django_db
def test_invalidate_removes_cached_graph(alice, books):
    Interaction.objects.create(user=alice, item=books[0], kind=Interaction.Kind.VIEW)
    get_graph()

    invalidate_graph_cache()

    assert cache.get(GRAPH_CACHE_KEY) is None
