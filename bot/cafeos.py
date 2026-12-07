"""Talking to cafe-os: its live menu, and placing orders into it.

cafe-os is the source of truth. The bot shows its prices and options, and when
an order is placed cafe-os prices it again itself; the confirmation the
customer gets uses cafe-os's total, not the bot's.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Optional

import httpx

from . import config
from .engine import OrderRejected
from .shop import Group, Item, Option, Shop, auto_aliases, load_profile, profile_extras

MENU_TTL = 60  # seconds: a price or stock change in cafe-os reaches the bot within a minute


class ShopUnavailable(Exception):
    """No menu could be loaded from cafe-os (and none was loaded before)."""


def _headers() -> dict:
    return {"Authorization": f"Bearer {config.CAFE_OS_BOT_SECRET}"}


def _shop_from_menu(menu: dict, profile: dict) -> Shop:
    aliases = auto_aliases([m["name"] for m in menu["items"]])
    items = [Item(id=str(m["id"]), name=m["name"], price=int(m["priceCents"]), aliases=aliases[m["name"]],
                  groups=tuple(Group(id=str(g["id"]), name=g["name"], required=bool(g["isRequired"]),
                                     multiple=bool(g["allowsMultiple"]),
                                     options=tuple(Option(id=str(o["id"]), name=o["name"],
                                                          price=int(o["priceDeltaCents"])) for o in g["options"]))
                               for g in m["optionGroups"]))
             for m in menu["items"]]
    delivery = menu.get("delivery", {})
    return Shop(name=profile["name"], items=items, delivery_fee=int(delivery.get("feeCents", 0)),
                free_delivery_above=delivery.get("freeAboveCents"),
                currency_prefix=config.CURRENCY_PREFIX, decimals=2,
                info={k: profile[k] for k in ("hours", "location", "delivery", "payment")},
                voice=profile.get("voice", {}), **profile_extras(profile))


class CafeOsShop:
    """Keeps the latest cafe-os menu, refreshing it at most once a minute. If
    cafe-os can't be reached, the last menu keeps working until it can."""

    def __init__(self, profile_path: Path):
        self._profile = load_profile(profile_path)
        self._shop: Optional[Shop] = None
        self._loaded_at = 0.0
        self._lock = threading.Lock()

    def current(self) -> Shop:
        with self._lock:
            if self._shop is None or time.time() - self._loaded_at > MENU_TTL:
                try:
                    response = httpx.get(f"{config.CAFE_OS_URL}/api/bot/menu", headers=_headers(), timeout=8)
                    response.raise_for_status()
                    self._shop = _shop_from_menu(response.json(), self._profile)
                    self._loaded_at = time.time()
                except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
                    print(f"[cafe-os] menu refresh failed: {error}")
                    if self._shop is None:
                        raise ShopUnavailable(str(error)) from error
                    self._loaded_at = time.time() - MENU_TTL + 10  # try again in 10 seconds, not every message
            return self._shop


def place_order(customer: str, order: dict) -> dict:
    """Sends a confirmed order to cafe-os. Returns its number and cafe-os's own totals."""
    payload = {
        "externalRef": order["ref"],
        "customerName": order["name"],
        "customerPhone": customer,
        "deliveryAddress": order["address"],
        "note": order.get("note") or "",
        "lines": [{"menuItemId": int(line["item"]), "quantity": line["qty"],
                   "optionIds": [int(o) for o in line["options"]]} for line in order["lines"]],
    }
    try:
        response = httpx.post(f"{config.CAFE_OS_URL}/api/bot/orders", json=payload, headers=_headers(), timeout=10)
    except httpx.HTTPError as error:
        print(f"[cafe-os] order {order['ref']} not sent: {error}")
        raise OrderRejected(f"cafe-os unreachable: {error}", retryable=True) from error
    if response.status_code == 400:
        reason = response.json().get("error", "rejected")
        print(f"[cafe-os] order {order['ref']} rejected: {reason}")
        raise OrderRejected(reason, retryable=False)
    if response.status_code != 200:
        print(f"[cafe-os] order {order['ref']} failed: HTTP {response.status_code}")
        raise OrderRejected(f"cafe-os answered HTTP {response.status_code}", retryable=True)
    placed = response.json()["order"]
    return {"number": f"#{placed['id']}", "subtotal": placed["subtotalCents"],
            "delivery": placed["deliveryFeeCents"], "total": placed["totalCents"]}
