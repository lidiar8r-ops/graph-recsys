"""Подобрать контрастных демо-читателей и показать их рекомендации.

    python manage.py demo_showcase --users 3 --limit 5

Команда выбирает читателей с разными доминирующими жанрами — удобно для
демонстрации персонализации: у каждого своя выдача и свои объяснения.
"""

from __future__ import annotations

from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

from apps.catalog.genres import display_genre
from apps.interactions.models import Interaction
from apps.recommender.services import recommendations_for_user


class Command(BaseCommand):
    help = "Показать демо-читателей с разными вкусами и их рекомендации"

    def add_arguments(self, parser):
        parser.add_argument("--users", type=int, default=3, help="Сколько читателей показать")
        parser.add_argument("--limit", type=int, default=5, help="Сколько рекомендаций на читателя")

    def handle(self, *args, **options):
        showcase = self._pick_users(options["users"])
        if not showcase:
            raise CommandError("Недостаточно данных — выполните seed_demo.")

        for user, genre in showcase:
            self.stdout.write(
                self.style.MIGRATE_HEADING(f"\n{user.username} — любимый жанр: {genre}")
            )
            for row in recommendations_for_user(user, limit=options["limit"]):
                self.stdout.write(
                    f"  • {row['item'].title} — {row['explanation']} "
                    f"(скор {row['score']:.3f})"
                )

    @staticmethod
    def _pick_users(count: int):
        positives = (
            Interaction.objects.filter(
                Q(kind=Interaction.Kind.LIKE)
                | Q(kind=Interaction.Kind.RATING, rating__gte=4)
            )
            .select_related("user", "item")
            .prefetch_related("item__genres")
        )

        counters: dict[int, Counter] = {}
        users = {}
        for interaction in positives:
            counter = counters.setdefault(interaction.user_id, Counter())
            for genre in interaction.item.genres.all():
                counter[display_genre(genre.name)] += 1
            users[interaction.user_id] = interaction.user

        picked = []
        used_genres: set[str] = set()
        for user_id in sorted(counters):
            counter = counters[user_id]
            if not counter:
                continue
            genre = counter.most_common(1)[0][0]
            if genre in used_genres:
                continue
            used_genres.add(genre)
            picked.append((users[user_id], genre))
            if len(picked) >= count:
                break
        return picked
