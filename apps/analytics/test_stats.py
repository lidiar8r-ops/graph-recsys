"""Тесты страницы статистики и сервисов аналитики."""

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from apps.analytics import services
from apps.catalog.models import Genre, Item
from apps.interactions.models import Interaction

User = get_user_model()


@pytest.mark.django_db
def test_stats_page_is_public():
    response = Client().get(reverse("analytics:stats"))

    assert response.status_code == 200
    assert "Статистика" in response.content.decode()


@pytest.mark.django_db
def test_overview_and_distributions():
    genre = Genre.objects.create(name="Фантастика")
    first = Item.objects.create(title="Первая")
    first.genres.add(genre)
    second = Item.objects.create(title="Вторая")
    second.genres.add(genre)
    reader = User.objects.create_user(username="reader", password="pass-1")
    Interaction.objects.create(
        user=reader, item=first, kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(user=reader, item=first, kind=Interaction.Kind.LIKE)

    overview = services.overview()
    assert overview["items"] == 2
    assert overview["users"] == 1
    assert overview["interactions"] == 2
    assert overview["items_with_interactions"] == 1
    assert overview["coverage_percent"] == 50.0

    genres = services.genre_distribution()
    assert genres[0] == {"name": "Фантастика", "items": 2}

    kinds = {row["kind"]: row["count"] for row in services.interaction_breakdown()}
    assert kinds == {"rating": 1, "like": 1}

    ratings = services.rating_distribution()
    assert [row["rating"] for row in ratings] == [1, 2, 3, 4, 5]
    assert ratings[4]["count"] == 1

    coverage = services.recommendation_coverage()
    assert coverage["total"] == 2
    assert coverage["with_actions"] == 1
    assert coverage["with_positive"] == 1
    assert coverage["cold"] == 1
    assert coverage["with_actions_percent"] == 50.0
    assert coverage["cold_percent"] == 50.0


@pytest.mark.django_db
def test_recommendation_coverage_counts_only_positive_actions():
    reader = User.objects.create_user(username="reader", password="pass-1")
    liked = Item.objects.create(title="Лайкнутая")
    rated_low = Item.objects.create(title="Низкая оценка")
    viewed = Item.objects.create(title="Просмотр")
    Interaction.objects.create(user=reader, item=liked, kind=Interaction.Kind.LIKE)
    Interaction.objects.create(
        user=reader, item=rated_low, kind=Interaction.Kind.RATING, rating=2
    )
    Interaction.objects.create(user=reader, item=viewed, kind=Interaction.Kind.VIEW)

    coverage = services.recommendation_coverage()

    assert coverage["with_actions"] == 3
    assert coverage["with_positive"] == 1
    assert coverage["cold"] == 0


@pytest.mark.django_db
def test_genre_distribution_merges_same_display_name():
    first = Genre.objects.create(name="popadancy")
    second = Genre.objects.create(name="popadanec")
    first_book = Item.objects.create(title="Первая")
    first_book.genres.add(first)
    second_book = Item.objects.create(title="Вторая")
    second_book.genres.add(second)

    genres = services.genre_distribution()

    assert {"name": "Попаданцы", "items": 2} in genres


@pytest.mark.django_db
def test_stats_page_renders_chart_data():
    reader = User.objects.create_user(username="reader", password="pass-1")
    item = Item.objects.create(title="Пикник на обочине")
    Interaction.objects.create(
        user=reader, item=item, kind=Interaction.Kind.RATING, rating=5
    )

    response = Client().get(reverse("analytics:stats"))
    content = response.content.decode()

    assert response.status_code == 200
    assert "Пикник на обочине" in content
    assert "Охват рекомендаций" in content
    assert "popular-data" in content
    assert "chart.umd.min.js" in content


@pytest.mark.django_db
def test_stats_api_returns_json():
    reader = User.objects.create_user(username="reader", password="pass-1")
    item = Item.objects.create(title="Пикник на обочине")
    Interaction.objects.create(
        user=reader, item=item, kind=Interaction.Kind.RATING, rating=5
    )

    response = Client().get("/api/stats/")
    data = response.json()

    assert response.status_code == 200
    assert set(data) == {
        "overview",
        "recommendation_coverage",
        "popular",
        "genres",
        "interactions",
        "ratings",
    }
    assert data["overview"]["items"] == 1
    assert data["recommendation_coverage"]["with_actions"] == 1
    assert data["popular"][0]["title"] == "Пикник на обочине"
