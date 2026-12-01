import argparse
import json
import logging
import os
import time
from pathlib import Path

from dotenv import load_dotenv

from fetcher import fetch_page
from notifier import notify
from parsing import has_sessions, page_is_ok

load_dotenv()

log = logging.getLogger("cinema_watcher")

NO_SESSIONS = "no_sessions"
SESSIONS = "sessions"
PROBLEM = "problem"


def check_once(url: str, keyword: str) -> str:
    """Одна перевірка. Три результати: сеанси є / сеансів нема / проблема (не бачу сторінку)."""
    html = fetch_page(url)
    if html is None or not page_is_ok(html, keyword):
        return PROBLEM
    return SESSIONS if has_sessions(html) else NO_SESSIONS


def load_state(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_state(path: Path, state: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state), encoding="utf-8")
    tmp.replace(path)  # підміна файлу одним кроком: не лишиться половини запису


def set_github_output(name: str, value: str) -> None:
    """У GitHub Actions передає значення наступним крокам workflow. Поза Actions нічого не робить."""
    path = os.getenv("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


class Monitor:
    def __init__(self, url, keyword, max_failures, state_path, heartbeat_seconds):
        self.url = url
        self.keyword = keyword
        self.max_failures = max_failures
        self.state_path = Path(state_path)
        self.heartbeat_seconds = heartbeat_seconds
        self.state = load_state(self.state_path)
        self.state.setdefault("last_heartbeat", time.time())
        failures = self.state.get("failures", 0)
        self.failures = failures if isinstance(failures, int) else 0
        self.blind_sent = self.state.get("blind_sent") is True

    @property
    def done(self) -> bool:
        return bool(self.state.get("notified"))

    def start(self) -> None:
        if notify("Монітор запущено"):
            self.state["last_heartbeat"] = time.time()
            save_state(self.state_path, self.state)

    def tick(self, now: float | None = None) -> None:
        now = time.time() if now is None else now
        try:
            result = check_once(self.url, self.keyword)
        except Exception:  # монітор не має падати від несподіваної помилки
            log.exception("Несподівана помилка під час перевірки")
            result = PROBLEM

        if result == SESSIONS:
            self._on_page_seen()
            self._on_sessions()
        elif result == NO_SESSIONS:
            self._on_page_seen()
            log.info("Сеансів ще нема")
        else:
            self._on_problem()

        if not self.done:
            self._heartbeat(now)
        self._persist()

    def _persist(self) -> None:
        """Лічильник невдач і прапорець «осліп» теж у файл: у Actions кожен запуск стартує з нуля."""
        self.state["failures"] = self.failures
        self.state["blind_sent"] = self.blind_sent
        save_state(self.state_path, self.state)

    def _on_page_seen(self) -> None:
        if self.failures:
            log.info("Сторінка знову доступна після %d невдач поспіль", self.failures)
        self.failures = 0
        self.blind_sent = False

    def _on_sessions(self) -> None:
        if notify(f"З'явились сеанси! {self.url}"):
            self.state["notified"] = True
            save_state(self.state_path, self.state)
            log.info("Сповіщення про сеанси надіслано")
        else:
            log.warning("Сеанси є, але сповіщення не доставлено. Повторю наступної перевірки")

    def _on_problem(self) -> None:
        self.failures += 1
        log.warning("Проблема з перевіркою (невдач поспіль: %d)", self.failures)
        if self.failures >= self.max_failures and not self.blind_sent:
            if notify(f"Монітор осліп: {self.failures} невдач поспіль. Перевір сервер і сторінку"):
                self.blind_sent = True
                log.info("Сигнал «монітор осліп» надіслано")

    def _heartbeat(self, now: float) -> None:
        if now - self.state["last_heartbeat"] >= self.heartbeat_seconds:
            if notify("Монітор працює"):
                self.state["last_heartbeat"] = now
                save_state(self.state_path, self.state)


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        log.warning("%s у .env не число, беру %s", name, default)
        return default


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Монітор сеансів у кінотеатрі")
    parser.add_argument(
        "--once", action="store_true", help="одна перевірка і вихід (для GitHub Actions)"
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler("monitor.log", encoding="utf-8"), logging.StreamHandler()],
    )
    url = os.getenv("WATCH_URL", "").strip()
    keyword = os.getenv("TITLE_KEYWORD", "").strip()
    if not url or not keyword:
        log.error("Не задано WATCH_URL або TITLE_KEYWORD")
        return 1

    state_path = Path(os.getenv("STATE_FILE", "state.json"))
    first_run = not state_path.exists()
    monitor = Monitor(
        url=url,
        keyword=keyword,
        max_failures=env_int("MAX_FAILURES", 5),
        state_path=state_path,
        heartbeat_seconds=env_int("HEARTBEAT_HOURS", 24) * 3600,
    )

    if monitor.done:
        log.info("Сповіщення вже надіслано раніше. Видали файл стану, щоб запустити знову")
        set_github_output("done", "true")
        return 0

    if args.once:
        if first_run:
            monitor.start()
        monitor.tick()
        if monitor.done:
            set_github_output("done", "true")
        return 0

    interval = env_int("CHECK_INTERVAL", 60)
    monitor.start()
    while not monitor.done:
        monitor.tick()
        if not monitor.done:
            time.sleep(interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())