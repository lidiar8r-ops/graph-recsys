"""Сериализатор взаимодействий — предпочтений пользователя.

Владелец записи берётся из запроса (`HiddenField` + `CurrentUserDefault`),
клиент не может записать предпочтение от чужого имени. Правила согласованы
с `Interaction.clean()`: оценка 1–5 обязательна и допустима только для типа
«Оценка»; пара (пользователь, книга, вид действия) уникальна.
"""

from rest_framework import serializers

from apps.interactions.models import Interaction


class InteractionSerializer(serializers.ModelSerializer):
    """Одно предпочтение: книга, вид действия, оценка."""

    user = serializers.HiddenField(default=serializers.CurrentUserDefault())
    item_title = serializers.CharField(source="item.title", read_only=True)

    class Meta:
        model = Interaction
        fields = ["id", "user", "item", "item_title", "kind", "rating", "created_at"]
        read_only_fields = ["created_at"]
        validators = [
            serializers.UniqueTogetherValidator(
                queryset=Interaction.objects.all(),
                fields=["user", "item", "kind"],
                message="Это действие для книги уже зафиксировано — измените его.",
            )
        ]

    def validate(self, attrs):
        """Для оценки нужен балл 1–5; для просмотра и лайка балл не указывается.

        Проверяется итоговое состояние записи, а не только переданные поля:
        PATCH со сменой вида действия на «просмотр» без ``rating: null``
        оставил бы у просмотра прежнюю оценку.
        """
        kind = attrs.get("kind", getattr(self.instance, "kind", Interaction.Kind.VIEW))
        rating = attrs.get("rating", getattr(self.instance, "rating", None))
        if kind == Interaction.Kind.RATING:
            if rating is None:
                raise serializers.ValidationError(
                    {"rating": "Для типа «Оценка» укажите значение от 1 до 5."}
                )
        elif rating is not None:
            raise serializers.ValidationError(
                {
                    "rating": "Оценка допустима только для типа «Оценка»; "
                    "чтобы сменить тип на просмотр или лайк, отправьте rating: null."
                }
            )
        return attrs
