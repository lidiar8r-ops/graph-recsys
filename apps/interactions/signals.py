"""Инвалидация кэша рекомендателя при изменении взаимодействий.

Кэш рекомендаций ключуется сигнатурой взаимодействий и обновляется сам, но
построенный граф хранится отдельным ключом — его сбрасываем явно, чтобы после
нового действия не держать в памяти устаревшую структуру до истечения TTL.
"""

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.interactions.models import Interaction
from apps.recommender.graph import invalidate_graph_cache


@receiver([post_save, post_delete], sender=Interaction)
def invalidate_recommender_caches(sender, instance, **kwargs) -> None:
    """Сбросить кэш графа после сохранения или удаления взаимодействия."""
    invalidate_graph_cache()
