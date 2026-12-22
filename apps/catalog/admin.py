"""Админка каталога: авторы, жанры, книги."""

from django.contrib import admin

from apps.catalog.models import Author, Genre, Item


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "year", "created_at")
    list_filter = ("genres", "year")
    search_fields = ("title", "author__name", "description")
    autocomplete_fields = ("author",)
    filter_horizontal = ("genres",)
    date_hierarchy = "created_at"
