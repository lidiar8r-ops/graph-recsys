"""Админка взаимодействий пользователей с книгами."""

from django.contrib import admin

from apps.interactions.models import Interaction


@admin.register(Interaction)
class InteractionAdmin(admin.ModelAdmin):
    list_display = ("user", "item", "kind", "rating", "created_at")
    list_filter = ("kind", "rating")
    search_fields = ("user__username", "item__title")
    autocomplete_fields = ("item",)
    raw_id_fields = ("user",)
    date_hierarchy = "created_at"
