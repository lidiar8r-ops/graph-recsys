"""Маршруты REST API каталога.

Подключаются в корневом `config/urls.py` под префиксом `/api/`:
    /api/items/     — список и карточка книги
    /api/authors/   — справочник авторов
    /api/genres/    — справочник жанров
"""

from rest_framework.routers import DefaultRouter

from apps.catalog.views import AuthorViewSet, GenreViewSet, ItemViewSet

router = DefaultRouter()
router.register("items", ItemViewSet, basename="item")
router.register("authors", AuthorViewSet, basename="author")
router.register("genres", GenreViewSet, basename="genre")

urlpatterns = router.urls
