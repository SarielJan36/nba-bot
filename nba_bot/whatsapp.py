"""Sending messages through the WhatsApp Cloud API (Meta).

Rule worth knowing: the bot may send free-form messages (text, buttons) only within 24 hours
of the user's last message. Outside that window only a pre-approved template is allowed;
see send_template()."""
from __future__ import annotations

import hashlib
import hmac
import logging

import requests

from . import config

log = logging.getLogger(__name__)

MAX_TEXT = 4000      # WhatsApp limit is 4096
MAX_BUTTON_BODY = 1024


def _post(payload: dict) -> dict:
    url = f"https://graph.facebook.com/{config.WA_API_VERSION}/{config.WA_PHONE_NUMBER_ID}/messages"
    payload = {"messaging_product": "whatsapp", **payload}
    r = requests.post(url, json=payload, headers={"Authorization": f"Bearer {config.WA_TOKEN}"}, timeout=20)
    if r.status_code >= 400:
        log.error("WhatsApp send failed %s: %s", r.status_code, r.text)
        r.raise_for_status()
    return r.json()


def split_text(text: str, limit: int = MAX_TEXT) -> list[str]:
    """Split on blank lines so a long message never cuts a game in half."""
    parts, cur = [], ""
    for block in text.split("\n\n"):
        if cur and len(cur) + 2 + len(block) > limit:
            parts.append(cur)
            cur = block
        else:
            cur = f"{cur}\n\n{block}" if cur else block
    if cur:
        parts.append(cur)
    return parts


class WhatsApp:
    """Real sender. The CLI swaps in a fake that prints to the terminal."""

    def text(self, to: str, body: str):
        for part in split_text(body):
            _post({"to": to, "type": "text", "text": {"body": part, "preview_url": False}})

    def buttons(self, to: str, body: str, buttons: list[tuple[str, str]]):
        """Up to 3 reply buttons: [(id, title<=20 chars)]."""
        if len(body) > MAX_BUTTON_BODY:
            self.text(to, body)
            body = "מה עכשיו?"
        _post({
            "to": to,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body},
                "action": {"buttons": [
                    {"type": "reply", "reply": {"id": bid, "title": title[:20]}} for bid, title in buttons[:3]
                ]},
            },
        })

    def template(self, to: str, games_count: int, top_game: str):
        """Morning opener used when the 24h window is closed.
        The template must exist in WhatsApp Manager (see README): body with {{1}} and {{2}},
        and one Quick Reply button whose text is 'הצג דירוג'."""
        _post({
            "to": to,
            "type": "template",
            "template": {
                "name": config.WA_TEMPLATE_NAME,
                "language": {"code": config.WA_TEMPLATE_LANG},
                "components": [{
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": str(games_count)},
                        {"type": "text", "text": top_game},
                    ],
                }],
            },
        })


def valid_signature(body: bytes, header: str | None) -> bool:
    """Checks X-Hub-Signature-256 so only Meta can call our webhook."""
    if not config.WA_APP_SECRET:
        log.warning("WA_APP_SECRET not set: webhook signature NOT verified")
        return True
    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(config.WA_APP_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))
