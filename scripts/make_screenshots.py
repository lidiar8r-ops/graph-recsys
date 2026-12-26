"""Скриншоты ключевых экранов для презентации и демо.

Запуск: python scripts/make_screenshots.py
Требует playwright (requirements-dev.txt) и запущенный сервис на 127.0.0.1:8000.
Скриншоты сохраняются в docs/screenshots/.
"""

from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8000"
OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"


def _shot(page, name: str) -> None:
    page.screenshot(path=OUT / name)
    print("сохранено:", name)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=1,
            locale="ru-RU",
        )
        page = context.new_page()

        page.goto(f"{BASE}/", wait_until="networkidle")
        _shot(page, "01-landing.png")

        page.goto(f"{BASE}/accounts/login/", wait_until="networkidle")
        _shot(page, "02-login.png")

        page.fill("input[name=username]", "demo_0001")
        page.fill("input[name=password]", "demo-pass-12345")
        page.click("button[type=submit]")
        page.wait_for_load_state("networkidle")
        _shot(page, "03-preferences.png")

        page.goto(f"{BASE}/recommendations/?method=hybrid", wait_until="networkidle")
        page.wait_for_timeout(800)
        _shot(page, "04-recommendations-hybrid.png")

        page.goto(f"{BASE}/recommendations/?method=knn", wait_until="networkidle")
        page.wait_for_timeout(500)
        _shot(page, "05-recommendations-knn.png")

        page.goto(f"{BASE}/stats/", wait_until="networkidle")
        page.wait_for_timeout(1500)
        _shot(page, "06-stats.png")

        browser.close()


if __name__ == "__main__":
    main()
