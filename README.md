# graph-recsys — система рекомендаций на основе графов

Дипломный проект (OA4): веб-сервис, который рекомендует книги на основе графа предпочтений
пользователей и элементов. Используются PageRank, коллаборативная фильтрация и k-Nearest
Neighbors (NetworkX), результаты кэшируются в Redis.

## Стек

- Python 3.11+ (проект собран на 3.13)
- Django 5.2 LTS + Django REST Framework
- PostgreSQL 16
- Redis 7 (кэш рекомендаций и графа)
- NetworkX (графовые алгоритмы)
- Bootstrap (интерфейс)

## Структура

```
config/              настройки проекта, корневая маршрутизация, healthcheck
apps/
  catalog/           книги, авторы, жанры; импорт каталога
  interactions/      взаимодействия пользователей с книгами (оценки, просмотры)
  recommender/       построение графа и алгоритмы рекомендаций
  analytics/         статистика: популярность, покрытие, распределение
  frontend/          страницы на Bootstrap
templates/           общие шаблоны
tests/               сквозные тесты (папка будет добавлена)
```

## Запуск через Docker

```bash
cp .env.example .env
docker compose up --build
```

Сервис: http://localhost:8000, админка: http://localhost:8000/admin/.
Проверка работоспособности: http://localhost:8000/health/.

## Запуск без Docker (локальная разработка)

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Без переменной `POSTGRES_HOST` используется SQLite, без `REDIS_URL` — кэш в памяти.
Финальный стек по ТЗ (PostgreSQL + Redis) поднимается через `docker compose`.

PostgreSQL проброшен на порт **5433** (5432 на этом компьютере занят локальной службой
PostgreSQL). Чтобы запустить Django на хосте с контейнерными БД и кэшем:

```bash
docker compose up -d db redis
set POSTGRES_HOST=127.0.0.1
set POSTGRES_PORT=5433
set REDIS_URL=redis://127.0.0.1:6379/0
python manage.py migrate
python manage.py runserver
```

## Проверки

```bash
python manage.py check
ruff check .
pytest
```

## Данные каталога

Каталог книг лежит в репозитории — `data/catalog.csv` (6156 книг без дублей и глав,
с аннотациями и жанрами). Формат: `source_id, title, authors, genres, description, year`;
несколько авторов — через `;`, жанры — JSON-массив тегов FB2.

**Импорт** (команда идемпотентная: повторный запуск не создаёт дублей, связи
«книга — авторы/жанры» пересобираются заново):

```bash
python manage.py import_catalog            # из data/catalog.csv
python manage.py import_catalog --dry-run  # только показать, что будет сделано
python manage.py import_catalog --csv path/to/file.csv
```

**Экспорт из домашнего каталога книг** (если данные нужно обновить). Скрипт читает
исходную базу `_catalog.db` только на чтение и выгружает записи со статусом `unique`:

```bash
python scripts/export_catalog.py
python scripts/export_catalog.py --db C:\Books\_catalog.db --out data/catalog.csv
```

## REST API каталога

Только чтение (Day 4). Постраничная выдача — по 20 записей.

| Эндпоинт | Назначение |
|---|---|
| `GET /api/items/` | Список книг |
| `GET /api/items/{id}/` | Карточка книги (авторы и жанры вложены) |
| `GET /api/authors/` | Справочник авторов (`items_count` — число книг) |
| `GET /api/genres/` | Справочник жанров (`items_count`) |

Параметры списка книг:

- `?search=...` — поиск по названию, авторам и жанрам (в PostgreSQL регистронезависимый);
- `?genres=sf_humor,popadanec` — книги хотя бы с одним из жанров (через запятую);
- `?authors=Стругацкий Борис Натанович` — книги хотя бы с одним из авторов;
- `?year_min=2000&year_max=2010` — диапазон года;
- `?has_description=true|false` — наличие аннотации;
- `?ordering=title|-year` — сортировка.

Пример:

```bash
curl "http://localhost:8000/api/items/?search=Пикник&ordering=-year"
```

## REST API предпочтений

`/api/interactions/` требует входа (сессия Django) и работает только со своими
записями: чужие предпочтения не видны даже по прямому id.

| Метод | Назначение |
|---|---|
| `GET /api/interactions/` | Свои предпочтения (фильтры `kind`, `item`, `rating_min`) |
| `POST /api/interactions/` | Добавить: `item`, `kind` (`view`/`like`/`rating`), `rating` для оценки |
| `GET/PATCH/DELETE /api/interactions/{id}/` | Карточка, изменение оценки, удаление |

Правила: оценка 1–5 обязательна для `kind=rating` и недопустима для других видов;
пара (пользователь, книга, вид действия) уникальна — повтор вернёт 400.
Чтобы сменить «оценку» на «просмотр», отправьте `rating: null`.

```bash
curl -X POST http://localhost:8000/api/interactions/ \
  -H "Content-Type: application/json" \
  -b "sessionid=<ваша сессия>" \
  -d '{"item": 3578, "kind": "rating", "rating": 5}'
```

## План работы

Подробный план (цель, требования, архитектура, этапы, метрики, риски) — в
[`docs/plan.md`](docs/plan.md).

## Статус

- [x] День 1: скелет проекта, конфигурация, Docker, healthcheck
- [x] День 2: модели каталога и взаимодействий, миграции, админка, 9 тестов
- [x] День 3: экспорт каталога в CSV, идемпотентный импорт, 15 тестов
- [x] День 4: REST API каталога — ViewSet'ы книг/авторов/жанров, поиск, фильтры, 24 теста
- [x] День 5: API предпочтений — свои записи, валидация оценки, уникальность, 34 теста
- [ ] Далее — по плану спринта (дни 6–7: граф, популярность, kNN + PageRank)
