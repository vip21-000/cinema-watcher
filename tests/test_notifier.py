import requests

import notifier

TOKEN = "123456:SECRET-TOKEN"


class FakeResponse:
    def __init__(self, payload=None, bad_json=False):
        self._payload = payload
        self._bad_json = bad_json

    def json(self):
        if self._bad_json:
            raise ValueError("not json")
        return self._payload


def set_env(monkeypatch, token=TOKEN, chat_ids="111,222"):
    monkeypatch.setenv("TELEGRAM_TOKEN", token)
    monkeypatch.setenv("TELEGRAM_CHAT_IDS", chat_ids)


def test_notify_success_sends_to_all_chats(monkeypatch):
    set_env(monkeypatch, chat_ids="111, 222,")
    sent = []

    def fake_post(url, json, timeout):
        sent.append(json["chat_id"])
        return FakeResponse({"ok": True})

    monkeypatch.setattr(notifier.requests, "post", fake_post)
    assert notifier.notify("hi") is True
    assert sent == ["111", "222"]


def test_notify_true_if_at_least_one_delivered(monkeypatch):
    set_env(monkeypatch)

    def fake_post(url, json, timeout):
        if json["chat_id"] == "111":
            return FakeResponse({"ok": True})
        return FakeResponse({"ok": False, "description": "Forbidden: bot was blocked"})

    monkeypatch.setattr(notifier.requests, "post", fake_post)
    assert notifier.notify("hi") is True


def test_notify_false_if_telegram_says_not_ok(monkeypatch):
    set_env(monkeypatch, chat_ids="111")
    monkeypatch.setattr(
        notifier.requests,
        "post",
        lambda *a, **k: FakeResponse({"ok": False, "description": "Unauthorized"}),
    )
    assert notifier.notify("hi") is False


def test_notify_false_on_network_error_and_hides_token(monkeypatch, capsys):
    set_env(monkeypatch, chat_ids="111")

    def fake_post(*args, **kwargs):
        raise requests.exceptions.ConnectionError(f"failed for bot{TOKEN}")

    monkeypatch.setattr(notifier.requests, "post", fake_post)
    assert notifier.notify("hi") is False
    assert TOKEN not in capsys.readouterr().out


def test_notify_false_on_non_json_response(monkeypatch):
    set_env(monkeypatch, chat_ids="111")
    monkeypatch.setattr(
        notifier.requests, "post", lambda *a, **k: FakeResponse(bad_json=True)
    )
    assert notifier.notify("hi") is False


def test_notify_false_without_config(monkeypatch):
    monkeypatch.setenv("TELEGRAM_TOKEN", "")
    monkeypatch.setenv("TELEGRAM_CHAT_IDS", "")
    assert notifier.notify("hi") is False