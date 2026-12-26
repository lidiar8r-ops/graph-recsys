"""Тесты человекочитаемых названий жанров."""

from apps.catalog.genres import display_genre


def test_display_genre_translates_known_codes():
    assert display_genre("sf") == "Научная фантастика"
    assert display_genre("sf_fantasy") == "Фантастика и фэнтези"
    assert display_genre("everyday_fantasy") == "Бытовое фэнтези"
    assert display_genre("popadanec") == "Попаданцы"


def test_display_genre_keeps_unknown_names():
    assert display_genre("Бытовое фэнтези") == "Бытовое фэнтези"
    assert display_genre("неизвестный-код") == "неизвестный-код"
