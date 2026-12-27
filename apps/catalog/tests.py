"""Тесты моделей каталога."""

import pytest
from django.db import IntegrityError

from apps.catalog.models import Author, Genre, Item


@pytest.mark.django_db
def test_item_relations_and_str():
    author = Author.objects.create(name="Михаил Булгаков")
    genre = Genre.objects.create(name="Роман")
    item = Item.objects.create(
        title="Мастер и Маргарита",
        year=1925,
        source_id="1",
    )
    item.authors.add(author)
    item.genres.add(genre)

    assert str(item) == "Мастер и Маргарита"
    assert list(item.authors.all()) == [author]
    assert list(item.genres.all()) == [genre]


@pytest.mark.django_db
def test_cover_hue_is_stable_and_in_range():
    first = Item.objects.create(title="Книга A")
    second = Item.objects.create(title="Книга B")

    assert 0 <= first.cover_hue < 360
    assert first.cover_hue == Item.objects.get(pk=first.pk).cover_hue
    assert first.cover_hue != second.cover_hue


@pytest.mark.django_db(transaction=True)
def test_source_id_is_unique_when_not_empty():
    Item.objects.create(title="Книга A", source_id="42")

    with pytest.raises(IntegrityError):
        Item.objects.create(title="Книга B", source_id="42")


@pytest.mark.django_db
def test_empty_source_id_does_not_conflict():
    Item.objects.create(title="Книга A")
    Item.objects.create(title="Книга B")

    assert Item.objects.count() == 2


@pytest.mark.django_db
def test_items_ordered_by_title():
    Item.objects.create(title="Яблоко")
    Item.objects.create(title="Апельсин")

    assert [item.title for item in Item.objects.all()] == ["Апельсин", "Яблоко"]
