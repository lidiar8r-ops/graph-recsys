"""Тест команды demo_showcase."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.catalog.models import Genre, Item
from apps.interactions.models import Interaction

User = get_user_model()


@pytest.mark.django_db
def test_demo_showcase_prints_contrasting_readers(capsys):
    fantasy = Genre.objects.create(name="Фэнтези")
    detective = Genre.objects.create(name="Детектив")
    fantasy_book = Item.objects.create(title="Книга фэнтези")
    fantasy_book.genres.add(fantasy)
    detective_book = Item.objects.create(title="Книга детектива")
    detective_book.genres.add(detective)

    alice = User.objects.create_user(username="demo_0001", password="pass-1")
    boris = User.objects.create_user(username="demo_0002", password="pass-2")
    Interaction.objects.create(
        user=alice, item=fantasy_book, kind=Interaction.Kind.RATING, rating=5
    )
    Interaction.objects.create(
        user=boris, item=detective_book, kind=Interaction.Kind.RATING, rating=5
    )

    call_command("demo_showcase", users=2, limit=2)

    output = capsys.readouterr().out
    assert "demo_0001" in output
    assert "demo_0002" in output
    assert "Фэнтези" in output
    assert "Детектив" in output
