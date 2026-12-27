# REST API

Базовый префикс — `/api/`. Аутентификация — сессия Django (cookie `sessionid`);
в браузере достаточно войти через `/accounts/login/`.

## Каталог

| Метод | Назначение |
|---|---|
| `GET /api/items/` | Список книг (по 20 на страницу) |
| `GET /api/items/{id}/` | Карточка книги с авторами и жанрами |
| `GET /api/authors/` | Справочник авторов (`items_count`) |
| `GET /api/genres/` | Справочник жанров (`items_count`) |

Параметры списка книг: `search`, `genres`, `authors` (через запятую),
`year_min`, `year_max`, `has_description`, `ordering`.

```bash
curl "http://localhost:8000/api/items/?search=Пикник&genres=sf_humor"
```

## Предпочтения

Требует входа. Видны и меняются только свои записи — чужие возвращают 404.

| Метод | Назначение |
|---|---|
| `GET /api/interactions/` | Свои действия (`kind`, `item`, `rating_min`) |
| `POST /api/interactions/` | Добавить: `item`, `kind`, `rating` |
| `GET/PATCH/DELETE /api/interactions/{id}/` | Карточка, изменение, удаление |

Правила: оценка 1–5 обязательна для `kind=rating` и запрещена для `view`
и `like`; пара (пользователь, книга, вид) уникальна — повтор вернёт 400.

## Рекомендации

`GET /api/recommendations/` — требует входа.

| Параметр | Значение |
|---|---|
| `limit` | 1–50, по умолчанию 10 |
| `method` | `hybrid` (по умолчанию), `knn`, `pagerank`, `content`, `popular` |

Пример ответа:

```json
{
  "count": 1,
  "results": [
    {
      "item": {"id": 1, "title": "Пикник на обочине", "authors": [], "genres": [], "year": 1972},
      "score": 0.84,
      "method": "hybrid",
      "explanation": "Похоже на «Трудно быть богом»",
      "source_item": {"id": 2, "title": "Трудно быть богом"},
      "components": {"cf": 0.9, "pagerank": 0.6, "content": 0.4}
    }
  ]
}
```

Если у пользователя нет действий, возвращаются популярные книги, которых он
ещё не касался. Неизвестный метод и некорректный `limit` — 400.

## Статистика

| Метод | Назначение |
|---|---|
| `GET /api/stats/` | JSON-статистика: `overview`, `popular`, `genres`, `interactions`, `ratings` |

Публичный эндпоинт — те же данные, что на HTML-странице `/stats/`.

## Служебное

| Метод | Назначение |
|---|---|
| `GET /health/` | Проверка работоспособности (JSON) |
| `GET /stats/` | HTML-страница статистики (публичная) |
