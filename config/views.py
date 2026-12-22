"""Служебные представления проекта."""

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse


def health(request):
    """
    Проверка работоспособности: база данных и кэш.

    Используется для healthcheck в docker compose и быстрой диагностики.
    """
    db_ok = True
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # noqa: BLE001 — healthcheck не должен падать
        db_ok = False

    cache_ok = True
    try:
        cache.set("healthcheck", "ok", 5)
        cache_ok = cache.get("healthcheck") == "ok"
    except Exception:  # noqa: BLE001
        cache_ok = False

    status = 200 if db_ok and cache_ok else 503
    return JsonResponse(
        {"status": "ok" if status == 200 else "degraded", "database": db_ok, "cache": cache_ok},
        status=status,
    )
