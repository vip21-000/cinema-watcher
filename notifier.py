import os

import requests
from dotenv import load_dotenv

load_dotenv()

TIMEOUT = (3.1, 10)


def send_to_chat(token: str, chat_id: str, text: str) -> bool:
    """Надсилає одне повідомлення в один чат. True лише якщо Telegram підтвердив (ok=true)."""
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        resp = requests.post(
            url, json={"chat_id": chat_id, "text": text}, timeout=TIMEOUT
        )
        data = resp.json()
    except (requests.exceptions.RequestException, ValueError) as e:
        # Не друкуємо e цілком: у тексті помилки є адреса із токеном.
        print(f"Telegram: помилка для чату {chat_id}: {type(e).__name__}")
        return False

    if isinstance(data, dict) and data.get("ok") is True:
        return True

    description = data.get("description") if isinstance(data, dict) else None
    print(f"Telegram: не доставлено в чат {chat_id}: {description}")
    return False


def notify(text: str) -> bool:
    """Надсилає text усім чатам з TELEGRAM_CHAT_IDS. True, якщо дійшло хоча б одному."""
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    chat_ids = [
        c.strip() for c in os.getenv("TELEGRAM_CHAT_IDS", "").split(",") if c.strip()
    ]
    if not token or not chat_ids:
        print("Telegram: не задано TELEGRAM_TOKEN або TELEGRAM_CHAT_IDS у .env")
        return False

    # Список, а не генератор: any() на генераторі зупинився б після першого успіху,
    # і решта чатів не отримала б повідомлення.
    results = [send_to_chat(token, chat_id, text) for chat_id in chat_ids]
    return any(results)
