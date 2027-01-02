"""Сборка презентации к защите (PPTX).

Запуск: python scripts/build_presentation.py
Требует python-pptx (см. requirements-dev.txt).
Результат: docs/presentation.pptx — 12 слайдов по 8 блокам защиты.
"""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

BASE_DIR = Path(__file__).resolve().parent.parent
OUT = BASE_DIR / "docs" / "presentation.pptx"
SCREENSHOTS = BASE_DIR / "docs" / "screenshots"

PRIMARY = RGBColor(0x0D, 0x6E, 0xFD)
DARK = RGBColor(0x1F, 0x29, 0x37)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GRAY = RGBColor(0x6B, 0x72, 0x80)
LIGHT = RGBColor(0xF3, 0xF6, 0xFB)
GREEN = RGBColor(0x19, 0x87, 0x54)
SOFT_BLUE = RGBColor(0x93, 0xC5, 0xFD)
SOFT_GRAY = RGBColor(0xCB, 0xD5, 0xE1)


def _blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def _text(slide, left, top, width, height, text, *, size=20, bold=False, color=DARK,
          align=PP_ALIGN.LEFT, font="Calibri"):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    paragraph.text = text
    paragraph.alignment = align
    run = paragraph.runs[0]
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = font
    return box


def _accent(slide):
    bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.16)
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = PRIMARY
    bar.line.fill.background()


def _footer(slide, number):
    _text(slide, 0.6, 7.05, 12.1, 0.3, f"graph-recsys · слайд {number}", size=10, color=GRAY)


def add_title(prs):
    slide = _blank(prs)
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = DARK
    bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(2.6), Inches(0.12), Inches(2.0)
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = PRIMARY
    bar.line.fill.background()
    _text(slide, 1.1, 2.25, 11.5, 1.0, "Книжное созвездие",
          size=44, bold=True, color=WHITE)
    _text(slide, 1.1, 3.2, 11.5, 0.6, "Система рекомендаций на основе графов",
          size=24, color=SOFT_BLUE)
    _text(slide, 1.1, 4.1, 11.5, 0.5, "Рыбина Лидия · 16.01.2027", size=20, color=SOFT_GRAY)
    _text(slide, 1.1, 4.7, 11.5, 0.5, "Django · PostgreSQL · NetworkX · Redis · Bootstrap",
          size=16, color=SOFT_BLUE)


def add_bullets(prs, number, title, bullets):
    slide = _blank(prs)
    _accent(slide)
    _text(slide, 0.7, 0.4, 12.0, 0.8, title, size=30, bold=True, color=PRIMARY)
    box = slide.shapes.add_textbox(Inches(0.9), Inches(1.55), Inches(11.6), Inches(5.2))
    frame = box.text_frame
    frame.word_wrap = True
    for index, bullet in enumerate(bullets):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = f"•  {bullet}"
        paragraph.space_after = Pt(12)
        paragraph.font.size = Pt(20)
        paragraph.font.color.rgb = DARK
        paragraph.font.name = "Calibri"
    _footer(slide, number)


