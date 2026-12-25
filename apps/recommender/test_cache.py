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
