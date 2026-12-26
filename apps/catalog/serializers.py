"""Сериализаторы каталога для REST API.

Карточка книги отдаётся вместе с авторами и жанрами, чтобы клиенту (UI, граф
рекомендаций) хватало одного запроса без дополнительных обращений к справочникам.
Справочники содержат `items_count` — сколько книг связано с автором или жанром,
это подсказка для фильтров интерфейса.
"""

from rest_framework import serializers

from apps.catalog.models import Author, Genre, Item


class AuthorSerializer(serializers.ModelSerializer):
    """Автор: id, имя и число связанных книг."""

    items_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Author
        fields = ["id", "name", "items_count"]


class GenreSerializer(serializers.ModelSerializer):
    """Жанр: код FB2, русское название и число связанных книг."""

    items_count = serializers.IntegerField(read_only=True)
    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = Genre
        fields = ["id", "name", "display_name", "items_count"]


class AuthorRef(serializers.ModelSerializer):
    """Короткая ссылка на автора для карточки книги (без счётчика книг)."""

    class Meta:
        model = Author
        fields = ["id", "name"]


class GenreRef(serializers.ModelSerializer):
    """Короткая ссылка на жанр для карточки книги: код и русское название."""

    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = Genre
        fields = ["id", "name", "display_name"]


class ItemSerializer(serializers.ModelSerializer):
    """Карточка книги с вложенными авторами и жанрами."""

    authors = AuthorRef(many=True, read_only=True)
    genres = GenreRef(many=True, read_only=True)

    class Meta:
        model = Item
        fields = ["id", "title", "authors", "genres", "description", "year"]
