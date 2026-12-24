"""REST API взаимодействий: пользователь видит и меняет только свои предпочтения.

- `GET /api/interactions/` — список своих предпочтений (фильтры: `kind`, `item`,
  `rating_min`; сортировка `?ordering=-created_at|rating`);
- `POST /api/interactions/` — добавить предпочтение (`item`, `kind`, `rating`);
- `GET/PATCH/DELETE /api/interactions/{id}/` — карточка, изменение, удаление.

Анонимным пользователям доступ закрыт: записи «только свои» обеспечиваются
фильтром `get_queryset` по текущему пользователю.
"""

from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.interactions.filters import InteractionFilter
from apps.interactions.models import Interaction
from apps.interactions.serializers import InteractionSerializer


class InteractionViewSet(viewsets.ModelViewSet):
    """Предпочтения текущего пользователя."""

    serializer_class = InteractionSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = InteractionFilter
    ordering_fields = ["created_at", "rating"]
    ordering = ["-created_at"]

    def get_queryset(self):
        """Только свои взаимодействия: чужие записи не видны даже по прямому id."""
        return (
            Interaction.objects.filter(user=self.request.user)
            .select_related("item")
            .all()
        )
