"""Инвалидация кэша рекомендателя при изменении взаимодействий.

Кэш выдачи и построенный граф хранятся под разными ключами. После сохранения
или удаления действия версия кэша выдачи увеличивается, поэтому прежние
ответы перестают находиться по ключу; граф сбрасывается явно, чтобы не
держать в памяти устаревшую структуру до истечения TTL.
"""

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.interactions.models import Interaction
from apps.recommender.graph import invalidate_graph_cache
from apps.recommender.services import bump_recommendation_cache_version


@receiver([post_save, post_delete], sender=Interaction)
def invalidate_recommender_caches(sender, instance, **kwargs) -> None:
    """Сбросить кэши графа и выдачи после сохранения или удаления действия."""
    invalidate_graph_cache()
    bump_recommendation_cache_version()
