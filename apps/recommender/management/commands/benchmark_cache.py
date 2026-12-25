"""Замер времени выдачи рекомендаций: без кэша и с кэшем.

    python manage.py benchmark_cache --users 10 --limit 10 --method hybrid

Граф предпочтений прогревается заранее, поэтому замеряется именно вычисление
рекомендаций, а не построение графа. Первый запрос с кэшем считает и
записывает результат, повторный — читает его.
"""

from __future__ import annotations

import statistics
import time

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management.base import BaseCommand, CommandError

from apps.recommender.graph import get_graph
from apps.recommender.services import recommendations_for_user

User = get_user_model()


class Command(BaseCommand):
    help = "Сравнить время выдачи рекомендаций без кэша и с кэшем"

    def add_arguments(self, parser):
        parser.add_argument("--users", type=int, default=10, help="Сколько пользователей замерить")
        parser.add_argument("--limit", type=int, default=10)
        parser.add_argument("--method", default="hybrid")

    def handle(self, *args, **options):
        users = list(User.objects.filter(is_active=True).order_by("id")[: options["users"]])
        if not users:
            raise CommandError("Нет пользователей — выполните seed_demo.")

        cache.clear()
        get_graph()  # прогреть граф: замеряем только рекомендации

        no_cache: list[float] = []
        cold_cache: list[float] = []
        warm_cache: list[float] = []

        for user in users:
            start = time.perf_counter()
            recommendations_for_user(
                user, limit=options["limit"], method=options["method"], use_cache=False
            )
            no_cache.append(time.perf_counter() - start)

            start = time.perf_counter()
            recommendations_for_user(user, limit=options["limit"], method=options["method"])
            cold_cache.append(time.perf_counter() - start)

            start = time.perf_counter()
            recommendations_for_user(user, limit=options["limit"], method=options["method"])
            warm_cache.append(time.perf_counter() - start)

        self.stdout.write(
            f"Пользователей: {len(users)}, метод: {options['method']}, "
            f"limit: {options['limit']}"
        )
        self._report("Без кэша", no_cache)
        self._report("Кэш: первый запрос", cold_cache)
        self._report("Кэш: повтор", warm_cache)

        warm_mean = statistics.mean(warm_cache)
        speedup = statistics.mean(no_cache) / warm_mean if warm_mean > 0 else 0.0
        self.stdout.write(self.style.SUCCESS(f"Ускорение на повторе: {speedup:.1f}x"))

    def _report(self, label: str, values: list[float]) -> None:
        mean_ms = statistics.mean(values) * 1000
        median_ms = statistics.median(values) * 1000
        self.stdout.write(f"{label}: среднее {mean_ms:.1f} мс, медиана {median_ms:.1f} мс")
