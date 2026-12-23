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
    list_display = ("title", "authors_list", "year", "created_at")
    list_filter = ("genres", "year")
    search_fields = ("title", "authors__name", "description")
    autocomplete_fields = ("authors",)
    filter_horizontal = ("genres",)
    date_hierarchy = "created_at"

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("authors")

    @admin.display(description="Авторы")
    def authors_list(self, obj: Item) -> str:
        return ", ".join(author.name for author in obj.authors.all())
