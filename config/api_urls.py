"""Маршруты REST API проекта — единая точка сборки.

Подключается в корневом `config/urls.py` под префиксом `/api/`:
    /api/items/            — каталог книг (поиск, фильтры)
    /api/authors/          — справочник авторов
    /api/genres/           — справочник жанров
    /api/interactions/     — предпочтения текущего пользователя
    /api/recommendations/  — персональные рекомендации
"""

from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.analytics.views import StatsAPIView
from apps.catalog.views import AuthorViewSet, GenreViewSet, ItemViewSet
from apps.interactions.views import InteractionViewSet
from apps.recommender.views import RecommendationView

router = DefaultRouter()
router.register("items", ItemViewSet, basename="item")
router.register("authors", AuthorViewSet, basename="author")
router.register("genres", GenreViewSet, basename="genre")
router.register("interactions", InteractionViewSet, basename="interaction")

urlpatterns = [
    path("recommendations/", RecommendationView.as_view(), name="recommendations"),
    path("stats/", StatsAPIView.as_view(), name="stats"),
    *router.urls,
]
