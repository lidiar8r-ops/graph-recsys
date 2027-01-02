"""Тесты API рекомендаций: доступ, холодный старт, фильтрация, валидация."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.catalog.models import Item
from apps.interactions.models import Interaction

User = get_user_model()

URL = "/api/recommendations/"


@pytest.fixture
def reader(db):
    return User.objects.create_user(username="reader", password="pass-1")


@pytest.fixture
def other(db):
    return User.objects.create_user(username="other", password="pass-2")


@pytest.fixture
def books(db):
    return {
        name: Item.objects.create(title=name)
        for name in ("Alpha", "Beta", "Gamma", "Delta")
    }


def auth_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.mark.django_db
def test_anonymous_is_denied():
    assert APIClient().get(URL).status_code in (401, 403)


@pytest.mark.django_db
def test_cold_start_returns_popular(reader, other, books):
    Interaction.objects.create(user=other, item=books["Alpha"], kind=Interaction.Kind.LIKE)
    Interaction.objects.create(user=other, item=books["Beta"], kind=Interaction.Kind.VIEW)

    response = auth_client(reader).get(URL)

    assert response.status_code == 200
    results = response.data["results"]
    assert results
    assert results[0]["method"] == "popular"
    assert results[0]["item"]["title"] == "Alpha"
    assert results[0]["explanation"] == "Популярно у читателей"


@pytest.mark.django_db
def test_single_low_rating_gives_popular_not_genre(reader, other, books):
    """Единственная оценка 1 не делает жанр любимым: выдача — популярное,
    а сама книга в рекомендации не попадает."""
    Interaction.objects.create(
        user=reader, item=books["Alpha"], kind=Interaction.Kind.RATING, rating=1
    )
    Interaction.objects.create(user=other, item=books["Beta"], kind=Interaction.Kind.LIKE)

    response = auth_client(reader).get(URL, {"limit": 5})

    assert response.status_code == 200
    results = response.data["results"]
    titles = [row["item"]["title"] for row in results]
    assert "Alpha" not in titles
    assert results[0]["method"] == "popular"
    assert results[0]["item"]["title"] == "Beta"
    assert all("Жанр" not in row["explanation"] for row in results)


@pytest.mark.django_db
def test_recommendations_exclude_own_items_and_explain(reader, other, books):
    Interaction.objects.create(
        user=reader, item=books["Alpha"], kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=other, item=books["Alpha"], kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=other, item=books["Beta"], kind=Interaction.Kind.RATING, rating=5
    )

    response = auth_client(reader).get(URL, {"limit": 5})

    assert response.status_code == 200
    results = response.data["results"]
    titles = [row["item"]["title"] for row in results]
    assert "Alpha" not in titles
    assert "Beta" in titles
    assert all(row["explanation"] for row in results)
    beta = next(row for row in results if row["item"]["title"] == "Beta")
    assert beta["source_item"]["title"] == "Alpha"
    assert beta["explanation"] == "Похоже на «Alpha»"


@pytest.mark.django_db
def test_compilations_are_hidden_from_recommendations(reader, other, books):
    collection = Item.objects.create(title="Фантастика 2026-63. Компиляция. Книги 1-18")
    Interaction.objects.create(
        user=reader, item=books["Alpha"], kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=other, item=books["Alpha"], kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=other, item=books["Beta"], kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=other, item=collection, kind=Interaction.Kind.RATING, rating=5
    )

    response = auth_client(reader).get(URL, {"limit": 5})

    titles = [row["item"]["title"] for row in response.data["results"]]
    assert "Beta" in titles
    assert all("Компиляция" not in title for title in titles)


@pytest.mark.django_db
def test_compilations_are_hidden_in_cold_start(reader, other, books):
    collection = Item.objects.create(title="Фантастика 2026-63. Компиляция. Книги 1-18")
    Interaction.objects.create(
        user=other, item=collection, kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(user=other, item=books["Gamma"], kind=Interaction.Kind.VIEW)

    response = auth_client(reader).get(URL)

    titles = [row["item"]["title"] for row in response.data["results"]]
    assert "Gamma" in titles
    assert all("Компиляция" not in title for title in titles)


@pytest.mark.django_db
def test_method_switch_and_validation(reader, other, books):
    Interaction.objects.create(
        user=reader, item=books["Alpha"], kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=other, item=books["Alpha"], kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=other, item=books["Beta"], kind=Interaction.Kind.RATING, rating=4
    )
    client = auth_client(reader)

    assert client.get(URL, {"method": "knn"}).status_code == 200
    assert client.get(URL, {"method": "pagerank"}).status_code == 200
    assert client.get(URL, {"method": "content"}).status_code == 200
    assert client.get(URL, {"method": "popular"}).status_code == 200
    assert client.get(URL, {"method": "unknown"}).status_code == 400
    assert client.get(URL, {"limit": 0}).status_code == 400
    assert client.get(URL, {"limit": 51}).status_code == 400
    assert client.get(URL, {"limit": "abc"}).status_code == 400

    pagerank = client.get(URL, {"method": "pagerank", "limit": 5})
    titles = [row["item"]["title"] for row in pagerank.data["results"]]
    assert "Alpha" not in titles  # прочитанное не рекомендуем и в PageRank
