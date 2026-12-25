"""Проверка графа предпочтений на текущих данных.

Печатает размер графа, топ популярных книг и самые частые совместные пары.
Удобно для ручной проверки после импорта каталога и синтетических данных:

    python manage.py graph_stats
    python manage.py graph_stats --limit 10
"""

from django.core.management.base import BaseCommand

from apps.recommender.cooccurrence import top_pairs
from apps.recommender.graph import get_graph
from apps.recommender.popularity import top_popular


class Command(BaseCommand):
    help = "Показать размер графа, топ популярных книг и совместные пары"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=5, help="Сколько строк показывать")

    def handle(self, *args, **options):
        limit = options["limit"]
        graph = get_graph()
        self.stdout.write(
            f"Граф: узлов — {graph.number_of_nodes()}, рёбер — {graph.number_of_edges()}"
        )

        self.stdout.write("\nПопулярные книги:")
        for place, row in enumerate(top_popular(limit=limit), start=1):
            self.stdout.write(
                f"{place}. item={row['item_id']} score={row['score']} "
                f"взаимодействий={row['interactions']}"
            )

        self.stdout.write("\nСовместные пары:")
        for place, row in enumerate(top_pairs(limit=limit), start=1):
            self.stdout.write(
                f"{place}. {row['item_a']} + {row['item_b']} — {row['score']}"
            )
