from pathlib import Path
import pytest
from bs4 import BeautifulSoup
from parsing import has_sessions, page_is_ok

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


def read_sample(filename: str) -> str:
    path = SAMPLES_DIR / filename
    if not path.exists():
        pytest.skip(f"Файл {path} відсутній (ігнорується в git)")
    return path.read_text(encoding="utf-8")


def test_fockers():
    html = read_sample("fockers.html")
    assert page_is_ok(html, "Факерами") is True
    assert has_sessions(html) is True


def test_avengers_without_sessions():
    html = read_sample("avengers.html")
    assert page_is_ok(html, "Месники") is True
    assert has_sessions(html) is False


def test_empty_string():
    assert page_is_ok("", "Месники") is False
    assert has_sessions("") is False


def test_avengers_with_injected_schedule():
    avengers_html = read_sample("avengers.html")
    fockers_html = read_sample("fockers.html")

    # Дістаємо реальний блок розкладу зі сторінки Факерів
    fockers_soup = BeautifulSoup(fockers_html, "html.parser")
    schedule_box = fockers_soup.select_one("div.schedule-box")
    assert schedule_box is not None, "У зразку Факерів не знайдено div.schedule-box"

    # Вставляємо цей блок перед закриттям </body> на сторінці Месників
    modified_html = avengers_html.replace("</body>", f"{schedule_box}</body>")

    assert page_is_ok(modified_html, "Месники") is True
    assert has_sessions(modified_html) is True
