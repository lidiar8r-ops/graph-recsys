"""Тесты генератора синтетических читателей."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.catalog.models import Genre, Item
from apps.interactions.models import Interaction

User = get_user_model()


@pytest.fixture
def catalog(db):
    genre = Genre.objects.create(name="Фантастика")
    for number in range(10):
        item = Item.objects.create(title=f"Книга {number}")
        item.genres.add(genre)
    return genre


def snapshot():
    return list(
        Interaction.objects.order_by("user__username", "item_id", "kind").values_list(
            "user__username", "item_id", "kind", "rating"
        )
    )


@pytest.mark.django_db
def test_seed_demo_creates_users_and_interactions(catalog):
    call_command(
        "seed_demo",
        users=3,
        seed=7,
        min_interactions=3,
        max_interactions=5,
    )

    assert User.objects.filter(username__startswith="demo_").count() == 3
    assert Interaction.objects.count() >= 9
    assert not Interaction.objects.filter(
        kind=Interaction.Kind.RATING, rating__isnull=True
    ).exists()
    assert not Interaction.objects.exclude(kind=Interaction.Kind.RATING).filter(
        rating__isnull=False
    ).exists()


@pytest.mark.django_db
def test_seed_demo_reaches_requested_interactions(catalog):
    """Повторы пар «книга — вид действия» добираются, а не теряются."""
    call_command("seed_demo", users=1, seed=5, min_interactions=20, max_interactions=20)

    assert Interaction.objects.count() == 20


@pytest.mark.django_db
def test_seed_demo_without_reset_refuses_existing_users(catalog):
    call_command("seed_demo", users=1, seed=1)

    with pytest.raises(CommandError):
        call_command("seed_demo", users=1, seed=1)


@pytest.mark.django_db
def test_seed_demo_reset_recreates_same_data(catalog):
    options = {"users": 2, "seed": 3, "min_interactions": 2, "max_interactions": 3}

    call_command("seed_demo", reset=True, **options)
    first = snapshot()

    call_command("seed_demo", reset=True, **options)

    assert snapshot() == first
    assert User.objects.filter(username__startswith="demo_").count() == 2


@pytest.mark.django_db
def test_seed_demo_requires_catalog(db):
    with pytest.raises(CommandError):
        call_command("seed_demo", users=1)
