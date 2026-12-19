"""Zepto (brain/zepto.py, brain/zepto_mcp.py): reading what was asked and found, the routes' guard, and that
her voice tool cannot pay. No browser and no network."""
import asyncio
import concurrent.futures
import importlib.util
import json
import re
import subprocess
from pathlib import Path

import pytest
from flask import Flask, jsonify, request

import zepto

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("typed", ["9876543210", "+91 98765 43210", "098765-43210", "919876543210"])
def test_mobile_number_forms(typed):
    assert zepto.mobile_number(typed) == "9876543210"


@pytest.mark.parametrize("typed", ["", "12345", "1234567890", "98765432101234", "phone"])
def test_mobile_number_refused(typed):
    with pytest.raises(zepto.ShopError):
        zepto.mobile_number(typed)


def test_otp_is_digits_only():
    assert zepto.otp_code(" 123456 ") == "123456"
    with pytest.raises(zepto.ShopError):
        zepto.otp_code("12a456")


@pytest.mark.parametrize("asked, name, size", [
    ("toned milk 500 ml", "toned milk", (500, "ml")),
    ("1 litre of milk", "milk", (1000, "ml")),
    ("half a litre milk", "milk", (500, "ml")),
    ("amul butter 100g", "amul butter", (100, "g")),
    ("bread", "bread", None),
    ("a2 milk", "a2 milk", None),
    ("7 up", "7 up", None),
])
def test_size_is_taken_out_of_the_search(asked, name, size):
    assert zepto.split_size(asked) == (name, size)


def test_the_asked_words_beat_the_listing_order_then_the_size():
    found = [{"name": "Arokya Full Cream Fresh Milk", "size": "500 ml"},
             {"name": "Arokya Toned Fresh Milk", "size": "1 l"},
             {"name": "Arokya Toned Fresh Milk", "size": "500 ml"}]
    best = zepto.best_first(found, "Arokya toned milk", (500, "ml"))
    assert (best[0]["name"], best[0]["size"]) == ("Arokya Toned Fresh Milk", "500 ml")
    assert best[1]["size"] == "1 l"


@pytest.mark.parametrize("asked, index", [
    ("Home", 1), ("my home address", 1), ("", 1), ("work", 0), ("office", None)])
def test_a_saved_address_is_chosen_by_its_label(asked, index):
    assert zepto.saved_index(["Work", "Home"], asked) == index


def test_card_and_cart_row():
    card = zepto.parse_card({"name": "Heritage Toned Milk (Pouch)", "href": "/pn/x",
                             "lines": ["ADD", "₹34", "₹35", "Heritage Toned Milk (Pouch)", "450 ml"]})
    assert card == {"name": "Heritage Toned Milk (Pouch)", "size": "450 ml", "price": "₹34", "href": "/pn/x"}
    row = zepto.parse_cart_row({"name": "Bread", "qty": "2", "lines": ["Bread", "450 g", "2", "₹100"]})
    assert row == {"name": "Bread", "size": "450 g", "price": "₹100", "qty": 2}
    logged_in = zepto.parse_cart_row({"name": "5b48c67f-f704.png", "qty": "1", "lines": ["Toned Milk", "500 ml", "1", "₹32"]})
    assert logged_in == {"name": "Toned Milk", "size": "500 ml", "price": "₹32", "qty": 1}


def test_bill_total():
    assert zepto.bill_total("Bill Summary Item Total ₹32 Log in to see") == "₹32"
    assert zepto.bill_total("Item Total ₹120 Handling ₹5 To Pay ₹150 ₹125") == "₹125"
    assert zepto.bill_total("Your cart is empty") == ""


def test_a_browser_error_does_not_repeat_what_was_typed():
    error = RuntimeError('Locator.fill: Timeout 8000ms exceeded.\nCall log:\n - fill("9876543210")')
    assert "9876543210" not in zepto.plain_reason(error)


class FakeShop:
    state = {"logged_in": False, "area": "", "items": [], "total": "", "otp_wanted": False}

    def __init__(self):
        self.asked = []
        self.outcome = {"items": []}

    def available(self):
        return True

    def submit(self, action, args):
        self.asked.append((action, args))
        future = concurrent.futures.Future()
        if isinstance(self.outcome, Exception):
            future.set_exception(self.outcome)
        elif self.outcome is not None:
            future.set_result(self.outcome)
        return future


@pytest.fixture
def brain():
    app, shop = Flask(__name__), FakeShop()
    zepto.register(app, request, jsonify, shop)
    return app.test_client(), shop


def post(client, body, **headers):
    return client.post("/api/build_f/zepto", json=body, headers={"X-Build-F-Action": "zepto", **headers})


