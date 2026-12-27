"""Тесты моделей каталога."""

import pytest
from django.db import IntegrityError

from apps.catalog.models import Author, Genre, Item
from apps.catalog.titles import is_compilation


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
def test_cover_palette_is_stable_and_in_range():
    genre = Genre.objects.create(name="Фантастика")
    first = Item.objects.create(title="Книга A")
    first.genres.add(genre)

    assert 0 <= first.cover_palette < 8
    assert first.cover_palette == Item.objects.get(pk=first.pk).cover_palette
    assert Item.objects.create(title="Книга B").cover_palette < 8


def test_is_compilation_detects_collections():
    assert is_compilation("Фантастика 2026-63. Компиляция. Книги 1-18")
    assert is_compilation("КОМПИЛЯЦИЯ. Книги 1-27")
    assert not is_compilation("Печать Змеи")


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
