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

## План работы

Подробный план (цель, требования, архитектура, этапы, метрики, риски) — в
[`docs/plan.md`](docs/plan.md).

## Статус

- [x] День 1: скелет проекта, конфигурация, Docker, healthcheck
- [x] День 2: модели каталога и взаимодействий, миграции, админка, 9 тестов
- [ ] День 3: импорт каталога из CSV
- [ ] Далее — по плану спринта (дни 2–7: данные, API, граф, алгоритмы)
