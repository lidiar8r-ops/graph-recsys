"""Тесты модели взаимодействий."""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.catalog.models import Item
from apps.interactions.models import Interaction


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(username="reader", password="test-pass-1")


@pytest.fixture
def item(db):
    return Item.objects.create(title="Пикник на обочине")


@pytest.mark.django_db(transaction=True)
def test_same_action_is_unique(user, item):
    Interaction.objects.create(user=user, item=item, kind=Interaction.Kind.VIEW)

    with pytest.raises(IntegrityError):
        Interaction.objects.create(user=user, item=item, kind=Interaction.Kind.VIEW)


@pytest.mark.django_db
def test_different_actions_are_allowed(user, item):
    Interaction.objects.create(user=user, item=item, kind=Interaction.Kind.VIEW)
    Interaction.objects.create(user=user, item=item, kind=Interaction.Kind.LIKE)

    assert item.interactions.count() == 2


@pytest.mark.django_db
def test_rating_is_required_for_rating_kind(user, item):
    interaction = Interaction(user=user, item=item, kind=Interaction.Kind.RATING)

    with pytest.raises(ValidationError):
        interaction.full_clean()


@pytest.mark.django_db
def test_rating_is_forbidden_for_other_kinds(user, item):
    interaction = Interaction(
        user=user,
        item=item,
        kind=Interaction.Kind.VIEW,
        rating=4,
    )

    with pytest.raises(ValidationError):
        interaction.full_clean()


@pytest.mark.django_db
def test_rating_must_be_in_range(user, item):
    interaction = Interaction(
        user=user,
        item=item,
        kind=Interaction.Kind.RATING,
        rating=6,
    )

    with pytest.raises(ValidationError):
        interaction.full_clean()
