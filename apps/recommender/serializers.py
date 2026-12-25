"""Сериализаторы рекомендаций."""

from rest_framework import serializers

from apps.catalog.serializers import ItemSerializer


class RecommendationSerializer(serializers.Serializer):
    """Одна рекомендация: книга, скор, метод, объяснение и вклад алгоритмов."""

    item = ItemSerializer()
    score = serializers.FloatField()
    method = serializers.CharField()
    explanation = serializers.CharField()
    source_item = ItemSerializer(allow_null=True)
    components = serializers.DictField(child=serializers.FloatField())
