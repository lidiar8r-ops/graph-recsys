"""Модели каталога: книги, авторы, жанры.

Каталог — источник узлов-элементов для графа рекомендаций. Поля подобраны так,
чтобы книги можно было импортировать из внешнего каталога (CSV) идемпотентно:
`source_id` хранит идентификатор записи в источнике и защищён частичным
уникальным индексом.
"""

from django.db import models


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

    def __str__(self) -> str:
        return self.name


class Item(models.Model):
    """Книга — элемент, который рекомендуется пользователю."""

    title = models.CharField("Название", max_length=300, db_index=True)
    author = models.ForeignKey(
        Author,
        verbose_name="Автор",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="items",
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
        indexes = [
            models.Index(fields=["author", "title"], name="item_author_title_idx"),
        ]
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
