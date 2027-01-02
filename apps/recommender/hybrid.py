"""Гибридные рекомендации: kNN + PageRank + жанровый контент.

Итоговый скор — взвешенная сумма нормализованных компонентов:

    score = α·CF + β·PageRank + γ·Жанры

CF находит книги, популярные у похожих пользователей; PageRank — книги,
тесно связанные с прочитанным через граф; жанровый компонент не даёт гибриду
уйти в «популярное вообще» и помогает профилям с малым числом действий.
"""

from __future__ import annotations

import networkx as nx

from apps.catalog.models import Item

from .graph import get_graph
from .knn import knn_scores, user_profiles
from .pagerank import build_item_graph, personalized_pagerank

DEFAULT_WEIGHTS = {"cf": 0.5, "pagerank": 0.3, "content": 0.2}

VALID_METHODS = {"hybrid", "knn", "pagerank", "content", "popular"}


def _min_max(scores: dict[int, float]) -> dict[int, float]:
    """Привести оценки к диапазону 0–1.

    Если все значения нулевые, нулями они и остаются: отсутствие сигнала —
    это ноль, а не максимум. Равные ненулевые значения становятся единицей:
    различить кандидатов нельзя, но сигнал у них есть.
    """
    if not scores:
        return {}
    low = min(scores.values())
    high = max(scores.values())
    if high <= 0:
        return {item_id: 0.0 for item_id in scores}
    if high - low < 1e-12:
        return {item_id: 1.0 for item_id in scores}
    return {item_id: (value - low) / (high - low) for item_id, value in scores.items()}


def _share(weights: dict[int, float]) -> dict[int, float]:
    """Нормировать веса так, чтобы сумма равнялась единице."""
    total = sum(weights.values())
    if total <= 0:
        return {}
    return {key: value / total for key, value in weights.items()}


def _top(scores: dict[int, float], limit: int) -> dict[int, float]:
    ranked = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]
    return dict(ranked)


def user_genre_weights(profile: dict[int, float]) -> dict[int, float]:
    """Суммарный вес книг профиля по жанрам.

    Считается только по переданному профилю — тому же, что попал в граф.
    При оценке методов профиль приходит без скрытой книги, поэтому её жанры
    в жанровый компонент не просачиваются.
    """
    if not profile:
        return {}

    weights: dict[int, float] = {}
    rows = Item.objects.filter(id__in=profile).values_list("id", "genres__id")
    for item_id, genre_id in rows:
        if genre_id is not None:
            weights[genre_id] = weights.get(genre_id, 0.0) + profile.get(item_id, 0.0)
    return weights


def content_scores(
    profile: dict[int, float], item_ids: set[int] | None = None
) -> dict[int, float]:
    """Совпадение книг с жанровыми предпочтениями пользователя.

    Скор книги — средняя доля её жанров в нормированных предпочтениях
    пользователя: книга, целиком состоящая из любимых жанров, получает
    больший вес, чем книга с одним любимым жанром из пяти.
    """
    genre_share = _share(user_genre_weights(profile))
    if not genre_share:
        return {}

    items = Item.objects.filter(genres__isnull=False).distinct().prefetch_related("genres")
    if item_ids is not None:
        items = items.filter(id__in=item_ids)

    scores: dict[int, float] = {}
    for item in items:
        genres = [genre.id for genre in item.genres.all()]
        if not genres:
            continue
        score = sum(genre_share.get(genre, 0.0) for genre in genres) / len(genres)
        if score > 0:
            scores[item.id] = score
    return scores


def _single_method_rows(
    scores: dict[int, float],
    *,
    limit: int,
    pool: int,
    name: str,
    exclude: frozenset[int] = frozenset(),
) -> list[dict]:
    """Топ-``limit`` по одному методу без книг из ``exclude``.

    Знакомые книги отсекаются до отсечения пула: иначе они занимают места
    в top-``pool`` и выдача получается короче запрошенной.
    """
    if exclude:
        scores = {item_id: score for item_id, score in scores.items() if item_id not in exclude}
    normalized = _min_max(_top(scores, pool))
    rows = [
        {
            "item_id": item_id,
            "score": round(score, 4),
            "components": {name: round(score, 4)},
        }
        for item_id, score in normalized.items()
        if score > 0
    ]
    rows.sort(key=lambda row: (-row["score"], row["item_id"]))
    return rows[:limit]


def recommend(
    user_id: int,
    *,
    limit: int = 10,
    method: str = "hybrid",
    graph: nx.Graph | None = None,
    profiles: dict[int, dict[int, float]] | None = None,
    neighbors: int = 10,
    candidate_pool: int = 200,
    weights: dict[str, float] | None = None,
    exclude: set[int] | None = None,
) -> list[dict]:
    """Рекомендации для пользователя.

    ``method`` — ``hybrid`` (по умолчанию), ``knn``, ``pagerank`` или
    ``content`` (только жанровое сходство); ``popular`` обрабатывается
    в сервисе. ``exclude`` — книги, которые нельзя рекомендовать (обычно
    уже прочитанные): исключаются во всех методах. Возвращает список
    словарей ``item_id``, ``score`` и ``components``.
    """
    if limit <= 0:
        return []
    exclude = frozenset(exclude or ())
    graph = graph if graph is not None else get_graph()
    profiles = profiles if profiles is not None else user_profiles(graph)
    if not profiles.get(user_id):
        return []

    if method == "content":
        content = content_scores(profiles[user_id])
        return _single_method_rows(
            content, limit=limit, pool=candidate_pool, name="content", exclude=exclude
        )

    cf_scores = knn_scores(user_id, graph=graph, profiles=profiles, neighbors=neighbors)

    if method == "knn":
        return _single_method_rows(
            cf_scores, limit=limit, pool=candidate_pool, name="cf", exclude=exclude
        )

    item_graph = build_item_graph(graph)
    pr_scores = personalized_pagerank(user_id, graph=graph, item_graph=item_graph)
    if method == "pagerank":
        return _single_method_rows(
            pr_scores,
            limit=limit,
            pool=candidate_pool,
            name="pagerank",
            exclude=exclude,
        )
    if method != "hybrid":
        raise ValueError(f"Неизвестный метод рекомендаций: {method}")

    candidates = (
        set(_top(cf_scores, candidate_pool)) | set(_top(pr_scores, candidate_pool))
    ) - exclude
    if not candidates:
        return []

    content = content_scores(profiles.get(user_id, {}), candidates)
    cf_norm = _min_max({item_id: cf_scores.get(item_id, 0.0) for item_id in candidates})
    pr_norm = _min_max({item_id: pr_scores.get(item_id, 0.0) for item_id in candidates})
    content_norm = _min_max({item_id: content.get(item_id, 0.0) for item_id in candidates})

    weights = weights or DEFAULT_WEIGHTS
    rows = []
    for item_id in candidates:
        components = {
            "cf": cf_norm.get(item_id, 0.0),
            "pagerank": pr_norm.get(item_id, 0.0),
            "content": content_norm.get(item_id, 0.0),
        }
        score = sum(weights[name] * value for name, value in components.items())
        if score <= 0:
            continue
        rows.append(
            {
                "item_id": item_id,
                "score": round(score, 4),
                "components": {name: round(value, 4) for name, value in components.items()},
            }
        )

    rows.sort(key=lambda row: (-row["score"], row["item_id"]))
    return rows[:limit]
