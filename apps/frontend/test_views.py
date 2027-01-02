"""Тесты страниц интерфейса: вход, предпочтения, рекомендации."""

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client
from django.urls import reverse

from apps.catalog.models import Item
from apps.interactions.models import Interaction

User = get_user_model()


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def reader(db):
    return User.objects.create_user(username="reader", password="pass-1")


@pytest.fixture
def book(db):
    return Item.objects.create(title="Пикник на обочине", year=1972)


@pytest.mark.django_db
def test_home_shows_landing_for_anonymous():
    response = Client().get("/")

    assert response.status_code == 200
    assert "Книжное созвездие" in response.content.decode()


@pytest.mark.django_db
def test_home_popular_books_skip_compilations():
    other = User.objects.create_user(username="other", password="pass-2")
    book = Item.objects.create(title="Обычная книга")
    collection = Item.objects.create(title="Сборник. Компиляция. Книги 1-5")
    Interaction.objects.create(
        user=other, item=collection, kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(user=other, item=book, kind=Interaction.Kind.VIEW)

    content = Client().get("/").content.decode()

    assert "Обычная книга" in content
    assert "Компиляция" not in content


@pytest.mark.django_db
def test_preferences_hides_compilations(client, reader):
    client.force_login(reader)
    book = Item.objects.create(title="Обычная книга")
    collection = Item.objects.create(title="Сборник. Компиляция. Книги 1-5")
    Interaction.objects.create(
        user=reader, item=book, kind=Interaction.Kind.RATING, rating=4
    )
    Interaction.objects.create(
        user=reader, item=collection, kind=Interaction.Kind.RATING, rating=5
    )

    content = client.get("/preferences/").content.decode()

    assert "Обычная книга" in content
    assert "Компиляция" not in content


@pytest.mark.django_db
def test_preferences_paginates_catalog(client, reader):
    """Каталог листается постранично по всему объёму, а не обрывается."""
    client.force_login(reader)
    Item.objects.bulk_create(Item(title=f"Книга {number:03d}") for number in range(45))

    first = client.get("/preferences/").content.decode()
    third = client.get("/preferences/?page=3").content.decode()

    assert "Книга 000" in first
    assert "Книга 044" not in first
    assert "Книга 044" in third
    assert "Страница 1 из 3" in first
    assert "Страница 3 из 3" in third
    assert "книг: 45" in first


@pytest.mark.django_db
def test_rate_keeps_page_and_query(client, reader):
    """После оценки читатель остаётся на той же странице каталога."""
    client.force_login(reader)
    Item.objects.bulk_create(Item(title=f"Книга {number:03d}") for number in range(25))
    target = Item.objects.order_by("id")[22]

    response = client.post("/preferences/?page=2", {"item": target.id, "rating": 5})

    assert response.status_code == 302
    assert "page=2" in response["Location"]
    assert Interaction.objects.filter(user=reader, item=target, rating=5).exists()


@pytest.mark.django_db
def test_home_redirects_authenticated(client, reader):
    client.force_login(reader)

    response = client.get("/")

    assert response.status_code == 302
    assert response["Location"] == reverse("frontend:preferences")


@pytest.mark.django_db
def test_login_page_hides_personal_nav():
    response = Client().get(reverse("login"))
    content = response.content.decode()

    assert "Статистика" not in content
    assert "Предпочтения" not in content
    assert "Рекомендации" not in content
    assert "Войти" in content


@pytest.mark.django_db
def test_authenticated_nav_shows_personal_links(client, reader):
    client.force_login(reader)

    content = client.get(reverse("frontend:preferences")).content.decode()

    assert "Рекомендации" in content
    assert "Статистика" in content


@pytest.mark.django_db
def test_preferences_requires_login():
    response = Client().get(reverse("frontend:preferences"))

    assert response.status_code == 302
    assert reverse("login") in response["Location"]


@pytest.mark.django_db
def test_preferences_shows_catalog(client, reader, book):
    client.force_login(reader)

    response = client.get(reverse("frontend:preferences"))

    assert response.status_code == 200
    assert "Пикник на обочине" in response.content.decode()


@pytest.mark.django_db
def test_rate_book_saves_and_updates(client, reader, book):
    client.force_login(reader)
    url = reverse("frontend:preferences")

    client.post(url, {"item": book.id, "rating": 5})
    client.post(url, {"item": book.id, "rating": 3})

    interaction = Interaction.objects.get(
        user=reader, item=book, kind=Interaction.Kind.RATING
    )
    assert interaction.rating == 3
    assert Interaction.objects.count() == 1


@pytest.mark.django_db
def test_invalid_rating_is_rejected(client, reader, book):
    client.force_login(reader)

    response = client.post(reverse("frontend:preferences"), {"item": book.id, "rating": 9})

    assert response.status_code == 302
    assert not Interaction.objects.exists()


@pytest.mark.django_db
def test_search_filters_catalog(client, reader, book):
    Item.objects.create(title="Совсем другая книга")
    client.force_login(reader)

    response = client.get(reverse("frontend:preferences"), {"q": "Пикник"})
    content = response.content.decode()

    assert "Пикник на обочине" in content
    assert "Совсем другая книга" not in content


@pytest.mark.django_db
def test_search_is_case_insensitive_for_cyrillic(client, reader, book):
    client.force_login(reader)

    response = client.get(reverse("frontend:preferences"), {"q": "пикник"})

    assert "Пикник на обочине" in response.content.decode()


@pytest.mark.django_db
def test_long_description_can_be_expanded(client, reader):
    Item.objects.create(title="Длинная", description="Описание " * 40)
    client.force_login(reader)

    content = client.get(reverse("frontend:preferences")).content.decode()

    assert "Показать полностью" in content
    assert 'data-less="Свернуть"' in content


@pytest.mark.django_db
def test_description_expansion_has_no_gap(client, reader):
    description = "A" * 140 + "B" * 20
    Item.objects.create(title="Без разрыва", description=description)
    client.force_login(reader)

    content = client.get(reverse("frontend:preferences")).content.decode()

    assert "A" * 140 in content
    assert "B" * 20 in content


@pytest.mark.django_db
def test_recommendations_requires_login():
    response = Client().get(reverse("frontend:recommendations"))

    assert response.status_code == 302
    assert reverse("login") in response["Location"]


@pytest.mark.django_db
def test_recommendations_page_shows_results(client, reader, book):
    second = Item.objects.create(title="Вторая книга")
    other = User.objects.create_user(username="other", password="pass-2")
    Interaction.objects.create(
        user=reader, item=book, kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=other, item=book, kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=other, item=second, kind=Interaction.Kind.RATING, rating=4
    )
    client.force_login(reader)

    response = client.get(reverse("frontend:recommendations"))
    content = response.content.decode()

    assert response.status_code == 200
    assert "Вторая книга" in content
    assert "Похоже на" in content
    assert "CF" in content


@pytest.mark.django_db
def test_recommendations_method_switch(client, reader):
    client.force_login(reader)

    popular = client.get(reverse("frontend:recommendations"), {"method": "popular"})
    unknown = client.get(reverse("frontend:recommendations"), {"method": "unknown"})

    assert popular.status_code == 200
    assert unknown.status_code == 200


@pytest.mark.django_db
def test_signup_creates_user(client):
    response = client.post(
        reverse("frontend:signup"),
        {
            "username": "newbie",
            "password1": "strong-pass-123",
            "password2": "strong-pass-123",
        },
    )

    assert response.status_code == 302
    assert User.objects.filter(username="newbie").exists()
