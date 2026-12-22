"""Взаимодействия пользователей с книгами — рёбра графа предпочтений.

Одно и то же действие (просмотр, «нравится», оценка) фиксируется один раз:
пара (пользователь, книга, вид действия) уникальна. Оценка хранится отдельно
от вида действия, чтобы профиль пользователя можно было взвешивать.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Interaction(models.Model):
    """Одно взаимодействие пользователя с книгой."""

    class Kind(models.TextChoices):
        VIEW = "view", "Просмотр"
        LIKE = "like", "Нравится"
        RATING = "rating", "Оценка"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Пользователь",
        on_delete=models.CASCADE,
        related_name="interactions",
    )
    item = models.ForeignKey(
        "catalog.Item",
        verbose_name="Книга",
        on_delete=models.CASCADE,
        related_name="interactions",
    )
    kind = models.CharField("Тип", max_length=10, choices=Kind.choices, default=Kind.VIEW)
    rating = models.PositiveSmallIntegerField(
        "Оценка",
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Обязательна для типа «Оценка», от 1 до 5",
    )
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        verbose_name = "Взаимодействие"
        verbose_name_plural = "Взаимодействия"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "item", "kind"],
                name="uniq_user_item_kind",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "item"], name="interaction_user_item_idx"),
            models.Index(fields=["item", "kind"], name="interaction_item_kind_idx"),
        ]

    def clean(self) -> None:
        """Для оценки обязательно значение 1–5; для остальных типов оценка не нужна."""
        if self.kind == self.Kind.RATING and self.rating is None:
            raise ValidationError({"rating": "Для типа «Оценка» укажите значение от 1 до 5."})
        if self.kind != self.Kind.RATING and self.rating is not None:
            raise ValidationError({"rating": "Оценка допустима только для типа «Оценка»."})

    def __str__(self) -> str:
        return f"{self.user} -> {self.item} ({self.get_kind_display()})"
