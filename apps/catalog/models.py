"""Модели каталога: книги, авторы, жанры.

Каталог — источник узлов-элементов для графа рекомендаций. Поля подобраны так,
чтобы книги можно было импортировать из внешнего каталога (CSV) идемпотентно:
`source_id` хранит идентификатор записи в источнике и защищён частичным
уникальным индексом.
"""

from django.db import models

from apps.catalog.genres import display_genre


class Author(models.Model):
    """Автор книги."""

    name = models.CharField("ФИО", max_length=200, unique=True, db_index=True)

    class Meta:
        verbose_name = "Автор"
        verbose_name_plural = "Авторы"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Genre(models.Model):
    """Жанр (или тег) книги."""

    name = models.CharField("Название", max_length=100, unique=True, db_index=True)

    class Meta:
        verbose_name = "Жанр"
        verbose_name_plural = "Жанры"
        ordering = ["name"]

    @property
    def display_name(self) -> str:
        """Русское название для интерфейса; код остаётся в `name`."""
        return display_genre(self.name)

    def __str__(self) -> str:
        return self.name


class Item(models.Model):
    """Книга — элемент, который рекомендуется пользователю."""

    title = models.CharField("Название", max_length=300, db_index=True)
    authors = models.ManyToManyField(
        Author,
        verbose_name="Авторы",
        blank=True,
        related_name="items",
        help_text="У книги может быть несколько авторов (соавторы, сборники)",
    )
    genres = models.ManyToManyField(Genre, verbose_name="Жанры", blank=True, related_name="items")
    description = models.TextField("Аннотация", blank=True)
    year = models.PositiveIntegerField("Год", null=True, blank=True)
    source_id = models.CharField(
        "ID в источнике",
        max_length=64,
        blank=True,
        db_index=True,
        help_text="Идентификатор книги в исходном каталоге — нужен для идемпотентного импорта",
    )
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        verbose_name = "Книга"
        verbose_name_plural = "Книги"
        ordering = ["title"]
        constraints = [
            # Пустые source_id не участвуют в проверке уникальности
            models.UniqueConstraint(
                fields=["source_id"],
                condition=~models.Q(source_id=""),
                name="uniq_item_source_id",
            ),
        ]

    def __str__(self) -> str:
        return self.title

    @property
    def cover_hue(self) -> int:
        """Стабильный оттенок обложки-шаблона (0–359), зависит только от id.

        Палитра задаётся в CSS; книга без файла обложки получает свой цвет,
        который не меняется между запросами и процессами.
        """
        return ((self.id or 0) * 47) % 360
