"""Экспорт домашнего каталога книг (`_catalog.db`) в CSV для импорта в проект.

Источник — личная база каталога книг (SQLite), скрипт открывает её **только на чтение**
и не изменяет. В выгрузку попадают записи со статусом `unique` (без дублей, вариантов
и отдельных глав), с непустым названием.

Колонки CSV: source_id, title, authors, genres, description, year.
  - authors — имена через `;` (как в источнике),
  - genres — JSON-массив тегов FB2,
  - year — целое число или пусто.

Запуск:
    python scripts/export_catalog.py
    python scripts/export_catalog.py --db C:\\Books\\_catalog.db --out data/catalog.csv
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from pathlib import Path

DEFAULT_DB = Path(r"C:\Books\_catalog.db")
DEFAULT_OUT = Path(__file__).resolve().parent.parent / "data" / "catalog.csv"

COLUMNS = ["source_id", "title", "authors", "genres", "description", "year"]


def read_rows(db_path: Path) -> list[dict[str, str]]:
    """Читает уникальные книги из каталога-источника."""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        cur = con.execute(
            """
            SELECT id, title, authors, genres, annotation, year
            FROM books
            WHERE state = 'unique'
              AND COALESCE(hidden, 0) = 0
              AND TRIM(COALESCE(title, '')) <> ''
            ORDER BY id
            """
        )
        rows = []
        for book_id, title, authors, genres, annotation, year in cur:
            year_digits = (year or "").strip()
            rows.append(
                {
                    "source_id": str(book_id),
                    "title": title.strip(),
                    "authors": (authors or "").strip(),
                    "genres": genres or "[]",
                    "description": (annotation or "").strip(),
                    "year": year_digits if year_digits.isdigit() else "",
                }
            )
        return rows
    finally:
        con.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Экспорт каталога книг в CSV")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="путь к _catalog.db")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="путь к CSV")
    args = parser.parse_args()

    if not args.db.exists():
        print(f"Каталог не найден: {args.db}", file=sys.stderr)
        return 1

    rows = read_rows(args.db)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    with_annotation = sum(1 for row in rows if len(row["description"]) > 100)
    with_authors = sum(1 for row in rows if row["authors"])
    size_mb = args.out.stat().st_size / 1024 / 1024
    print(f"Выгружено книг: {len(rows)} -> {args.out} ({size_mb:.1f} МБ)")
    print(f"  с автором: {with_authors}, с аннотацией >100 симв.: {with_annotation}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
