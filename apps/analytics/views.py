"""Страница статистики и JSON-API аналитики."""

from django.shortcuts import render
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analytics import services


class StatsAPIView(APIView):
    """Публичная JSON-статистика: те же данные, что на странице `/stats/`."""

    def get(self, request):
        return Response(
            {
                "overview": services.overview(),
                "recommendation_coverage": services.recommendation_coverage(),
                "popular": services.popular_titles(limit=10),
                "genres": services.genre_distribution(limit=10),
                "interactions": services.interaction_breakdown(),
                "ratings": services.rating_distribution(),
            }
        )


def stats(request):
    """Публичная страница статистики каталога и рекомендаций."""
    popular = services.popular_titles(limit=10)
    genres = services.genre_distribution(limit=10)
    kinds = services.interaction_breakdown()
    ratings = services.rating_distribution()

    context = {
        "overview": services.overview(),
        "recommendation_coverage": services.recommendation_coverage(),
        "popular": popular,
        "popular_data": {
            "labels": [row["title"] for row in popular],
            "values": [row["score"] for row in popular],
        },
        "genres_data": {
            "labels": [row["name"] for row in genres],
            "values": [row["items"] for row in genres],
        },
        "kinds_data": {
            "labels": [row["label"] for row in kinds],
            "values": [row["count"] for row in kinds],
        },
        "ratings_data": {
            "labels": [str(row["rating"]) for row in ratings],
            "values": [row["count"] for row in ratings],
        },
    }
    return render(request, "analytics/stats.html", context)
