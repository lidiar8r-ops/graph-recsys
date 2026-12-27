"""Тесты REST API взаимодействий: права, валидация, «только свои»."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.catalog.models import Item
from apps.interactions.models import Interaction

User = get_user_model()


@pytest.fixture
def reader(db):
    return User.objects.create_user(username="reader", password="test-pass-1")


@pytest.fixture
def stranger(db):
    return User.objects.create_user(username="stranger", password="test-pass-2")


@pytest.fixture
def item(db):
    return Item.objects.create(title="Пикник на обочине", year=1972)


@pytest.fixture
def client_for():
    """Фабрика клиентов, авторизованных под конкретным пользователем."""

    def make(user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    return make


@pytest.mark.django_db
def test_anonymous_is_denied(item):
    response = APIClient().get("/api/interactions/")

    assert response.status_code in (401, 403)


@pytest.mark.django_db
def test_create_view_interaction(client_for, reader, item):
    response = client_for(reader).post(
        "/api/interactions/", {"item": item.id, "kind": "view"}, format="json"
    )

    assert response.status_code == 201
    assert response.data["item"] == item.id
    assert response.data["item_title"] == "Пикник на обочине"
    assert Interaction.objects.get().user == reader


@pytest.mark.django_db
def test_rating_requires_value(client_for, reader, item):
    response = client_for(reader).post(
        "/api/interactions/", {"item": item.id, "kind": "rating"}, format="json"
    )

    assert response.status_code == 400
    assert "rating" in response.data


@pytest.mark.django_db
def test_rating_out_of_range_is_rejected(client_for, reader, item):
    response = client_for(reader).post(
        "/api/interactions/", {"item": item.id, "kind": "rating", "rating": 7}, format="json"
    )

    assert response.status_code == 400
    assert "rating" in response.data


@pytest.mark.django_db
def test_rating_for_view_is_rejected(client_for, reader, item):
    response = client_for(reader).post(
        "/api/interactions/", {"item": item.id, "kind": "view", "rating": 4}, format="json"
    )

    assert response.status_code == 400
    assert "rating" in response.data


@pytest.mark.django_db
def test_same_action_twice_is_rejected(client_for, reader, item):
    body = {"item": item.id, "kind": "like"}
    client = client_for(reader)

    first = client.post("/api/interactions/", body, format="json")
    second = client.post("/api/interactions/", body, format="json")

    assert first.status_code == 201
    assert second.status_code == 400
    assert Interaction.objects.count() == 1


@pytest.mark.django_db
def test_list_shows_only_own_interactions(client_for, reader, stranger, item):
    Interaction.objects.create(user=reader, item=item, kind=Interaction.Kind.LIKE)
    Interaction.objects.create(user=stranger, item=item, kind=Interaction.Kind.VIEW)

    response = client_for(reader).get("/api/interactions/")

    assert response.data["count"] == 1
    assert response.data["results"][0]["kind"] == "like"


@pytest.mark.django_db
def test_foreign_interaction_is_hidden(client_for, reader, stranger, item):
    foreign = Interaction.objects.create(user=stranger, item=item, kind=Interaction.Kind.VIEW)

    response = client_for(reader).get(f"/api/interactions/{foreign.id}/")

    assert response.status_code == 404


@pytest.mark.django_db
def test_patch_rating_and_delete_own(client_for, reader, item):
    interaction = Interaction.objects.create(
        user=reader, item=item, kind=Interaction.Kind.RATING, rating=3
    )
    client = client_for(reader)

    patched = client.patch(
        f"/api/interactions/{interaction.id}/", {"rating": 5}, format="json"
    )
    deleted = client.delete(f"/api/interactions/{interaction.id}/")

    assert patched.status_code == 200
    assert patched.data["rating"] == 5
    assert deleted.status_code == 204
    assert Interaction.objects.count() == 0


@pytest.mark.django_db
def test_patch_rating_to_view_needs_explicit_null(client_for, reader, item):
    interaction = Interaction.objects.create(
        user=reader, item=item, kind=Interaction.Kind.RATING, rating=5
    )
    client = client_for(reader)
    url = f"/api/interactions/{interaction.id}/"

    rejected = client.patch(url, {"kind": "view"}, format="json")
    accepted = client.patch(url, {"kind": "view", "rating": None}, format="json")

    assert rejected.status_code == 400
    assert "rating" in rejected.data
    assert accepted.status_code == 200
    assert accepted.data["kind"] == "view"
    assert accepted.data["rating"] is None
    interaction.refresh_from_db()
    assert interaction.rating is None


@pytest.mark.django_db
def test_filter_by_kind(client_for, reader, item):
    Interaction.objects.create(user=reader, item=item, kind=Interaction.Kind.VIEW)
    Interaction.objects.create(
        user=reader, item=item, kind=Interaction.Kind.RATING, rating=4
    )

    response = client_for(reader).get("/api/interactions/", {"kind": "rating"})

    assert response.data["count"] == 1
    assert response.data["results"][0]["rating"] == 4
