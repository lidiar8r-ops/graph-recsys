"""Тест команды graph_stats."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.catalog.models import Item
from apps.interactions.models import Interaction

User = get_user_model()


@pytest.mark.django_db
def test_graph_stats_prints_report(capsys):
    reader = User.objects.create_user(username="reader", password="pass-1")
    book = Item.objects.create(title="Пикник на обочине")
    Interaction.objects.create(
        user=reader, item=book, kind=Interaction.Kind.RATING, rating=5
    )

    call_command("graph_stats", limit=3)

    output = capsys.readouterr().out
    assert "Граф:" in output
    assert "Популярные книги" in output
