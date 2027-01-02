"""Тесты оценки качества рекомендаций."""

import math

import pytest
from django.contrib.auth import get_user_model

from apps.catalog.models import Item
from apps.interactions.models import Interaction
from apps.recommender.evaluation import (
    evaluate_methods,
    hit_at_k,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)

User = get_user_model()


def test_hit_and_reciprocal_rank():
    assert hit_at_k(3, 5) == 1
    assert hit_at_k(7, 5) == 0
    assert hit_at_k(None, 10) == 0
    assert reciprocal_rank(2) == pytest.approx(0.5)
    assert reciprocal_rank(None) == 0.0


def test_precision_recall_ndcg():
    assert precision_at_k(2, 10) == pytest.approx(0.1)
    assert precision_at_k(7, 5) == 0.0
    assert recall_at_k(2, 10) == 1.0
    assert recall_at_k(None, 10) == 0.0
    assert ndcg_at_k(1, 10) == pytest.approx(1.0)
    assert ndcg_at_k(3, 10) == pytest.approx(1 / math.log2(4))
    assert ndcg_at_k(6, 5) == 0.0


@pytest.mark.django_db
def test_evaluate_methods_on_small_set():
    first = Item.objects.create(title="Первая")
    second = Item.objects.create(title="Вторая")
    alice = User.objects.create_user(username="alice", password="pass-1")
    boris = User.objects.create_user(username="boris", password="pass-2")
    for user in (alice, boris):
        Interaction.objects.create(
            user=user, item=first, kind=Interaction.Kind.RATING, rating=5
        )
        Interaction.objects.create(
            user=user, item=second, kind=Interaction.Kind.RATING, rating=4
        )

    results = evaluate_methods(max_users=10, k=5, seed=1)

    assert results["hybrid"]["evaluated"] == 2
    assert results["hybrid"]["hit@5"] == 1.0
    assert results["knn"]["hit@5"] == 1.0
    assert results["popularity"]["hit@5"] == 1.0


@pytest.mark.django_db
def test_evaluate_returns_empty_without_interactions():
    assert evaluate_methods() == {}
