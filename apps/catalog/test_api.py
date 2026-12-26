"""Тесты REST API каталога: выдача, поиск, фильтры, справочники."""

import pytest
from rest_framework.test import APIClient

from apps.catalog.models import Author, Genre, Item


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def books(db):
    """Три книги с разными авторами, жанрами и годами."""
    tolkien = Author.objects.create(name="Дж. Р. Р. Толкин")
    pratchett = Author.objects.create(name="Терри Пратчетт")
    fantasy = Genre.objects.create(name="fantasy")
    humor = Genre.objects.create(name="humor")

    hobbit = Item.objects.create(
        title="Хоббит", year=1937, description="Сказка о приключениях Бильбо."
    )
    hobbit.authors.add(tolkien)
    hobbit.genres.add(fantasy)

    lord = Item.objects.create(title="Властелин колец", year=1954, description="Эпопея.")
    lord.authors.add(tolkien)
    lord.genres.add(fantasy)

    nation = Item.objects.create(title="Нация без фантазии", year=1996)
    nation.authors.add(pratchett)
    nation.genres.add(fantasy, humor)

    return {"tolkien": tolkien, "pratchett": pratchett, "hobbit": hobbit}


@pytest.mark.django_db
def test_item_list_returns_nested_authors_and_genres(client, books):
    response = client.get("/api/items/")

    assert response.status_code == 200
    assert response.data["count"] == 3
    first = response.data["results"][0]
    assert first["title"] == "Властелин колец"
    assert first["authors"] == [{"id": books["tolkien"].id, "name": "Дж. Р. Р. Толкин"}]
    assert [genre["name"] for genre in first["genres"]] == ["fantasy"]
    assert first["genres"][0]["display_name"] == "Фэнтези"


@pytest.mark.django_db
def test_item_detail(client, books):
    response = client.get(f"/api/items/{books['hobbit'].id}/")

    assert response.status_code == 200
    assert response.data["title"] == "Хоббит"
    assert response.data["year"] == 1937


@pytest.mark.django_db
def test_item_detail_404(client, db):
    response = client.get("/api/items/999999/")

    assert response.status_code == 404


@pytest.mark.django_db
def test_search_by_title_and_author(client, books):
    # Поиск регистронезависимый, в том числе для кириллицы.
    by_title = client.get("/api/items/", {"search": "хоббит"})
    by_author = client.get("/api/items/", {"search": "пратчетт"})

    assert [item["title"] for item in by_title.data["results"]] == ["Хоббит"]
    assert [item["title"] for item in by_author.data["results"]] == ["Нация без фантазии"]


@pytest.mark.django_db
def test_search_by_genre_is_case_insensitive(client, db):
    genre = Genre.objects.create(name="Бытовое фэнтези")
    book = Item.objects.create(title="Участковый некромант")
    book.genres.add(genre)

    response = client.get("/api/items/", {"search": "бытовое фэнтези"})

    assert [item["title"] for item in response.data["results"]] == ["Участковый некромант"]


@pytest.mark.django_db
def test_filter_by_multiple_genres(client, books):
    response = client.get("/api/items/", {"genres": "humor,unknown"})

    assert response.data["count"] == 1
    assert response.data["results"][0]["title"] == "Нация без фантазии"


@pytest.mark.django_db
def test_filter_by_author_and_year(client, books):
    by_author = client.get("/api/items/", {"authors": "Дж. Р. Р. Толкин"})
    by_year = client.get("/api/items/", {"year_min": "1950"})

    assert by_author.data["count"] == 2
    assert [item["title"] for item in by_year.data["results"]] == [
        "Властелин колец",
        "Нация без фантазии",
    ]


@pytest.mark.django_db
def test_filter_has_description(client, books):
    response = client.get("/api/items/", {"has_description": "true"})

    assert response.data["count"] == 2


@pytest.mark.django_db
def test_ordering_by_year(client, books):
    response = client.get("/api/items/", {"ordering": "-year"})

    years = [item["year"] for item in response.data["results"]]
    assert years == [1996, 1954, 1937]


@pytest.mark.django_db
def test_genres_and_authors_directories(client, books):
    genres = client.get("/api/genres/")
    authors = client.get("/api/authors/")

    assert genres.status_code == 200
    fantasy = next(g for g in genres.data["results"] if g["name"] == "fantasy")
    assert fantasy["items_count"] == 3
    tolkien = next(a for a in authors.data["results"] if a["name"] == "Дж. Р. Р. Толкин")
    assert tolkien["items_count"] == 2
