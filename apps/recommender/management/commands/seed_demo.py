"""Создание синтетических читателей с предпочтениями по жанрам.

Нужно для демонстрации: коллаборативная фильтрация и kNN бессмысленны на
пустом графе, а реальных пользователей в каталоге почти нет. Генератор создаёт
профили со скрытыми вкусами (любимые жанры), небольшим шумом и фиксированным
seed — повторный запуск воспроизводит те же данные.

    python manage.py seed_demo --users 300
    python manage.py seed_demo --users 300 --reset   # пересоздать

Скрытые вкусы не попадают в базу: сохраняются только взаимодействия, как в
реальном сервисе. Поэтому алгоритм не может «подсмотреть» правила генерации.
"""

from __future__ import annotations

import random

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalog.models import Item
from apps.interactions.models import Interaction

User = get_user_model()

NOISE_SHARE = 0.15
KIND_WEIGHTS = [60, 25, 15]  # rating, like, view
RATING_CHOICES = [5, 4, 3, 2, 1]
RATING_WEIGHTS = [30, 30, 25, 10, 5]


class Command(BaseCommand):
    help = "Создать синтетических пользователей с предпочтениями по жанрам"

    def add_arguments(self, parser):
        parser.add_argument("--users", type=int, default=300, help="Сколько пользователей создать")
        parser.add_argument("--seed", type=int, default=42, help="Seed генератора — повторяемость")
        parser.add_argument("--min-interactions", type=int, default=5)
        parser.add_argument("--max-interactions", type=int, default=20)
        parser.add_argument("--prefix", default="demo_", help="Префикс имён пользователей")
        parser.add_argument("--password", default="demo-pass-12345")
        parser.add_argument(
            "--reset", action="store_true", help="Удалить пользователей с этим префиксом"
        )

    def handle(self, *args, **options):
        users_count = options["users"]
        if users_count <= 0:
            raise CommandError("--users должен быть положительным.")

        min_count = options["min_interactions"]
        max_count = options["max_interactions"]
        if min_count <= 0 or max_count < min_count:
            raise CommandError("Проверьте --min-interactions и --max-interactions.")

        prefix = options["prefix"]
        if User.objects.filter(username__startswith=prefix).exists() and not options["reset"]:
            raise CommandError(
                f"Пользователи с префиксом {prefix!r} уже есть. "
                "Добавьте --reset, чтобы пересоздать их."
            )

        all_items = list(Item.objects.values_list("id", flat=True))
        if not all_items:
            raise CommandError("Каталог пуст — сначала выполните import_catalog.")

        genre_items = self._genre_items()
        genre_ids = sorted(genre_items)
        if not genre_ids:
            self.stdout.write(self.style.WARNING("У книг нет жанров — профили будут случайными."))

        if options["reset"]:
            removed, _ = User.objects.filter(username__startswith=prefix).delete()
            self.stdout.write(f"Удалено записей: {removed}")

        rng = random.Random(options["seed"])
        with transaction.atomic():
            hashed_password = make_password(options["password"])
            User.objects.bulk_create(
                [
                    User(username=f"{prefix}{index:04d}", password=hashed_password)
                    for index in range(1, users_count + 1)
                ],
                batch_size=500,
            )
            users_by_name = {
                user.username: user
                for user in User.objects.filter(username__startswith=prefix)
            }

            interactions: list[Interaction] = []
            for index in range(1, users_count + 1):
                user = users_by_name[f"{prefix}{index:04d}"]
                liked_genres = (
                    rng.sample(genre_ids, k=min(len(genre_ids), rng.randint(2, 4)))
                    if genre_ids
                    else []
                )
                used: set[tuple[int, str]] = set()
                target = rng.randint(min_count, max_count)
                attempts = 0
                # Повторы пары «книга — вид действия» отбрасываются, поэтому
                # делаем запас попыток: иначе маленькие любимые жанры дают
                # заметно меньше действий, чем запрошено.
                while len(used) < target and attempts < target * 10:
                    attempts += 1
                    item_id = self._sample_item(rng, liked_genres, genre_items, all_items)
                    kind = rng.choices(
                        [
                            Interaction.Kind.RATING,
                            Interaction.Kind.LIKE,
                            Interaction.Kind.VIEW,
                        ],
                        weights=KIND_WEIGHTS,
                    )[0]
                    rating = (
                        rng.choices(RATING_CHOICES, weights=RATING_WEIGHTS)[0]
                        if kind == Interaction.Kind.RATING
                        else None
                    )
                    key = (item_id, kind)
                    if key in used:
                        continue
                    used.add(key)
                    interactions.append(
                        Interaction(user=user, item_id=item_id, kind=kind, rating=rating)
                    )

            Interaction.objects.bulk_create(interactions, batch_size=500)

        self.stdout.write(
            self.style.SUCCESS(
                f"Создано пользователей: {users_count}, взаимодействий: {len(interactions)}"
            )
        )
        self.stdout.write(
            f"Пример входа: {prefix}0001 / {options['password']}"
        )

    @staticmethod
    def _genre_items() -> dict[int, list[int]]:
        """Книги по жанрам: ``genre_id -> [item_id, ...]``."""
        mapping: dict[int, list[int]] = {}
        rows = Item.genres.through.objects.order_by("genre_id", "item_id").values_list(
            "item_id", "genre_id"
        )
        for item_id, genre_id in rows:
            mapping.setdefault(genre_id, []).append(item_id)
        return mapping

    @staticmethod
    def _sample_item(rng, liked_genres, genre_items, all_items) -> int:
        """Выбрать книгу: из любимого жанра, либо случайную (шум)."""
        if not liked_genres or rng.random() < NOISE_SHARE:
            return rng.choice(all_items)
        candidates = genre_items.get(rng.choice(liked_genres))
        if not candidates:
            return rng.choice(all_items)
        return rng.choice(candidates)
