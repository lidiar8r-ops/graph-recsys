"""Оценка методов рекомендаций: leave-one-out, hit@k, MRR.

    python manage.py evaluate --users 100 --k 10 --seed 42

Сравниваются случайная выдача, популярность, kNN, PageRank и гибрид.
"""

from django.core.management.base import BaseCommand, CommandError

from apps.recommender.evaluation import METHODS, evaluate_methods


class Command(BaseCommand):
    help = "Оценить методы рекомендаций (leave-one-out, hit@k, MRR)"

    def add_arguments(self, parser):
        parser.add_argument("--users", type=int, default=100, help="Сколько читателей оценить")
        parser.add_argument("--k", type=int, default=10, help="Длина выдачи")
        parser.add_argument("--seed", type=int, default=42, help="Seed для случайного baseline")

    def handle(self, *args, **options):
        results = evaluate_methods(
            max_users=options["users"], k=options["k"], seed=options["seed"]
        )
        if not results:
            raise CommandError("Недостаточно данных — выполните seed_demo.")

        header = f"{'Метод':<12}{'hit@5':>8}{'hit@10':>9}{'MRR':>8}{'Оценено':>9}"
        self.stdout.write(header)
        for name in METHODS:
            row = results[name]
            self.stdout.write(
                f"{name:<12}{row['hit@5']:>8.2f}{row['hit@10']:>9.2f}"
                f"{row['mrr']:>8.3f}{row['evaluated']:>9}"
            )
