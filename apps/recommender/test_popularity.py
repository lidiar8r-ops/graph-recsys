"""Тесты популярности книг."""

import pytest
from django.contrib.auth import get_user_model

from apps.catalog.models import Item
from apps.interactions.models import Interaction
from apps.recommender.popularity import top_popular

User = get_user_model()


@pytest.fixture
def users(db):
    return [
        User.objects.create_user(username=f"reader-{number}", password=f"pass-{number}")
        for number in range(1, 4)
    ]


@pytest.mark.django_db
def test_top_popular_orders_by_weighted_score(users):
    books = [Item.objects.create(title=title) for title in ("Первая", "Вторая", "Третья")]
    for user in users[:2]:
        Interaction.objects.create(user=user, item=books[0], kind=Interaction.Kind.LIKE)
    Interaction.objects.create(
        user=users[0], item=books[1], kind=Interaction.Kind.RATING, rating=5
    )
    for user in users:
        Interaction.objects.create(user=user, item=books[2], kind=Interaction.Kind.VIEW)

    result = top_popular(limit=3)

    assert [row["item_id"] for row in result] == [books[1].id, books[0].id, books[2].id]
    assert result[0]["score"] == 5.0
    assert result[0]["average_rating"] == 5.0
    assert result[1]["interactions"] == 2


@pytest.mark.django_db
def test_top_popular_handles_empty_data_and_limit(users):
    assert top_popular() == []

    book = Item.objects.create(title="Единственная")
    Interaction.objects.create(user=users[0], item=book, kind=Interaction.Kind.VIEW)

    assert top_popular(limit=1)[0]["item_id"] == book.id
    assert top_popular(limit=0) == []
