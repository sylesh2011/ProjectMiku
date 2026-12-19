"""Her Zepto tools: an MCP server (config/tools.json starts it) that asks the brain's /api/build_f/zepto, where the
one browser with the login lives (zepto.py). It fills the cart, reads it and can put the UPI payment QR on screen,
which orders nothing until he pays it himself. It has no other way to pay.

stdout belongs to the MCP protocol.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from mcp.server.fastmcp import FastMCP

WAIT_S = 15          # under tools.json's call_timeout_s: a call that times out is made again, and would add twice


def brain_url() -> str:
    return f"http://127.0.0.1:{os.getenv('HANE_PORT', '5202')}/api/build_f/zepto"


def call(action: str, **args) -> str:
    body = json.dumps({"action": action, "wait": WAIT_S, **args}).encode("utf-8")
    request = urllib.request.Request(brain_url(), data=body, method="POST",
                                     headers={"Content-Type": "application/json", "X-Build-F-Action": "zepto"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=WAIT_S + 3) as response:
            answer = json.load(response)
    except urllib.error.HTTPError as error:
        try:
            return json.dumps({"error": json.load(error).get("error", "Zepto refused.")}, ensure_ascii=False)
        except ValueError:
            return json.dumps({"error": f"Zepto failed (HTTP {error.code})."})
    except (OSError, ValueError):
        return json.dumps({"error": "Zepto did not answer in time; check the cart before trying again."})
    if answer.get("working") and action == "order_upi":
        return json.dumps({"note": "Getting the UPI QR; it will appear on his screen in a moment. Nothing is ordered "
                                   "until he pays it. Do not call again."})
    if answer.get("working"):
        return json.dumps({"note": "Zepto is still working on it; check the cart in a moment, do not repeat it."})
    # never the address itself: the answer goes to the language model, and the label is enough
    keep = {key: answer[key] for key in ("added", "removed", "results", "items", "total", "using") if key in answer}
    if action == "order_upi":
        keep["note"] = ("The UPI QR is on his screen. Nothing is ordered until he pays it with his UPI app."
                        if answer.get("qr") else "No QR could be read; his screen shows what Zepto shows.")
    if action in ("add", "cart", "remove"):
        keep["note"] = "Cart only: nothing is ordered until he pays himself."
        if answer.get("logged_in") is False:
            keep["login"] = "Not logged in yet: Use page, Settings, Zepto."
    return json.dumps(keep, ensure_ascii=False)


server = FastMCP("miku-zepto")


@server.tool()
def add_to_cart(item: str, count: int = 1) -> str:
    """Put something in the Zepto cart: searches for `item` (with its size if one was said, e.g. "toned milk 500 ml")
    and adds the first match in stock, `count` times. Says what was added and its price. Orders nothing."""
    return call("add", query=item, count=count)


@server.tool()
def order_with_upi(item: str = "", count: int = 1) -> str:
    """When he says ORDER something: puts it in the Zepto cart and shows the UPI payment QR for the whole cart on his
    screen. He confirms by paying with his UPI app; until then nothing is ordered. item: the shop's product name ("white
    monster" is "Monster Energy Ultra"); empty to pay for what is already in the cart."""
    return call("order_upi", query=item, count=count)


@server.tool()
def deliver_to(place: str = "Home") -> str:
    """Deliver to an address saved in his Zepto account, by its label: "Home", "Work"."""
    return call("use_address", label=place)


@server.tool()
def search_zepto(item: str) -> str:
    """Look up products and prices on Zepto without adding anything."""
    return call("search", query=item)


@server.tool()
def view_cart() -> str:
    """What is in the Zepto cart now, and the total."""
    return call("cart")


@server.tool()
def remove_from_cart(item: str) -> str:
    """Take one product (all of its count) out of the Zepto cart."""
    return call("remove", name=item)


if __name__ == "__main__":
    server.run(transport="stdio")
