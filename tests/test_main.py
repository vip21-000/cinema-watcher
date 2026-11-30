import main


def make_monitor(tmp_path, max_failures=3, heartbeat_seconds=10**9):
    return main.Monitor(
        url="https://example.com/film",
        keyword="Месники",
        max_failures=max_failures,
        state_path=tmp_path / "state.json",
        heartbeat_seconds=heartbeat_seconds,
    )


def patch(monkeypatch, results, notify_ok=True):
    """results: список результатів check_once, по одному на кожен tick."""
    sent = []
    queue = list(results)
    monkeypatch.setattr(main, "check_once", lambda url, kw: queue.pop(0))

    def fake_notify(text):
        sent.append(text)
        return notify_ok

    monkeypatch.setattr(main, "notify", fake_notify)
    return sent


def test_check_once_problem_when_fetch_fails(monkeypatch):
    monkeypatch.setattr(main, "fetch_page", lambda url: None)
    assert main.check_once("u", "k") == main.PROBLEM


def test_check_once_problem_when_skeleton_missing(monkeypatch):
    monkeypatch.setattr(main, "fetch_page", lambda url: "<html></html>")
    monkeypatch.setattr(main, "page_is_ok", lambda html, kw: False)
    assert main.check_once("u", "k") == main.PROBLEM


def test_check_once_no_sessions_and_sessions(monkeypatch):
    monkeypatch.setattr(main, "fetch_page", lambda url: "<html></html>")
    monkeypatch.setattr(main, "page_is_ok", lambda html, kw: True)
    monkeypatch.setattr(main, "has_sessions", lambda html: False)
    assert main.check_once("u", "k") == main.NO_SESSIONS
    monkeypatch.setattr(main, "has_sessions", lambda html: True)
    assert main.check_once("u", "k") == main.SESSIONS


def test_no_sessions_sends_nothing(monkeypatch, tmp_path):
    sent = patch(monkeypatch, [main.NO_SESSIONS])
    monitor = make_monitor(tmp_path)
    monitor.tick()
    assert sent == []
    assert monitor.done is False


def test_sessions_notify_ok_marks_done_and_persists(monkeypatch, tmp_path):
    sent = patch(monkeypatch, [main.SESSIONS])
    monitor = make_monitor(tmp_path)
    monitor.tick()
    assert len(sent) == 1
    assert monitor.done is True
    assert make_monitor(tmp_path).done is True  # після перезапуску стан зберігся


def test_sessions_notify_fails_retries_next_tick(monkeypatch, tmp_path):
    sent = patch(monkeypatch, [main.SESSIONS, main.SESSIONS], notify_ok=False)
    monitor = make_monitor(tmp_path)
    monitor.tick()
    assert monitor.done is False
    monitor.tick()
    assert len(sent) == 2
    assert make_monitor(tmp_path).done is False


def test_blind_alert_sent_once_and_reset_after_recovery(monkeypatch, tmp_path):
    P, N = main.PROBLEM, main.NO_SESSIONS
    sent = patch(monkeypatch, [P, P, P, P, P, N, P, P, P])
    monitor = make_monitor(tmp_path, max_failures=3)
    for _ in range(5):
        monitor.tick()
    assert len(sent) == 1 and "осліп" in sent[0]  # лише одне, хоч невдач 5
    monitor.tick()  # сторінка повернулась
    for _ in range(3):
        monitor.tick()
    assert len(sent) == 2  # після відновлення знову можна одне нове


def test_blind_alert_retried_if_notify_failed(monkeypatch, tmp_path):
    P = main.PROBLEM
    sent = patch(monkeypatch, [P, P, P, P], notify_ok=False)
    monitor = make_monitor(tmp_path, max_failures=2)
    for _ in range(4):
        monitor.tick()
    assert len(sent) == 3  # спроби на 2-й, 3-й і 4-й невдачі, бо не доставилось


def test_unexpected_error_counts_as_problem(monkeypatch, tmp_path):
    sent = patch(monkeypatch, [])

    def boom(url, kw):
        raise RuntimeError("boom")

    monkeypatch.setattr(main, "check_once", boom)
    monitor = make_monitor(tmp_path, max_failures=1)
    monitor.tick()
    assert monitor.failures == 1
    assert len(sent) == 1


def test_heartbeat_after_interval(monkeypatch, tmp_path):
    sent = patch(monkeypatch, [main.NO_SESSIONS, main.NO_SESSIONS])
    monitor = make_monitor(tmp_path, heartbeat_seconds=100)
    start = monitor.state["last_heartbeat"]
    monitor.tick(now=start + 50)
    assert sent == []
    monitor.tick(now=start + 150)
    assert sent == ["Монітор працює"]