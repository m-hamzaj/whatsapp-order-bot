"""The cafe-os connection, with cafe-os's HTTP answers faked (no server needed)."""

from pathlib import Path

import httpx
import pytest

from bot import cafeos, config
from bot.engine import OrderRejected

PROFILE = Path(__file__).resolve().parent.parent / "bot" / "cafe.json"
MENU = {
    "items": [
        {"id": 3, "name": "Latte", "category": "Coffee", "priceCents": 400, "optionGroups": [
            {"id": 9, "name": "Milk", "isRequired": True, "allowsMultiple": False,
             "options": [{"id": 21, "name": "Whole", "priceDeltaCents": 0},
                         {"id": 22, "name": "Oat", "priceDeltaCents": 50}]}]},
        {"id": 7, "name": "Blueberry Muffin", "category": "Pastries", "priceCents": 325, "optionGroups": []},
    ],
    "delivery": {"feeCents": 150, "freeAboveCents": 2000},
}


class Resp:
    def __init__(self, status: int, data: dict):
        self.status_code, self._data = status, data

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            request = httpx.Request("GET", "http://cafe")
            raise httpx.HTTPStatusError("bad", request=request, response=httpx.Response(self.status_code, request=request))


@pytest.fixture(autouse=True)
def cafe_settings(monkeypatch):
    monkeypatch.setattr(config, "CAFE_OS_URL", "http://cafe.test")
    monkeypatch.setattr(config, "CAFE_OS_BOT_SECRET", "s3cret")
    monkeypatch.setattr(config, "CURRENCY_PREFIX", "$")


def test_menu_becomes_a_shop_with_options_aliases_and_delivery(monkeypatch):
    seen = []
    monkeypatch.setattr(cafeos.httpx, "get", lambda url, **kw: seen.append((url, kw["headers"])) or Resp(200, MENU))
    shop = cafeos.CafeOsShop(PROFILE).current()
    assert seen == [("http://cafe.test/api/bot/menu", {"Authorization": "Bearer s3cret"})]
    assert [i.name for i in shop.items] == ["Latte", "Blueberry Muffin"]
    assert shop.items[0].groups[0].options[1].name == "Oat" and shop.items[0].groups[0].required
    assert shop.find_items("2 muffins") == {"7": 2}
    assert shop.money(325) == "$3.25" and shop.delivery_for(1999) == 150 and shop.delivery_for(2000) == 0
    assert shop.name == "RUST Coffee Shop" and shop.languages == ("en",) and shop.emoji == "☕"


def test_menu_is_cached_then_refreshed(monkeypatch):
    calls = []
    monkeypatch.setattr(cafeos.httpx, "get", lambda url, **kw: calls.append(1) or Resp(200, MENU))
    source = cafeos.CafeOsShop(PROFILE)
    source.current(); source.current()
    assert len(calls) == 1
    source._loaded_at -= cafeos.MENU_TTL + 1
    source.current()
    assert len(calls) == 2


def test_last_menu_keeps_working_when_cafe_os_goes_down(monkeypatch):
    monkeypatch.setattr(cafeos.httpx, "get", lambda url, **kw: Resp(200, MENU))
    source = cafeos.CafeOsShop(PROFILE)
    first = source.current()
    source._loaded_at -= cafeos.MENU_TTL + 1

    def down(url, **kw):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(cafeos.httpx, "get", down)
    assert source.current() is first


def test_no_menu_at_all_raises_shop_unavailable(monkeypatch):
    monkeypatch.setattr(cafeos.httpx, "get", lambda url, **kw: Resp(401, {"error": "Not allowed."}))
    with pytest.raises(cafeos.ShopUnavailable):
        cafeos.CafeOsShop(PROFILE).current()


ORDER = {"ref": "a" * 32, "name": "Hina", "address": "House 5, Johar Town, Lahore", "note": "extra hot",
         "lines": [{"item": "3", "qty": 2, "options": ("22",)}]}


def test_place_order_sends_ids_and_returns_cafe_totals(monkeypatch):
    sent = []

    def post(url, json, headers, timeout):
        sent.append((url, json, headers))
        return Resp(200, {"order": {"id": 41, "subtotalCents": 900, "deliveryFeeCents": 150, "totalCents": 1050}})

    monkeypatch.setattr(cafeos.httpx, "post", post)
    placed = cafeos.place_order("923001234567", ORDER)
    url, payload, headers = sent[0]
    assert url == "http://cafe.test/api/bot/orders" and headers == {"Authorization": "Bearer s3cret"}
    assert payload == {"externalRef": "a" * 32, "customerName": "Hina", "customerPhone": "923001234567",
                       "deliveryAddress": "House 5, Johar Town, Lahore", "note": "extra hot",
                       "lines": [{"menuItemId": 3, "quantity": 2, "optionIds": [22]}]}
    assert placed == {"number": "#41", "subtotal": 900, "delivery": 150, "total": 1050}


@pytest.mark.parametrize("answer, retryable", [
    (Resp(400, {"error": "Latte needs a choice for Milk."}), False),  # the order itself is wrong
    (Resp(500, {}), True),                                              # cafe-os had a problem
    (Resp(401, {"error": "Not allowed."}), True),                        # misconfigured key: not the customer's fault
])
def test_place_order_errors(monkeypatch, answer, retryable):
    monkeypatch.setattr(cafeos.httpx, "post", lambda *a, **kw: answer)
    with pytest.raises(OrderRejected) as error:
        cafeos.place_order("923001234567", ORDER)
    assert error.value.retryable is retryable


def test_place_order_when_cafe_os_is_unreachable(monkeypatch):
    def down(*a, **kw):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(cafeos.httpx, "post", down)
    with pytest.raises(OrderRejected) as error:
        cafeos.place_order("923001234567", ORDER)
    assert error.value.retryable
