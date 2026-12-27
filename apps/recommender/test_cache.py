"""Тесты кэша рекомендаций и инвалидации графа."""

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache

from apps.catalog.models import Item
from apps.interactions.models import Interaction
from apps.recommender import services
from apps.recommender.graph import GRAPH_CACHE_KEY, get_graph

User = get_user_model()


@pytest.fixture
def reader(db):
    return User.objects.create_user(username="reader", password="pass-1")


@pytest.fixture
def book(db):
    return Item.objects.create(title="Пикник на обочине")


def counting_builder(monkeypatch):
    """Подменить сборку выдачи счётчиком вызовов."""
    calls = {"count": 0}
    original = services._build_recommendations

    def wrapper(*args, **kwargs):
        calls["count"] += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(services, "_build_recommendations", wrapper)
    return calls


@pytest.mark.django_db
def test_second_call_uses_cache(monkeypatch, reader):
    calls = counting_builder(monkeypatch)

    services.recommendations_for_user(reader)
    services.recommendations_for_user(reader)

    assert calls["count"] == 1


@pytest.mark.django_db
def test_new_interaction_invalidates_recommendations(monkeypatch, reader, book):
    calls = counting_builder(monkeypatch)

    services.recommendations_for_user(reader)
    Interaction.objects.create(
        user=reader, item=book, kind=Interaction.Kind.RATING, rating=5
    )
    services.recommendations_for_user(reader)

    assert calls["count"] == 2


@pytest.mark.django_db
def test_item_change_invalidates_recommendations(monkeypatch, reader, book):
    """Замена книги у действия тоже сбрасывает кэш — агрегаты при этом не меняются."""
    second = Item.objects.create(title="Трудно быть богом")
    interaction = Interaction.objects.create(
        user=reader, item=book, kind=Interaction.Kind.RATING, rating=5
    )
    calls = counting_builder(monkeypatch)

    services.recommendations_for_user(reader)
    interaction.item = second
    interaction.save(update_fields=["item"])
    services.recommendations_for_user(reader)

    assert calls["count"] == 2


@pytest.mark.django_db
def test_cached_results_match_uncached_after_item_change(reader):
    first = Item.objects.create(title="Пикник на обочине")
    second = Item.objects.create(title="Трудно быть богом")
    third = Item.objects.create(title="Отель")
    other = User.objects.create_user(username="other", password="pass-2")
    interaction = Interaction.objects.create(
        user=reader, item=first, kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=other, item=first, kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=other, item=second, kind=Interaction.Kind.RATING, rating=4
    )
    Interaction.objects.create(
        user=other, item=third, kind=Interaction.Kind.RATING, rating=4
    )

    services.recommendations_for_user(reader)
    interaction.item = second
    interaction.save(update_fields=["item"])

    cached = services.recommendations_for_user(reader)
    fresh = services.recommendations_for_user(reader, use_cache=False)

    assert [row["item"].id for row in cached] == [row["item"].id for row in fresh]


@pytest.mark.django_db
def test_use_cache_false_bypasses_cache(monkeypatch, reader):
    calls = counting_builder(monkeypatch)

    services.recommendations_for_user(reader)
    services.recommendations_for_user(reader, use_cache=False)

    assert calls["count"] == 2


@pytest.mark.django_db
def test_interaction_clears_graph_cache(reader, book):
    get_graph()
    assert cache.get(GRAPH_CACHE_KEY) is not None

    Interaction.objects.create(user=reader, item=book, kind=Interaction.Kind.VIEW)

    assert cache.get(GRAPH_CACHE_KEY) is None
