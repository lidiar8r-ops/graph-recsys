"""Общие фикстуры тестов рекомендателя."""

import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def clear_recommender_cache():
    """Кэш графа переживает тесты — чистим до и после каждого."""
    cache.clear()
    yield
    cache.clear()
