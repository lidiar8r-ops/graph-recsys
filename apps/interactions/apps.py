from django.apps import AppConfig


class InteractionsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.interactions"
    verbose_name = "Взаимодействия"

    def ready(self) -> None:
        """Подключить сигналы инвалидации кэша."""
        from apps.interactions import signals  # noqa: F401
