"""Сквозной сценарий: регистрация → вход → оценка → рекомендации → статистика."""

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse

from apps.catalog.models import Item
from apps.interactions.models import Interaction

User = get_user_model()


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.mark.django_db
def test_full_user_journey(client):
    first = Item.objects.create(title="Первая книга")
    second = Item.objects.create(title="Вторая книга")
    neighbour = User.objects.create_user(username="neighbour", password="pass-2")
    Interaction.objects.create(
        user=neighbour, item=first, kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=neighbour, item=second, kind=Interaction.Kind.RATING, rating=4
    )

    signup = client.post(
        reverse("frontend:signup"),
        {
            "username": "newbie",
            "password1": "strong-pass-123",
            "password2": "strong-pass-123",
        },
    )
    assert signup.status_code == 302

    assert client.login(username="newbie", password="strong-pass-123")

    rating = client.post(reverse("frontend:preferences"), {"item": first.id, "rating": 5})
    assert rating.status_code == 302
    assert Interaction.objects.filter(
        user__username="newbie", item=first, kind=Interaction.Kind.RATING, rating=5
    ).exists()

    recommendations = client.get(reverse("frontend:recommendations"))
    assert recommendations.status_code == 200
    assert "Вторая книга" in recommendations.content.decode()

    stats = client.get(reverse("analytics:stats"))
    assert stats.status_code == 200
