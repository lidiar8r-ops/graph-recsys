"""Тесты совместной встречаемости книг."""

import pytest
from django.contrib.auth import get_user_model

from apps.catalog.models import Item
from apps.interactions.models import Interaction
from apps.recommender.cooccurrence import item_neighbors, top_pairs
from apps.recommender.graph import build_graph

User = get_user_model()


@pytest.fixture
def scene(db):
    alice = User.objects.create_user(username="alice", password="pass-1")
    boris = User.objects.create_user(username="boris", password="pass-2")
    first = Item.objects.create(title="Первая")
    second = Item.objects.create(title="Вторая")
    third = Item.objects.create(title="Третья")
    # alice читала первую и вторую, boris — первую и третью
    Interaction.objects.create(
        user=alice, item=first, kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=alice, item=second, kind=Interaction.Kind.RATING, rating=4
    )
    Interaction.objects.create(
        user=boris, item=first, kind=Interaction.Kind.RATING, rating=4
    )
    Interaction.objects.create(
        user=boris, item=third, kind=Interaction.Kind.RATING, rating=5
    )
    return {"first": first, "second": second, "third": third}


@pytest.mark.django_db
def test_item_neighbors_finds_books_read_by_same_users(scene):
    neighbors = item_neighbors(scene["first"].id, graph=build_graph(), limit=5)

    by_id = {row["item_id"]: row["score"] for row in neighbors}
    assert by_id[scene["second"].id] == pytest.approx(0.8)  # alice: 1.0 * 0.8
    assert by_id[scene["third"].id] == pytest.approx(0.8)  # boris: 0.8 * 1.0


@pytest.mark.django_db
def test_unknown_item_has_no_neighbors(scene):
    assert item_neighbors(999_999, graph=build_graph()) == []


@pytest.mark.django_db
def test_top_pairs_ranks_by_shared_users(scene):
    pairs = top_pairs(graph=build_graph(), limit=10)

    scores = {(row["item_a"], row["item_b"]): row["score"] for row in pairs}
    assert scores[(scene["first"].id, scene["second"].id)] == pytest.approx(0.8)
    assert scores[(scene["first"].id, scene["third"].id)] == pytest.approx(0.8)
    assert (scene["second"].id, scene["third"].id) not in scores


@pytest.mark.django_db
def test_top_pairs_respects_limit(scene):
    assert top_pairs(graph=build_graph(), limit=0) == []
