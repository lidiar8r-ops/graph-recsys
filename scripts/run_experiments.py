"""Эксперименты по объёмам данных: читатели × действия на человека.

Для каждой конфигурации создаются синтетические читатели с фиксированным
seed, затем считаются состав графа, размер и время построения проекции книг,
а также метрики leave-one-out на первых 100 читателях.

Основной сет повторяет план диплома (100×30, 300×50, 500×70); серия с 30
действиями на человека отделяет влияние числа читателей от объёма истории.

    python scripts/run_experiments.py
    python scripts/run_experiments.py --only 300x50 500x70
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
TMP = ROOT / "tmp"
DB_MAIN = ROOT / "db.sqlite3"
DB_COPY = TMP / "experiments.sqlite3"
DATE = "2027-01-02"

DEFAULT_SEED = 42
EVAL_USERS = 100
EVAL_K = 10

CONFIGS = [
    {"name": "100x30", "users": 100, "actions": 30},
    {"name": "300x30", "users": 300, "actions": 30},
    {"name": "500x30", "users": 500, "actions": 30},
    {"name": "300x50", "users": 300, "actions": 50},
    {"name": "500x70", "users": 500, "actions": 70},
]

METHODS = ["random", "popularity", "knn", "pagerank", "content", "hybrid"]


def prepare_database() -> Path:
    """Скопировать базу: эксперименты пересоздают демо-читателей, а не трогают смотровые."""
    if not DB_MAIN.exists():
        raise SystemExit("Нет db.sqlite3 — сначала выполните import_catalog.")
    TMP.mkdir(exist_ok=True)
    source = sqlite3.connect(DB_MAIN)
    target = sqlite3.connect(DB_COPY)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    return DB_COPY


def manage_env() -> dict[str, str]:
    """Окружение для manage.py: копия SQLite и кэш в памяти."""
    env = dict(os.environ)
    env["POSTGRES_HOST"] = ""
    env["REDIS_URL"] = ""
    env["SQLITE_PATH"] = str(DB_COPY)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run_manage(args: list[str]) -> tuple[str, float]:
    started = time.perf_counter()
    result = subprocess.run(
        [sys.executable, "manage.py", *args],
        cwd=ROOT,
        env=manage_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    elapsed = time.perf_counter() - started
    if result.returncode != 0:
        raise RuntimeError(f"manage.py {' '.join(args)}:\n{result.stderr}")
    return result.stdout, elapsed


def json_from_shell(code: str) -> dict:
    """Выполнить код в manage.py shell и разобрать последнюю JSON-строку."""
    output, _ = run_manage(["shell", "-c", code])
    for line in reversed(output.splitlines()):
        if line.startswith("{"):
            return json.loads(line)
    raise RuntimeError(f"Не нашёл JSON в выводе shell:\n{output}")


SNAPSHOT_CODE = (
    "import json;"
    "from django.contrib.auth import get_user_model;"
    "from apps.interactions.models import Interaction;"
    "users = get_user_model().objects.filter(username__startswith='demo_').count();"
    "print(json.dumps({'users': users, 'interactions': Interaction.objects.count()}))"
)

PROJECTION_CODE = (
    "import json, time;"
    "from apps.recommender.graph import get_graph;"
    "from apps.recommender.pagerank import build_item_graph;"
    "graph = get_graph(use_cache=False);"
    "started = time.perf_counter();"
    "items = build_item_graph(graph);"
    "pause = time.perf_counter() - started;"
    "print(json.dumps({"
    "'nodes': graph.number_of_nodes(),"
    "'edges': graph.number_of_edges(),"
    "'projection_nodes': items.number_of_nodes(),"
    "'projection_edges': items.number_of_edges(),"
    "'projection_seconds': round(pause, 3)}))"
)

EVALUATE_CODE = (
    "import json;"
    "from apps.recommender.evaluation import evaluate_methods;"
    "print(json.dumps(evaluate_methods(max_users={users}, k={k}, seed={seed})))"
)


def evaluate_code(seed: int) -> str:
    return EVALUATE_CODE.format(users=EVAL_USERS, k=EVAL_K, seed=seed)


def report_paths(seed: int) -> tuple[Path, Path]:
    """Отчёт основного сета — без суффикса; контрольные seed — с суффиксом."""
    suffix = "" if seed == DEFAULT_SEED else f"-seed{seed}"
    return (
        DOCS / f"{DATE}-experiments{suffix}.md",
        DOCS / f"{DATE}-experiments{suffix}.json",
    )


def run_config(config: dict, seed: int) -> dict:
    name = config["name"]
    users = config["users"]
    actions = config["actions"]
    print(f"[{name}] seed_demo: {users} читателей, до {actions} действий", flush=True)

    _, seed_seconds = run_manage(
        [
            "seed_demo",
            "--users",
            str(users),
            "--min-interactions",
            str(actions),
            "--max-interactions",
            str(actions),
            "--seed",
            str(seed),
            "--reset",
        ]
    )
    snapshot = json_from_shell(SNAPSHOT_CODE)

    print(f"[{name}] проекция и состав графа", flush=True)
    projection = json_from_shell(PROJECTION_CODE)
    projection["seconds"] = round(seed_seconds, 2)

    print(f"[{name}] evaluate на {EVAL_USERS} читателях", flush=True)
    started = time.perf_counter()
    metrics = json_from_shell(evaluate_code(seed))
    evaluate_seconds = time.perf_counter() - started

    row = {
        "name": name,
        "users": users,
        "actions_per_user": actions,
        "target_interactions": users * actions,
        "seed": seed,
        "actual": snapshot,
        "graph": projection,
        "seed_seconds": round(seed_seconds, 2),
        "evaluate_seconds": round(evaluate_seconds, 2),
        "metrics": metrics,
    }
    print(
        f"[{name}] готово: действий {snapshot['interactions']}, "
        f"evaluate {row['evaluate_seconds']} с",
        flush=True,
    )
    return row


def pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def write_report(rows: list[dict], seed: int) -> None:
    report, raw = report_paths(seed)
    lines = [
        "# Эксперименты: объёмы данных, качество и время",
        "",
        f"Сгенерировано `scripts/run_experiments.py`, seed {seed}, "
        f"оценка leave-one-out на {EVAL_USERS} читателях, k = {EVAL_K}.",
        "Запуск — SQLite и кэш в памяти, локальный ноутбук; каталог 6156 книг.",
        "Прогон идёт на копии `db.sqlite3` (`tmp/experiments.sqlite3`), "
        "демо-данные основной базы не изменяются.",
        "",
        "## Параметры прогонов",
        "",
        "| Конфигурация | Читателей | Действий на человека | Целевых действий | Фактических |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['name']} | {row['users']} | {row['actions_per_user']} | "
            f"{row['target_interactions']} | {row['actual']['interactions']} |"
        )

    lines += [
        "",
        "Остаток целевых действий объясняется отбрасыванием повторов пары "
        "«книга — вид действия»: генератор не создаёт дубликаты.",
        "",
        "## Состав графа и проекции",
        "",
        "| Конфигурация | Узлов | Рёбер | Книг в проекции | Рёбер проекции | "
        "Проекция, с | Генерация, с | Оценка, с |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        graph = row["graph"]
        lines.append(
            f"| {row['name']} | {graph['nodes']} | {graph['edges']} | "
            f"{graph['projection_nodes']} | {graph['projection_edges']} | "
            f"{graph['projection_seconds']} | {row['seed_seconds']} | "
            f"{row['evaluate_seconds']} |"
        )

    lines += [
        "",
        "## Качество по методам",
        "",
        "| Конфигурация | Метод | hit@5 | hit@10 | MRR |",
        "|---|---|---:|---:|---:|",
    ]
    for row in rows:
        for method in METHODS:
            metrics = row["metrics"].get(method, {})
            lines.append(
                f"| {row['name']} | {method} | {pct(metrics.get('hit@5', 0))} | "
                f"{pct(metrics.get('hit@10', 0))} | {metrics.get('mrr', 0):.3f} |"
            )

    lines += [
        "",
        "## Сравнение серий",
        "",
        "**Число читателей при 30 действиях на человека.** Серия 100×30, "
        "300×30, 500×30 показывает, как меняются метрики только за счёт "
        "расширения аудитории: истории каждого читателя одинаковой длины.",
        "",
        "| Конфигурация | PageRank hit@10 | Гибрид hit@10 | Гибрид MRR |",
        "|---|---:|---:|---:|",
    ]
    for row in rows:
        if row["actions_per_user"] == 30:
            pr = row["metrics"].get("pagerank", {})
            hy = row["metrics"].get("hybrid", {})
            lines.append(
                f"| {row['name']} | {pct(pr.get('hit@10', 0))} | "
                f"{pct(hy.get('hit@10', 0))} | {hy.get('mrr', 0):.3f} |"
            )

    lines += [
        "",
        "**Объём истории.** Основной сет 100×30 → 300×50 → 500×70 показывает, "
        "как работают методы, когда растут и аудитория, и история; сравнение "
        "с серией по 30 действий выше отделяет одно от другого.",
        "",
        "| Конфигурация | PageRank hit@10 | Гибрид hit@10 | Гибрид MRR |",
        "|---|---:|---:|---:|",
    ]
    for row in rows:
        if row["name"] in {"100x30", "300x50", "500x70"}:
            pr = row["metrics"].get("pagerank", {})
            hy = row["metrics"].get("hybrid", {})
            lines.append(
                f"| {row['name']} | {pct(pr.get('hit@10', 0))} | "
                f"{pct(hy.get('hit@10', 0))} | {hy.get('mrr', 0):.3f} |"
            )

    lines += [
        "",
        "## Воспроизведение",
        "",
        "```bash",
        "python scripts/run_experiments.py",
        "```",
        "",
        "Сырые результаты — `docs/" + raw.name + "`. Прогон идёт на копии базы: "
        "смотровые демо-данные в `db.sqlite3` не изменяются.",
    ]
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    raw.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        nargs="*",
        help="Имена конфигураций, например: 300x50 500x70",
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Seed генератора")
    options = parser.parse_args()

    selected = CONFIGS
    if options.only:
        wanted = set(options.only)
        selected = [config for config in CONFIGS if config["name"] in wanted]
        if not selected:
            raise SystemExit(f"Неизвестные конфигурации: {', '.join(sorted(wanted))}")

    rows = [run_config(config, options.seed) for config in selected]
    write_report(rows, options.seed)
    print(f"Отчёт: {report_paths(options.seed)[0]}", flush=True)


def setup() -> None:
    prepare_database()


if __name__ == "__main__":
    setup()
    main()
