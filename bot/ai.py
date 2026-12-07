"""Optional AI classifier using Groq.

It is called only when keyword matching finds nothing, for messages like
"kuch meetha chahiye birthday ke liye, chocolate wala". It returns intents and
menu item ids only. engine._validated() then drops anything that isn't a real
intent or menu item, and the reply is still written by code, never by the model.
Any failure (no key, timeout, bad JSON) returns None, so the customer just gets
the normal "didn't understand" reply.
"""

from __future__ import annotations

import json
from typing import Optional

import httpx

from . import config
from .engine import ALL_INTENTS
from .shop import Shop


def _system_prompt(shop: Shop) -> str:
    return (
        f"You classify WhatsApp messages sent to {shop.name}. Reply with JSON only, shaped like "
        '{"intents": [...], "items": [{"id": "...", "qty": 1}]}.\n'
        f"Allowed intents: {', '.join(ALL_INTENTS)}.\n"
        "Allowed item ids: " + ", ".join(f"{i.id} ({i.name})" for i in shop.items) + ".\n"
        "Use an item only if the customer clearly wants that product. If unsure, return empty lists. "
        "Messages may be in English, Urdu or Roman Urdu. Never invent item ids."
    )


def classify(text: str, shop: Shop) -> Optional[dict]:
    if not config.GROQ_API_KEY:
        return None
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
            json={"model": config.GROQ_MODEL, "temperature": 0, "max_tokens": 200,
                  "response_format": {"type": "json_object"},
                  "messages": [{"role": "system", "content": _system_prompt(shop)},
                               {"role": "user", "content": text[:500]}]},
            timeout=8,
        )
        response.raise_for_status()
        return json.loads(response.json()["choices"][0]["message"]["content"])
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        return None
