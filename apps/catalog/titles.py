"""Распознавание записей-сборников в каталоге.

В каталоге FB2 встречаются записи, которые объединяют несколько книг:
«Фантастика 2026-63. Компиляция. Книги 1-18». Для читателя это издание,
а не конкретное произведение, поэтому из выдачи рекомендаций такие записи
лучше скрывать — рекомендация должна вести к книге, а не к полке.
"""

from __future__ import annotations

COMPILATION_MARKERS = ("компиляция",)


def is_compilation(title: str) -> bool:
    """True, если название помечает сборник-компиляцию."""
    lowered = title.casefold()
    return any(marker in lowered for marker in COMPILATION_MARKERS)


def exclude_compilations(queryset):
    """Убрать из queryset записи-сборники прямо в SQL.

    Тот же признак, что у `is_compilation`, но применённый к запросу: так
    пагинация каталога считает страницы уже без сборников и не теряет книги
    из-за фильтрации в Python.
    """
    for marker in COMPILATION_MARKERS:
        queryset = queryset.exclude(title__iregex=marker)
    return queryset
