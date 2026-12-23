"""Импорт каталога книг из CSV.

Команда идемпотентная: повторный запуск на том же файле не создаёт дублей — книги
сопоставляются по `source_id`, а связи «книга — авторы/жанры» пересобираются заново.
Данные пишутся bulk-операциями в одной транзакции.

Формат CSV (заголовок обязателен):
    source_id, title, authors, genres, description, year
  - authors — имена через `;`,
  - genres — JSON-массив строк, например ["sf_fantasy", "popadanec"],
  - year — целое число или пусто.

Запуск:
    python manage.py import_catalog
    python manage.py import_catalog --csv data/catalog.csv
    python manage.py import_catalog --dry-run
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalog.models import Author, Genre, Item

DEFAULT_CSV = Path(settings.BASE_DIR) / "data" / "catalog.csv"
BATCH_SIZE = 1000


@dataclass
class CatalogRow:
    """Нормализованная строка CSV."""

    source_id: str
    title: str
    authors: list[str] = field(default_factory=list)
    genres: list[str] = field(default_factory=list)
    description: str = ""
    year: int | None = None


def parse_authors(raw: str) -> list[str]:
    """Имена авторов через `;`, без пустых и без повторов (порядок сохраняется)."""
    names: list[str] = []
    for part in raw.split(";"):
        name = part.strip()
        if name and name not in names:
            names.append(name)
    return names


def parse_genres(raw: str) -> list[str]:
    """JSON-массив жанров; битую строку считаем пустым списком."""
    try:
        data = json.loads(raw) if raw else []
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    genres: list[str] = []
    for value in data:
        name = str(value).strip()
        if name and name not in genres:
            genres.append(name)
    return genres


def read_csv(path: Path) -> tuple[list[CatalogRow], list[str]]:
    """Читает CSV; возвращает строки и замечания по пропущенным/повторным записям."""
    rows: list[CatalogRow] = []
    notes: list[str] = []
    seen: set[str] = set()
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = {"source_id", "title", "authors", "genres", "description", "year"} - set(
            reader.fieldnames or []
        )
        if missing:
            raise CommandError(f"В CSV нет колонок: {', '.join(sorted(missing))}")
        for line_no, raw in enumerate(reader, start=2):
            source_id = (raw.get("source_id") or "").strip()
            title = (raw.get("title") or "").strip()
            if not source_id or not title:
                notes.append(f"строка {line_no}: пропущена (нет source_id или title)")
                continue
            if source_id in seen:
                notes.append(f"строка {line_no}: повтор source_id={source_id}, взята последняя")
            seen.add(source_id)
            rows.append(
                CatalogRow(
                    source_id=source_id,
                    title=title,
                    authors=parse_authors(raw.get("authors") or ""),
                    genres=parse_genres(raw.get("genres") or ""),
                    description=(raw.get("description") or "").strip(),
                    year=int(raw["year"]) if (raw.get("year") or "").strip().isdigit() else None,
                )
            )
    return rows, notes


class Command(BaseCommand):
    help = "Импорт каталога книг из CSV (идемпотентный upsert по source_id)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--csv",
            type=Path,
            default=DEFAULT_CSV,
            help=f"путь к CSV (по умолчанию {DEFAULT_CSV})",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="только показать, что будет сделано, ничего не записывая",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        csv_path: Path = options["csv"]
        dry_run: bool = options["dry_run"]
        if not csv_path.exists():
            raise CommandError(f"Файл не найден: {csv_path}")

        rows, notes = read_csv(csv_path)
        for note in notes:
            self.stdout.write(self.style.WARNING(note))
        if not rows:
            raise CommandError("В CSV нет пригодных строк")

        source_ids = [r.source_id for r in rows]
        existing = {
            item.source_id: item for item in Item.objects.filter(source_id__in=source_ids)
        }
        to_create = [r for r in rows if r.source_id not in existing]

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"[dry-run] строк в CSV: {len(rows)}; новых книг: {len(to_create)}; "
                    f"обновится: {len(rows) - len(to_create)}. Ничего не записано."
                )
            )
            return

        with transaction.atomic():
            author_map = self._ensure_names(Author, {n for r in rows for n in r.authors}, "name")
            genre_map = self._ensure_names(Genre, {g for r in rows for g in r.genres}, "name")

            created, updated = self._upsert_items(rows, existing, to_create)
            item_map = {
                item.source_id: item for item in Item.objects.filter(source_id__in=source_ids)
            }
            self._rebuild_links(rows, item_map, author_map, genre_map)

        self.stdout.write(
            self.style.SUCCESS(
                f"Импорт завершён: создано книг {created}, обновлено {updated}, "
                f"всего в БД {Item.objects.count()}. "
                f"Авторов {Author.objects.count()}, жанров {Genre.objects.count()}."
            )
        )

    def _ensure_names(self, model, names: set[str], field_name: str) -> dict[str, Any]:
        """Создаёт отсутствующие справочные записи и возвращает карту имя -> объект."""
        if not names:
            return {}
        existing = model.objects.filter(**{f"{field_name}__in": names})
        result = {getattr(obj, field_name): obj for obj in existing}
        missing = sorted(names - result.keys())
        if missing:
            model.objects.bulk_create(
                [model(**{field_name: name}) for name in missing], ignore_conflicts=True
            )
            for obj in model.objects.filter(**{f"{field_name}__in": missing}):
                result[getattr(obj, field_name)] = obj
        return result

    def _upsert_items(
        self,
        rows: list[CatalogRow],
        existing: dict[str, Item],
        to_create: list[CatalogRow],
    ) -> tuple[int, int]:
        """Создаёт новые книги и обновляет изменившиеся поля у существующих."""
        new_items = [
            Item(
                source_id=row.source_id,
                title=row.title,
                description=row.description,
                year=row.year,
            )
            for row in to_create
        ]
        if new_items:
            Item.objects.bulk_create(new_items, batch_size=BATCH_SIZE)

        changed: list[Item] = []
        for row in rows:
            item = existing.get(row.source_id)
            if item is None:
                continue
            if (item.title, item.description, item.year) != (
                row.title,
                row.description,
                row.year,
            ):
                item.title = row.title
                item.description = row.description
                item.year = row.year
                changed.append(item)
        if changed:
            Item.objects.bulk_update(
                changed, ["title", "description", "year"], batch_size=BATCH_SIZE
            )
        return len(new_items), len(changed)

    def _rebuild_links(
        self,
        rows: list[CatalogRow],
        item_map: dict[str, Item],
        author_map: dict[str, Author],
        genre_map: dict[str, Genre],
    ) -> None:
        """Пересобирает связи книг с авторами и жанрами (идемпотентно)."""
        item_ids = [item_map[r.source_id].id for r in rows if r.source_id in item_map]
        author_through = Item.authors.through
        genre_through = Item.genres.through
        for start in range(0, len(item_ids), BATCH_SIZE):
            chunk = item_ids[start : start + BATCH_SIZE]
            author_through.objects.filter(item_id__in=chunk).delete()
            genre_through.objects.filter(item_id__in=chunk).delete()

        author_links = [
            author_through(
                item_id=item_map[r.source_id].id, author_id=author_map[name].id
            )
            for r in rows
            if r.source_id in item_map
            for name in r.authors
        ]
        genre_links = [
            genre_through(item_id=item_map[r.source_id].id, genre_id=genre_map[name].id)
            for r in rows
            if r.source_id in item_map
            for name in r.genres
        ]
        author_through.objects.bulk_create(author_links, batch_size=BATCH_SIZE)
        genre_through.objects.bulk_create(genre_links, batch_size=BATCH_SIZE)