def add_architecture(prs, number=4):
    slide = _blank(prs)
    _accent(slide)
    _text(slide, 0.7, 0.4, 12.0, 0.8, "Архитектура", size=30, bold=True, color=PRIMARY)

    def box(left, top, width, height, text, fill=WHITE, size=14):
        shape = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
        shape.line.color.rgb = PRIMARY
        shape.line.width = Pt(1.5)
        frame = shape.text_frame
        frame.word_wrap = True
        frame.text = text
        for paragraph in frame.paragraphs:
            paragraph.alignment = PP_ALIGN.CENTER
            paragraph.font.size = Pt(size)
            paragraph.font.color.rgb = DARK
            paragraph.font.name = "Calibri"

    box(0.6, 2.7, 2.2, 1.4, "Браузер\nBootstrap")
    box(3.3, 2.7, 2.6, 1.4, "Django + DRF\nviews и API")
    box(6.6, 1.7, 2.9, 0.85, "catalog", size=13)
    box(6.6, 2.75, 2.9, 0.85, "interactions", size=13)
    box(6.6, 3.8, 2.9, 0.95, "recommender\nNetworkX", size=13)
    box(6.6, 4.95, 2.9, 0.85, "analytics", size=13)
    box(10.3, 2.1, 2.3, 1.0, "PostgreSQL", fill=LIGHT)
    box(10.3, 4.3, 2.3, 1.0, "Redis\nкэш", fill=LIGHT)

    arrows = [
        (2.8, 3.4, 3.3, 3.4),
        (5.9, 3.4, 6.6, 2.12),
        (5.9, 3.4, 6.6, 3.17),
        (5.9, 3.4, 6.6, 4.27),
        (5.9, 3.4, 6.6, 5.37),
        (9.5, 2.12, 10.3, 2.6),
        (9.5, 4.27, 10.3, 4.8),
    ]
    for x1, y1, x2, y2 in arrows:
        connector = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
        )
        connector.line.color.rgb = GRAY
        connector.line.width = Pt(1.5)
    _footer(slide, number)


def add_screens(prs, number=7):
    slide = _blank(prs)
    _accent(slide)
    _text(slide, 0.7, 0.4, 12.0, 0.8, "Экраны сервиса", size=30, bold=True, color=PRIMARY)
    items = [
        ("03-preferences.png", "Предпочтения: оценки и жанры"),
        ("04-recommendations-hybrid.png", "Рекомендации: объяснение и вклад"),
        ("06-stats.png", "Статистика: популярность и охват"),
    ]
    left = 0.5
    for filename, caption in items:
        slide.shapes.add_picture(
            str(SCREENSHOTS / filename), Inches(left), Inches(1.45), width=Inches(4.05)
        )
        _text(slide, left, 4.15, 4.05, 0.5, caption, size=12, color=GRAY)
        left += 4.2
    _footer(slide, number)


def add_metrics(prs, number=9):
    slide = _blank(prs)
    _accent(slide)
    _text(slide, 0.7, 0.4, 12.0, 0.8, "Метрики качества", size=30, bold=True, color=PRIMARY)
    data = [
        ("Метод", "hit@5", "hit@10", "NDCG@10", "MRR"),
        ("random", "0.00", "0.00", "0.000", "0.000"),
        ("popularity", "0.01", "0.01", "0.010", "0.010"),
        ("kNN", "0.29", "0.31", "0.227", "0.199"),
        ("PageRank", "0.21", "0.22", "0.128", "0.098"),
        ("Жанры", "0.06", "0.08", "0.044", "0.032"),
        ("hybrid", "0.28", "0.30", "0.232", "0.209"),
    ]
    table = slide.shapes.add_table(
        len(data), 5, Inches(1.2), Inches(1.7), Inches(10.9), Inches(4.2)
    ).table
    for row_index, row in enumerate(data):
        for col_index, value in enumerate(row):
            cell = table.cell(row_index, col_index)
            cell.text = value
            for paragraph in cell.text_frame.paragraphs:
                paragraph.alignment = PP_ALIGN.CENTER
                paragraph.font.size = Pt(18)
                paragraph.font.name = "Calibri"
                if row_index == 0:
                    paragraph.font.bold = True
                    paragraph.font.color.rgb = WHITE
                elif row_index == len(data) - 1:
                    paragraph.font.bold = True
                    paragraph.font.color.rgb = GREEN
            cell.fill.solid()
            if row_index == 0:
                cell.fill.fore_color.rgb = PRIMARY
            elif row_index == len(data) - 1:
                cell.fill.fore_color.rgb = RGBColor(0xE8, 0xF5, 0xEE)
            else:
                cell.fill.fore_color.rgb = WHITE if row_index % 2 else LIGHT
    _text(slide, 1.2, 6.2, 10.9, 0.4,
          "Leave-one-out, 100 читателей; прочитанное исключается", size=14, color=GRAY)
    _footer(slide, number)


