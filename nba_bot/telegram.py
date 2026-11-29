"""Sending messages through a Telegram bot (free, no business verification, no 24h window).

Same interface as WhatsApp (text / buttons / template), so bot.py does not care which one is used.
The user's "phone" in the database is simply their Telegram chat id."""
from __future__ import annotations

import logging
import time

import requests

from . import config
from .whatsapp import split_text

log = logging.getLogger(__name__)

MAX_TEXT = 4000  # Telegram limit is 4096


class TelegramError(RuntimeError):
    """Raised instead of requests' errors, whose text contains the URL (and so the bot token)."""


def _call(method: str, payload: dict, timeout: int = 20) -> dict:
    try:
        r = requests.post(f"https://api.telegram.org/bot{config.TG_TOKEN}/{method}", json=payload, timeout=timeout)
    except requests.RequestException as e:
        raise TelegramError(f"Telegram {method}: {type(e).__name__}") from None
    if r.status_code >= 400:
        log.error("Telegram %s failed %s: %s", method, r.status_code, r.text)
        raise TelegramError(f"Telegram {method} failed {r.status_code}")
    return r.json()


def _send(chat_id: str, text: str, keyboard: list[tuple[str, str]] | None = None):
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown",
               "link_preview_options": {"is_disabled": True}}
    if keyboard:
        payload["reply_markup"] = {"inline_keyboard": [[{"text": title, "callback_data": bid}] for bid, title in keyboard]}
    try:
        _call("sendMessage", payload)
    except TelegramError:
        # Usually a Markdown problem (e.g. "_" inside a link). Send it again as plain text.
        payload.pop("parse_mode")
        _call("sendMessage", payload)


class Telegram:
    has_24h_window = False  # Telegram may message the user any time, for free

    def text(self, to: str, body: str):
        for part in split_text(body, MAX_TEXT):
            _send(to, part)

    def buttons(self, to: str, body: str, buttons: list[tuple[str, str]]):
        parts = split_text(body, MAX_TEXT)
        for part in parts[:-1]:
            _send(to, part)
        _send(to, parts[-1], buttons)

    def template(self, to: str, games_count: int, top_game: str):
        """Not needed on Telegram (no 24h window); kept so the interface matches WhatsApp."""
        self.text(to, f"בוקר טוב! 🏀 {games_count} משחקים הלילה. כתוב *דירוג*.")


def incoming(update: dict):
    """Yield (update_id, chat_id, text) for a typed message or a tapped button."""
    uid = str(update.get("update_id", ""))
    if "message" in update:
        m = update["message"]
        yield uid, str(m["chat"]["id"]), m.get("text") or "עזרה"
    elif "callback_query" in update:
        q = update["callback_query"]
        try:  # stop the little loading clock on the button
            _call("answerCallbackQuery", {"callback_query_id": q["id"]})
        except Exception:
            pass
        yield uid, str(q["message"]["chat"]["id"]), q.get("data", "")


def poll_forever(on_message):
    """Asks Telegram for new messages in a loop (long polling), so no public URL or webhook is needed.
    on_message(update_id, chat_id, text) is called for each one. Runs in a background thread."""
    try:
        _call("deleteWebhook", {})  # polling and a webhook cannot both be on
    except Exception:
        log.exception("deleteWebhook failed")
    offset = None
    while True:
        try:
            res = _call("getUpdates", {"timeout": 50, "offset": offset,
                                       "allowed_updates": ["message", "callback_query"]}, timeout=70)
            for update in res.get("result", []):
                offset = update["update_id"] + 1
                for update_id, chat_id, text in incoming(update):
                    on_message(update_id, chat_id, text)
        except Exception as e:
            log.warning("Telegram polling error (%s), retrying in 10s", e)
            time.sleep(10)
