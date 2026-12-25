"""REST API рекомендаций.

`GET /api/recommendations/` — персональная выдача для текущего пользователя.

Параметры:
- ``limit`` — сколько рекомендаций вернуть (1–50, по умолчанию 10);
- ``method`` — ``hybrid`` (по умолчанию), ``knn``, ``pagerank`` или ``popular``.

Для пользователя без взаимодействий (или при ``method=popular``) выдаются
самые популярные книги, которых он ещё не касался. У каждой рекомендации есть
объяснение: «похоже на такую-то книгу» или жанр, совпадающий с интересами.
"""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.recommender.serializers import RecommendationSerializer
from apps.recommender.services import VALID_METHODS, recommendations_for_user


class RecommendationView(APIView):
    """Персональные рекомендации текущего пользователя."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            limit = int(request.query_params.get("limit", 10))
        except (TypeError, ValueError):
            return Response(
                {"detail": "Параметр limit должен быть целым числом."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not 1 <= limit <= 50:
            return Response(
                {"detail": "limit должен быть от 1 до 50."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        method = request.query_params.get("method", "hybrid")
        if method not in VALID_METHODS:
            return Response(
                {
                    "detail": "Неизвестный метод. Допустимо: "
                    f"{', '.join(sorted(VALID_METHODS))}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        results = recommendations_for_user(request.user, limit=limit, method=method)
        payload = RecommendationSerializer(results, many=True).data
        return Response({"count": len(payload), "results": payload})
