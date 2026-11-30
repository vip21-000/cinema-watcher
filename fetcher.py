import requests

HEADERS = {
    "User-Agent": "cinema-watcher/0.1",
}
TIMEOUT = (3.1, 10)


def fetch_page(url: str, timeout: tuple[float, float] = TIMEOUT) -> str | None:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"Помилка завантаження {url}: {e}")
        return None

    resp.encoding = "utf-8"
    return resp.text