def test_route_takes_only_the_actions_own_arguments(brain):
    client, shop = brain
    assert post(client, {"action": "add", "query": "milk", "count": 2, "other": "x"}).status_code == 200
    assert shop.asked == [("add", {"query": "milk", "count": 2})]


def test_route_refuses_a_page_of_another_origin_and_unknown_actions(brain):
    client, shop = brain
    assert post(client, {"action": "cart"}, Origin="http://evil.example").status_code == 403
    assert client.post("/api/build_f/zepto", json={"action": "cart"}).status_code == 403
    for action in ("pay", "place_order", "_window", None):
        assert post(client, {"action": action}).status_code == 400
    assert shop.asked == []


def test_route_says_what_went_wrong_and_when_it_is_still_working(brain):
    client, shop = brain
    shop.outcome = zepto.ShopError("Set the delivery area first.")
    refused = post(client, {"action": "add", "query": "milk"})
    assert refused.status_code == 400 and refused.get_json()["error"] == "Set the delivery area first."
    shop.outcome = None                                     # never finishes
    assert post(client, {"action": "cart", "wait": 1}).get_json()["working"] is True


def test_every_route_action_has_a_handler():
    assert {name[3:] for name in dir(zepto.Shop) if name.startswith("do_")} == set(zepto.ARGS)


def test_paying_needs_the_payment_screen_and_the_total_that_was_shown(tmp_path):
    shop = zepto.Shop(profile=tmp_path)
    with pytest.raises(zepto.ShopError, match="Checkout first"):
        shop._choose("cod", "₹95")

    class Page:
        def is_closed(self):
            return False

        def get_by_text(self, *args, **kwargs):
            raise AssertionError("must not reach the page")

    shop.page = Page()
    shop.state["checkout"] = {"total": "₹95", "ways": ["cod"]}
    with pytest.raises(zepto.ShopError, match="total has changed"):
        shop._choose("cod", "₹60")


def test_her_voice_tool_has_no_way_to_place_an_order_by_itself():
    """It may show the UPI QR (he pays it on his phone); it never presses a pay or cash-on-delivery button itself."""
    source = (ROOT / "brain" / "zepto_mcp.py").read_text(encoding="utf-8")
    assert not re.findall(r'call\("(pay_\w+|checkout)"', source)


def test_a_failed_order_says_why_on_screen(tmp_path):
    shop = zepto.Shop(profile=tmp_path)

    def refuse(*args, **kwargs):
        raise zepto.ShopError("Out of stock.")

    shop.do_add = refuse
    with pytest.raises(zepto.ShopError):
        shop.do_order_upi("white monster")
    assert shop.state["pay"]["error"] == "Out of stock." and not shop._awaiting()


def test_her_tools_fill_and_read_the_cart_only():
    pytest.importorskip("mcp")
    import zepto_mcp
    tools = {tool.name for tool in asyncio.run(zepto_mcp.server.list_tools())}
    assert tools == {"add_to_cart", "order_with_upi", "deliver_to", "search_zepto", "view_cart", "remove_from_cart"}
    entry = json.loads((ROOT / "config" / "tools.example.json").read_text(encoding="utf-8"))["mcpServers"]["zepto"]
    assert set(entry["tools"]) == tools and entry["enabled"] is False and len(entry["persona_note"]) <= 600


def test_the_login_folder_is_not_committed():
    probe = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "brain/zepto_profile/Default/Cookies"])
    if probe.returncode == 128:
        pytest.skip("not a git checkout")
    assert probe.returncode == 0


def test_an_install_gets_the_zepto_tools_and_keeps_what_was_set(tmp_path):
    spec = importlib.util.spec_from_file_location("miku_finish", ROOT / "installer" / "finish.py")
    finish = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(finish)
    (tmp_path / "config").mkdir()
    example = (ROOT / "config" / "tools.example.json").read_text(encoding="utf-8-sig")
    (tmp_path / "config" / "tools.example.json").write_text(example, encoding="utf-8")
    live = tmp_path / "config" / "tools.json"
    finish.add_zepto(tmp_path)                      # a fresh install: only Zepto, switched on
    made = json.loads(live.read_text(encoding="utf-8"))
    assert made["enabled"] and list(made["mcpServers"]) == ["zepto"] and made["mcpServers"]["zepto"]["enabled"]
    made["mcpServers"]["zepto"]["enabled"] = False  # switched off by them: an update leaves it off
    live.write_text(json.dumps(made), encoding="utf-8")
    finish.add_zepto(tmp_path)
    assert json.loads(live.read_text(encoding="utf-8")) == made