def build() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    add_title(prs)
    add_bullets(prs, 2, "Проблема", [
        "6156 книг в каталоге — выбрать вручную долго",
        "Выдача «по популярности» одинакова для всех читателей",
        "Нужна персональная рекомендация с объяснением",
        "500 синтетических читателей и 15 000 действий — для демо и метрик",
    ])
    add_bullets(prs, 3, "Концепция решения", [
        "Граф «читатель — книга», рёбра — просмотр, лайк, оценка",
        "kNN — похожие читатели; PageRank — связанное с прочитанным; жанры — контент",
        "Гибрид: 0.5·CF + 0.3·PageRank + 0.2·жанры",
        "Top-10 с объяснением и вкладом каждого компонента",
        "Интерфейс: предпочтения, рекомендации, статистика",
    ])
    add_architecture(prs)
    add_bullets(prs, 5, "Стек и почему", [
        "Django + DRF — API и шаблоны, требование ТЗ",
        "PostgreSQL — связи M2M, агрегаты и надёжность",
        "NetworkX — PageRank и граф; отдельная графовая БД не нужна",
        "Redis — кэш графа и выдачи, версия растёт при изменении действий",
        "Bootstrap + Chart.js — интерфейс и графики",
        "Docker Compose — воспроизводимый запуск",
    ])
    add_bullets(prs, 6, "Демонстрация", [
        "Вход demo_0001 → «Предпочтения»: поиск и оценка книги",
        "«Рекомендации»: top-10, объяснение, вклад CF / PageRank / жанров",
        "Переключить метод knn → pagerank → popular",
        "«Статистика»: популярность, жанры, покрытие каталога",
        "Другой аккаунт demo_0002 — другие вкусы и другая выдача",
        "Запасной план: запись экрана и скриншоты",
    ])
    add_screens(prs)
    add_bullets(prs, 8, "Тесты", [
        "119 тестов, покрытие прикладного кода 94%",
        "Сквозной сценарий: регистрация → оценка → рекомендации → статистика",
        "Покрыты алгоритмы, API, кэш, интерфейс и статистика",
        "pytest, ruff и manage.py check — зелёные",
    ])
    add_metrics(prs, 9)
    add_bullets(prs, 10, "Производительность и кэш", [
        "Повтор из кэша: 0.6 мс против ~625 мс без кэша",
        "Ускорение ≈940× в одном замере",
        "Ключ кэша — версия: её поднимает любое изменение действий",
        "Граф сбрасывается сигналом post_save/post_delete",
    ])
    add_bullets(prs, 11, "Бизнес-ценность", [
        "Меньше времени на выбор книги — выдача за один клик",
        "Прозрачность: объяснение повышает доверие к рекомендациям",
        "Кэш снижает нагрузку на сервер при повторных запросах",
        "Охват каталога: рекомендации показывают книги вне «популярного топа»",
        "Проценты выручки не заявляю — нужны данные реального продукта",
    ])
    add_bullets(prs, 12, "Ограничения и развитие", [
        "Реальных оценок мало — CF показана на синтетике",
        "Веса гибрида подобраны вручную",
        "Развитие: реальные пользователи, онлайн-обучение, BiRank",
        "При росте — графовая БД и обновление кэша в реальном времени",
    ])
    add_bullets(prs, 13, "Заключение", [
        "Работающий сервис: граф, три сигнала (kNN, PageRank, жанры) и гибрид",
        "119 тестов, покрытие 94%, гибрид hit@10 0.30, кэш ≈940×",
        "Репозиторий и README: запуск одной командой",
        "Готова ответить на вопросы",
    ])

    prs.save(OUT)
    return OUT


if __name__ == "__main__":
    path = build()
    print(f"Сохранено: {path}")
