"""Тест команды замера кэша."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.catalog.models import Item
from apps.interactions.models import Interaction

User = get_user_model()


@pytest.mark.django_db
def test_benchmark_command_runs(capsys):
    reader = User.objects.create_user(username="reader", password="pass-1")
    book = Item.objects.create(title="Пикник на обочине")
    Interaction.objects.create(
        user=reader, item=book, kind=Interaction.Kind.RATING, rating=4
    )

    call_command("benchmark_cache", users=1, limit=5)

    output = capsys.readouterr().out
    assert "Ускорение" in output
    assert "Кэш: повтор" in output
