"""Тесты идемпотентного импорта каталога из CSV."""

import csv
from io import StringIO

import pytest
from django.core.management import call_command

from apps.catalog.management.commands.import_catalog import parse_authors, parse_genres
from apps.catalog.models import Author, Genre, Item

HEADER = ["source_id", "title", "authors", "genres", "description", "year"]
ROWS = [
    ["1", "Рожденный, чтобы жечь!", "Лим Дмитрий; NikL", '["sf_fantasy"]', "Аннотация 1", "2015"],
    ["2", "Детский сад", "Джиллиан", '["sf_fantasy", "popadanec"]', "Аннотация 2", ""],
    ["3", "Без автора и года", "", "[]", "", None],
]


def write_csv(path, rows=ROWS):
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(HEADER)
        writer.writerows(rows)


def run_import(path, *extra):
    out = StringIO()
    call_command("import_catalog", "--csv", str(path), *extra, stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_import_creates_items_authors_and_genres(tmp_path):
    path = tmp_path / "catalog.csv"
    write_csv(path)

    run_import(path)

    assert Item.objects.count() == 3
    item = Item.objects.get(source_id="1")
    assert item.title == "Рожденный, чтобы жечь!"
    assert item.year == 2015
    assert sorted(a.name for a in item.authors.all()) == ["NikL", "Лим Дмитрий"]
    assert [g.name for g in item.genres.all()] == ["sf_fantasy"]

    no_author = Item.objects.get(source_id="3")
    assert no_author.authors.count() == 0
    assert no_author.year is None


@pytest.mark.django_db
def test_import_is_idempotent(tmp_path):
    path = tmp_path / "catalog.csv"
    write_csv(path)

    run_import(path)
    ids = dict(Item.objects.values_list("source_id", "id"))
    run_import(path)

    assert Item.objects.count() == 3
    assert dict(Item.objects.values_list("source_id", "id")) == ids
    assert Author.objects.count() == 3
    assert Genre.objects.count() == 2
    # связи не задвоились
    item = Item.objects.get(source_id="1")
    assert item.authors.count() == 2


@pytest.mark.django_db
def test_import_updates_changed_fields(tmp_path):
    path = tmp_path / "catalog.csv"
    write_csv(path)
    run_import(path)

    changed = [row[:] for row in ROWS]
    changed[1][1] = "Детский сад-3"
    changed[1][4] = "Новая аннотация"
    write_csv(path, changed)
    run_import(path)

    item = Item.objects.get(source_id="2")
    assert item.title == "Детский сад-3"
    assert item.description == "Новая аннотация"
    assert Item.objects.count() == 3


@pytest.mark.django_db
def test_dry_run_writes_nothing(tmp_path):
    path = tmp_path / "catalog.csv"
    write_csv(path)

    output = run_import(path, "--dry-run")

    assert Item.objects.count() == 0
    assert Author.objects.count() == 0
    assert "новых книг: 3" in output


@pytest.mark.django_db
def test_import_rebuilds_links_on_change(tmp_path):
    path = tmp_path / "catalog.csv"
    write_csv(path)
    run_import(path)

    changed = [row[:] for row in ROWS]
    changed[0][2] = "Джиллиан"
    write_csv(path, changed)
    run_import(path)

    item = Item.objects.get(source_id="1")
    assert [a.name for a in item.authors.all()] == ["Джиллиан"]


def test_parse_helpers():
    assert parse_authors("Лим Д.; NikL ; ; Лим Д.") == ["Лим Д.", "NikL"]
    assert parse_genres('["sf_fantasy", "sf_fantasy", "popadanec"]') == [
        "sf_fantasy",
        "popadanec",
    ]
    assert parse_genres("не json") == []
    assert parse_genres("") == []
