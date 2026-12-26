"""Поиск книг по тексту: название, авторы, жанры.

Поиск должен быть регистронезависимым и для кириллицы. Обычный `icontains`
в SQLite превращается в `LIKE`, который регистрозависим для не-ASCII, поэтому
используется `iregex`: на PostgreSQL это `~*`, на SQLite — REGEXP через
`re.IGNORECASE`. Запрос разбивается на слова — книга должна совпасть по
каждому слову (логика И, как у стандартного поиска DRF).
"""

import re

from django.db.models import Q


def filter_items_by_text(queryset, query: str):
    """Оставить книги, совпадающие с каждым словом запроса."""
    terms = [re.escape(term) for term in query.split() if term]
    if not terms:
        return queryset

    for term in terms:
        queryset = queryset.filter(
            Q(title__iregex=term)
            | Q(authors__name__iregex=term)
            | Q(genres__name__iregex=term)
        ).distinct()
    return queryset
