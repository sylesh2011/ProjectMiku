"""Zepto in Project Miku: one Edge window, driven by Playwright, that keeps the owner's Zepto login on this PC.

The Settings tab of the Use page and her voice tool (zepto_mcp.py) both come through the routes at the bottom. It sets
the delivery area or picks a saved address, logs in with the owner's mobile number and OTP, searches, fills the cart,
and opens Zepto's payment screen.

Nothing is ordered without the owner's own confirmation. Her voice can put the UPI QR on screen (order_upi), which
orders nothing until he pays it with his own UPI app. Cash on delivery places the order at once, so it is for his click
on the Use page only: her voice tool has no such tool. The pay_* actions name the total he was shown, and are refused if
that has changed.

The login is the browser profile in brain/zepto_profile/ (gitignored). The number and the OTP are typed into Zepto's
own login box and are not stored or logged. Needs Playwright (brain/requirements-zepto.txt) and Microsoft Edge.
"""
from __future__ import annotations

import base64
import concurrent.futures
import importlib.util
import queue
import re
import threading
import time
from pathlib import Path
from urllib.parse import quote

SITE = "https://www.zepto.com"
PROFILE = Path(__file__).resolve().parent / "zepto_profile"
IDLE_CLOSE_S = 15 * 60
QR_SHOWN_S = 10 * 60             # a payment QR is taken off the screen after this
CARD = "[data-testid=product-card]"
CART_QTY = '[data-testid$="-cart-qty"]'
PHONE_BOX = "input[placeholder='Enter Phone Number']"
ADDRESS_BOX = "input[placeholder='Search a new address']"
SAVED = "[data-testid=address-item]"            # one saved address; its first line is its label
OTP_BOXES = ("input[autocomplete=one-time-code]:visible, input[inputmode=numeric]:visible, "
             "input[maxlength='1']:visible, input[type=tel]:visible, input[type=number]:visible")

PAY_WAYS = {"upi_qr": "Pay via QR Code", "cod": "Pay by Cash / UPI on delivery"}     # as Zepto's screen words them
PLACED = re.compile(r"order (is |has been )?(placed|confirmed)|order successful|payment successful", re.I)
# the QR is the square picture that was not there before the choice: mark what was, then look for a new one
MARK_JS = "() => document.querySelectorAll('img, canvas, svg').forEach(e => e.setAttribute('data-miku-old', ''))"
QR_JS = """() => {
    const square = [...document.querySelectorAll('img:not([data-miku-old]), canvas:not([data-miku-old]), svg:not([data-miku-old])')]
        .map(e => [e, e.getBoundingClientRect()])
        .filter(([e, r]) => r.width >= 140 && r.height >= 140 && Math.abs(r.width - r.height) <= 0.12 * r.width)
        .sort((a, b) => b[1].width - a[1].width)[0];
    if (!square) return false;
    square[0].setAttribute('data-miku-qr', '');
    return true;
}"""
CARDS_JS = """cards => cards.slice(0, 12).map(c => ({
    href: c.getAttribute('href') || '', name: (c.querySelector('img') || {}).alt || '',
    lines: c.innerText.split('\\n').map(s => s.trim()).filter(Boolean)}))"""
CART_JS = """() => [...document.querySelectorAll('[data-testid$="-cart-qty"]')].map(q => {
    let row = q;
    while (row && !row.querySelector('img')) row = row.parentElement;
    return row ? {name: row.querySelector('img').alt, qty: q.innerText.trim(),
                  lines: row.innerText.split('\\n').map(s => s.trim()).filter(Boolean)} : null;
}).filter(Boolean)"""


class ShopError(Exception):
    """A problem to tell the person in these words."""


# ── plain helpers (no browser) ──────────────────────────────────────

def mobile_number(text) -> str:
    """The ten digits of an Indian mobile number; +91, 0, spaces and dashes are allowed around them."""
    digits = re.sub(r"[\s()+-]", "", str(text or ""))
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise ShopError("That is not a 10-digit Indian mobile number.")
    return digits


def otp_code(text) -> str:
    code = str(text or "").strip()
    if not re.fullmatch(r"\d{4,8}", code):
        raise ShopError("The OTP is the 4 to 8 digits Zepto sent you.")
    return code


def parse_card(card: dict) -> dict:
    """{name, size, price, href} of a search result; price is "" when the card shows none."""
    lines = card.get("lines") or []
    name = card.get("name") or ""
    price = next((line for line in lines if re.fullmatch(r"₹\s?[\d,]+", line)), "")
    size = next((line for line in lines
                 if re.search(r"\d\s?(ml|l|ltr|g|gm|kg|pc|pcs|pack|unit|units)\b", line, re.I) and line != name), "")
    return {"name": name, "size": size, "price": price, "href": card.get("href") or ""}


def parse_cart_row(row: dict) -> dict:
    name, lines = row.get("name") or "", row.get("lines") or []
    if not name or re.search(r"\.(png|jpe?g|webp|avif)$", name, re.I):    # logged in, the picture's alt is a file name
        name = next((line for line in lines if not re.fullmatch(r"₹\s?[\d,.]+|\d+", line)), "")
    item = parse_card({"name": name, "lines": lines})
    return {"name": item["name"], "size": item["size"], "price": item["price"], "qty": int(row.get("qty") or 0)
            if str(row.get("qty") or "").isdigit() else 0}


SIZE_RE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?|half(?: a)?|one|a)\s?"
                     r"(millilitres?|ml|litres?|liters?|ltr|l|kilograms?|kilos?|kg|grams?|gms?|g)\b", re.I)


def amount(text: str):
    """(millilitres or grams, "ml" or "g") of the first size written in `text`; None without one."""
    found = SIZE_RE.search(text or "")
    if not found:
        return None
    number, unit = found.group(1).lower(), found.group(2).lower()
    value = 0.5 if number.startswith("half") else 1.0 if number in ("one", "a") else float(number)
    liquid = unit.startswith(("m", "l"))
    if unit.startswith(("l", "kg", "kilo")):
        value *= 1000
    return (round(value), "ml" if liquid else "g")


def split_size(query: str):
    """("toned milk", (500, "ml")) for "toned milk 500 ml": Zepto's search finds nothing with the size in it."""
    size = amount(query)
    name = " ".join(SIZE_RE.sub(" ", query or "").split()) if size else " ".join((query or "").split())
    name = re.sub(r"\s+of$|^of\s+", "", name, flags=re.I).strip()
    return (name, size) if name else (" ".join((query or "").split()), size)


def best_first(results: list, name: str, size=None) -> list:
    """Most of the asked words in the product's name first, then the asked size, else Zepto's own order:
    "Arokya toned milk" must not come out as Arokya full cream because that is listed first."""
    words = set(re.findall(r"\w+", name.lower()))

    def rank(item):
        named = set(re.findall(r"\w+", item["name"].lower()))
        return (-len(words & named), bool(size) and amount(item["size"]) != size)

    return sorted(results, key=rank)


def saved_index(labels: list, asked: str):
    """Which saved address is called `asked` ("Home", "my home address", "Work"); None when none is."""
    words = re.findall(r"\w+", (asked or "").lower())
    words = [w for w in words if w not in ("my", "the", "to", "address", "saved")] or ["home"]
    named = [" ".join(re.findall(r"\w+", label.lower())) for label in labels]
    wanted = " ".join(words)
    return next((i for i, label in enumerate(named) if label == wanted), None)


def bill_total(text: str) -> str:
    """The amount to pay as the cart's bill shows it, else the item total."""
    for label in ("To Pay", "Grand Total", "Item Total"):
        found = re.search(label + r"[^₹]{0,60}(₹\s?[\d,.]+)(?:\s*(₹\s?[\d,.]+))?", text or "", re.I)
        if found:                       # "₹120 ₹99": the struck-out amount comes first
            return found.group(2) or found.group(1)
    return ""


def plain_reason(error: BaseException) -> str:
    """The first line of a browser error without its numbers: Playwright's call log repeats what was typed."""
    first = (str(error).strip().splitlines() or [type(error).__name__])[0]
    return re.sub(r"\d{3,}", "…", first)[:160]


# ── the browser ─────────────────────────────────────────────────────

class Shop:
    """One browser window on one thread of its own (Playwright's sync API belongs to the thread that started it)."""

    def __init__(self, profile: Path = PROFILE, headless: bool = False):
        self.profile = Path(profile)
        self.headless = headless
        self.jobs: queue.Queue = queue.Queue()
        self.thread = None
        self.start_lock = threading.Lock()
        self.pw = self.context = self.page = None
        self.area_query = ""
        self.left_payment = False
        self.state = {"logged_in": None, "area": "", "items": [], "total": "", "otp_wanted": False, "checkout": None, "pay": None}

    @staticmethod
    def available() -> bool:
        return importlib.util.find_spec("playwright") is not None

    def submit(self, action: str, args: dict) -> concurrent.futures.Future:
        handler = getattr(self, "do_" + action, None) if re.fullmatch(r"[a-z_]+", action or "") else None
        if handler is None:
            raise ShopError("Unknown Zepto action.")
        if not self.available():
            raise ShopError("Zepto needs Playwright: envs\\brain\\Scripts\\python.exe -m pip install -r "
                            "brain\\requirements-zepto.txt")
        future: concurrent.futures.Future = concurrent.futures.Future()
        with self.start_lock:
            if self.thread is None or not self.thread.is_alive():
                self.thread = threading.Thread(target=self._work, name="zepto", daemon=True)
                self.thread.start()
        self.jobs.put((handler, args, future))
        return future

    def _work(self):
        used = time.monotonic()
        while True:
            try:
                handler, args, future = self.jobs.get(timeout=4 if self._awaiting() else 30)
            except queue.Empty:
                if self._awaiting():
                    self._look_for_order()
                    continue
                if self.context and not self.state["otp_wanted"] and time.monotonic() - used > IDLE_CLOSE_S:
                    self._close()
                continue
            try:
                future.set_result(handler(**args) or {})
            except ShopError as error:
                future.set_exception(error)
            except BaseException as error:  # a closed window, a changed page, no network
                if "closed" in str(error).lower():
                    self._close()
                print(f"[zepto] {handler.__name__[3:]} failed: {type(error).__name__}")
                future.set_exception(ShopError("Zepto did not respond as expected: " + plain_reason(error)))
            used = time.monotonic()

    def _awaiting(self) -> bool:
        """A QR is on screen and Zepto has not said the order is placed."""
        pay = self.state["pay"]
        if not pay or not pay.get("qr") or pay.get("ordered"):
            return False
        if time.time() - pay["id"] > QR_SHOWN_S:
            self.state["pay"] = None
            return False
        return True

    def _look_for_order(self):
        try:
            if self.page.get_by_text(PLACED).count():
                self.state["pay"] = {**self.state["pay"], "ordered": True}
        except Exception:                       # the window was closed: nothing to watch any more
            self.state["pay"] = None

    def _drop_pay(self):
        """Leaving the payment screen ends its QR; the "getting it" notice of order_upi stays."""
        if not (self.state["pay"] or {}).get("working"):
            self.state["pay"] = None

    def _close(self):
        for thing, how in ((self.context, "close"), (self.pw, "stop")):
            try:
                if thing:
                    getattr(thing, how)()
            except Exception:
                pass
        self.pw = self.context = self.page = None
        self.state.update(otp_wanted=False, checkout=None)
        self._drop_pay()

    def _window(self):
        if self.page is None or self.page.is_closed():
            self._close()
            from playwright.sync_api import sync_playwright
            self.pw = sync_playwright().start()
            try:
                self.context = self.pw.chromium.launch_persistent_context(
                    str(self.profile), channel="msedge", headless=self.headless,
                    viewport={"width": 1280, "height": 860})
            except Exception as error:
                self._close()
                raise ShopError("Could not open Microsoft Edge for Zepto: " + plain_reason(error)) from None
            self.context.set_default_timeout(8000)
            self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        return self.page

    def _open(self, path: str = "/"):
        page = self._window()
        self.state["checkout"] = None           # leaving the page closes its payment screen
        self._drop_pay()
        page.goto(SITE + path, wait_until="domcontentloaded", timeout=30000)
        page.locator("[data-testid=cart-btn]").first.wait_for(timeout=15000)
        try:                                    # clicks before the page is wired up do nothing
            page.wait_for_load_state("networkidle", timeout=4000)
        except Exception:
            pass
        self._read_header()
        return page

    def _read_header(self):
        address = self.page.locator("[data-testid=user-address]")
        text = address.first.inner_text().strip() if address.count() else ""
        self.state["area"] = "" if text.lower() == "select location" else text[:160]
        self.state["logged_in"] = self.page.locator("[data-testid=login-btn]").count() == 0

    def _result(self, **extra) -> dict:
        return {**self.state, **extra}

    # ── actions ──

    def do_open(self):
        self._open("/")
        return self._result()

    def do_login_start(self, phone=""):
        digits = mobile_number(phone)
        page = self._open("/")
        if self.state["logged_in"]:
            return self._result()
        page.locator("[data-testid=login-btn]").first.click()
        page.locator(PHONE_BOX).first.fill(digits)
        page.locator("button:has-text('Continue')").first.click()
        try:
            page.locator(PHONE_BOX).first.wait_for(state="hidden", timeout=10000)
        except Exception:
            raise ShopError("Zepto did not send an OTP. Look at the Zepto window for its message.") from None
        self.state["otp_wanted"] = True
        return self._result()

    def do_login_otp(self, code=""):
        code = otp_code(code)
        if not self.state["otp_wanted"] or self.page is None or self.page.is_closed():
            raise ShopError("Send the OTP first.")
        page = self.page
        boxes = page.locator(OTP_BOXES)
        if boxes.count():
            boxes.first.click()
        page.keyboard.type(code, delay=120)
        verify = page.locator("button:visible", has_text=re.compile(r"^\s*(verify|continue|submit)", re.I))
        page.wait_for_timeout(1500)
        if page.locator("[data-testid=login-btn]").count() and verify.count():
            try:
                verify.first.click(timeout=3000)
            except Exception:
                pass
        try:
            page.locator("[data-testid=login-btn]").first.wait_for(state="detached", timeout=20000)
        except Exception:
            raise ShopError("Zepto did not accept the code. Check the Zepto window, or send a new OTP.") from None
        self.state.update(otp_wanted=False, logged_in=True)
        try:                                    # deliver to Home, when the account has one saved
            self.do_use_address()
        except ShopError:
            pass
        return self._result()

    def do_use_address(self, label="Home"):
        """Deliver to an address saved in the Zepto account, chosen by its label."""
        page = self._open("/")
        if not self.state["logged_in"]:
            raise ShopError("Log in first: Use page, Settings, Zepto.")
        page.locator("[data-testid=user-address]").first.click()
        saved = page.locator(SAVED)
        try:
            saved.first.wait_for(timeout=8000)
        except Exception:
            raise ShopError("Your Zepto account has no saved address.") from None
        labels = [text.strip().split("\n")[0].strip() for text in saved.all_inner_texts()]
        index = saved_index(labels, label)
        if index is None:
            raise ShopError(f"No saved address is called “{label}”. Saved: {', '.join(labels)}.")
        saved.nth(index).click()
        page.wait_for_timeout(2000)
        confirm = page.locator("button:visible", has_text=re.compile("confirm", re.I))
        if confirm.count():
            confirm.first.click()
            page.wait_for_timeout(1500)
        self._read_header()
        return self._result(using=labels[index])

    def do_logout(self):
        page = self._open("/")
        page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
        self.context.clear_cookies()
        self.state.update(logged_in=False, area="", items=[], total="", otp_wanted=False)
        self._close()
        return self._result()

    def do_area_search(self, query=""):
        query = str(query or "").strip()[:120]
        if len(query) < 3:
            raise ShopError("Type your street or area and city.")
        page = self._open("/")
        page.locator("[data-testid=user-address]").first.click()
        page.locator(ADDRESS_BOX).first.fill(query)
        found = page.locator("[data-testid=address-search-item]")
        try:
            found.first.wait_for(timeout=10000)
        except Exception:
            raise ShopError("Zepto found no such place.") from None
        page.wait_for_timeout(700)
        self.area_query = query
        return self._result(results=[" ".join(t.split())[:200] for t in found.all_inner_texts()[:6]])

    def do_area_pick(self, index=0):
        found = None if self.page is None or self.page.is_closed() else \
            self.page.locator("[data-testid=address-search-item]")
        if found is None or not found.count():
            if not self.area_query:
                raise ShopError("Search for your area first.")
            self.do_area_search(self.area_query)
            found = self.page.locator("[data-testid=address-search-item]")
        found.nth(max(0, int(index))).click()
        self.page.wait_for_timeout(2000)
        confirm = self.page.locator("button:visible", has_text=re.compile("confirm", re.I))
        if confirm.count():
            confirm.first.click()
            self.page.wait_for_timeout(1500)
        self._read_header()
        if not self.state["area"]:
            raise ShopError("Zepto did not take that place. Finish choosing it in the Zepto window.")
        return self._result()

    def _search(self, query):
        query, size = split_size(str(query or "")[:80])
        if not query:
            raise ShopError("Say what to look for.")
        page = self._open("/search?query=" + quote(query))
        try:                                    # the page fills the saved area in along with the results
            page.locator(CARD).first.wait_for(timeout=10000)
        except Exception:
            pass
        self._read_header()
        if not self.state["area"] and self.state["logged_in"]:
            self.do_use_address()               # nothing chosen yet: his saved Home
            page = self._open("/search?query=" + quote(query))
            try:
                page.locator(CARD).first.wait_for(timeout=10000)
            except Exception:
                pass
            self._read_header()
        if not self.state["area"]:
            raise ShopError("Set the delivery area first: Use page, Settings, Zepto.")
        results = [parse_card(card) for card in page.locator(CARD).evaluate_all(CARDS_JS)]
        return best_first(results, query, size)

    def do_search(self, query=""):
        return self._result(results=[{k: v for k, v in item.items() if k != "href"} for item in self._search(query)[:6]])

    def _count(self) -> int:
        badge = self.page.locator("[data-testid=cart-items-number]")
        text = badge.first.inner_text().strip() if badge.count() else ""
        return int(text) if text.isdigit() else 0

    def do_add(self, query="", count=1, once=False):
        """`once`: make sure the cart has `count` of it, so that asking to order it again does not add it again."""
        wanted = max(1, min(int(count or 1), 10))
        results = self._search(query)
        for item in results[:4]:
            card = self.page.locator(f'{CARD}[href="{item["href"]}"]').first
            add = card.locator("button", has_text=re.compile(r"^\s*add\s*$", re.I))
            more = card.locator("button[aria-label='Increase quantity']")
            if not add.count() and not more.count():
                continue                        # out of stock
            first = card.inner_text().strip().split("\n")[0].strip()
            have = int(first) if once and more.count() and first.isdigit() else 0
            added = 0
            for _ in range(wanted - have):
                button = add if add.count() else more
                if not button.count():
                    break
                before = card.inner_text()
                button.first.click()
                self.page.wait_for_timeout(1200)
                if card.inner_text() == before:
                    break
                added += 1
            if not added and have < wanted:
                raise ShopError(f"Zepto did not add {item['name']}. It may need a choice in the Zepto window.")
            cart = self.do_cart()
            return {**cart, "added": {"name": item["name"], "size": item["size"], "price": item["price"],
                                      "count": added}}
        raise ShopError(f"Zepto has nothing in stock for “{query}” here.")

    def _cart_rows(self):
        page = self._open("/?cart=open")
        try:
            page.locator(CART_QTY).first.wait_for(timeout=5000)
        except Exception:
            pass                                # an empty cart has no rows
        return page, page.evaluate(CART_JS)

    def do_cart(self):
        page, rows = self._cart_rows()
        if not rows and self.left_payment:      # Zepto can show it empty for a moment after a payment screen
            page.wait_for_timeout(4000)
            page, rows = self._cart_rows()
        self.left_payment = False
        self.state["items"] = [parse_cart_row(row) for row in rows]
        self.state["total"] = bill_total(page.locator("body").inner_text()) if self.state["items"] else ""
        return self._result()

    def do_remove(self, name=""):
        wanted = " ".join(str(name or "").lower().split())
        self.do_cart()
        rows = self.state["items"]
        words = [w for w in wanted.split() if len(w) > 1]
        match = next((i for i, row in enumerate(rows) if wanted and wanted in row["name"].lower()), None)
        if match is None and words:
            match = next((i for i, row in enumerate(rows) if all(w in row["name"].lower() for w in words)), None)
        if match is None:
            raise ShopError(f"“{name}” is not in the cart.")
        gone = rows[match]["name"]
        for _ in range(rows[match]["qty"] or 1):
            qty = self.page.locator(CART_QTY).nth(match)
            qty.locator("xpath=preceding-sibling::button[1]").click()
            self.page.wait_for_timeout(1200)
        return {**self.do_cart(), "removed": gone}

    def do_show(self):
        if self.page is None or self.page.is_closed() or not self.state["checkout"]:
            self.do_cart()                      # an open payment screen stays as it is
        self.page.bring_to_front()
        return self._result()

    # ── paying: only ever on the owner's click (see the top of this file) ──

    def _picture(self, target=None) -> str:
        shot = (target or self.page).screenshot(type="jpeg", quality=80)
        return "data:image/jpeg;base64," + base64.b64encode(shot).decode("ascii")

    def do_checkout(self):
        """Press "Click to Pay" and say which ways to pay Zepto offers. Nothing is chosen, so nothing is ordered."""
        self.do_cart()
        if not self.state["logged_in"]:
            raise ShopError("Log in first.")
        if not self.state["items"]:
            raise ShopError("The cart is empty.")
        page = self.page
        button = page.locator("button:visible", has_text=re.compile("click to pay", re.I))
        label = button.first.inner_text() if button.count() else ""
        amount = re.search(r"₹\s?[\d,]+(\.\d+)?", label)
        if not amount or not float(re.sub(r"[^\d.]", "", amount.group(0))):    # ₹0 would not stop at a payment screen
            raise ShopError("Zepto is not asking for payment yet (address or stock?). Open the Zepto window.")
        button.first.click()
        options = page.get_by_text("Payment Options")
        passed_upsell = False
        for _ in range(30):
            page.wait_for_timeout(500)
            if options.count():
                break
            # Zepto may put a "Missed something?" box in between, with a "Click to Pay" of its own
            if not passed_upsell and page.get_by_text("Missed something").count() and button.count() > 1:
                page.wait_for_timeout(1000)
                button.last.click()
                passed_upsell = True
        else:
            raise ShopError("Zepto did not show the payment options. Check your Zepto orders before trying again.")
        page.wait_for_timeout(1500)
        ways = [key for key, words in PAY_WAYS.items() if page.get_by_text(words, exact=True).count()]
        self.state["checkout"] = {"total": amount.group(0), "ways": ways}
        return self._result()

    def _choose(self, way: str, total: str):
        checkout = self.state["checkout"]
        if not checkout or self.page is None or self.page.is_closed():
            raise ShopError("Press Checkout first.")
        if total != checkout["total"]:
            raise ShopError("The total has changed. Press Checkout again.")
        option = self.page.get_by_text(PAY_WAYS[way], exact=True)
        if way not in checkout["ways"] or not option.count():
            raise ShopError("Zepto does not offer that here. Press Checkout again.")
        option.first.click()

    def do_pay_qr(self, total=""):
        if self.page is not None and not self.page.is_closed():
            self.page.evaluate(MARK_JS)
        self._choose("upi_qr", total)
        self.left_payment = True
        page = self.page
        for attempt in range(2):
            try:
                page.wait_for_function(QR_JS, timeout=12000)
                page.wait_for_timeout(800)
                return self._qr_shown(qr=self._picture(page.locator("[data-miku-qr]").first))
            except Exception:
                ask = page.locator("button:visible", has_text=re.compile("(generate|show|view).{0,12}qr", re.I))
                if attempt or not ask.count():
                    break
                ask.first.click()
        return self._qr_shown(screen=self._picture())   # no QR found: show him what Zepto shows

    def _qr_shown(self, **picture):
        """Also kept in the state, for the Use page to put on screen whoever asked."""
        self.state["pay"] = {"id": time.time(), "total": (self.state["checkout"] or {}).get("total", ""),
                             "items": [f"{item['qty']} × {item['name']}" for item in self.state["items"]], **picture}
        return self._result(**picture)

    def do_order_upi(self, query="", count=1):
        """What she does for "order it": have it in the cart, open payment, put the UPI QR on screen. It orders
        nothing: that happens when he pays with his own UPI app."""
        self.state["pay"] = {"id": time.time(), "working": True}
        try:
            if self.left_payment:
                self.do_cart()                  # let the cart come back, or it would be added a second time
            if str(query or "").strip():
                self.do_add(query, count, once=True)
            self.do_checkout()
            if "upi_qr" not in self.state["checkout"]["ways"]:
                raise ShopError("Zepto offers no UPI QR for this cart.")
            return self.do_pay_qr(self.state["checkout"]["total"])
        except BaseException as error:
            why = str(error) if isinstance(error, ShopError) else "Zepto did not respond as expected."
            self.state["pay"] = {"id": time.time(), "error": why}
            raise

    def do_pay_cod(self, total=""):
        self._choose("cod", total)
        page = self.page
        page.wait_for_timeout(2500)
        confirm = page.locator("button:visible", has_text=re.compile("place order|confirm", re.I))
        if confirm.count():
            confirm.first.click()
        page.wait_for_timeout(6000)
        self.state["checkout"] = None
        return self._result(screen=self._picture(), ordered=bool(page.get_by_text(PLACED).count()))

    def do_pay_status(self):
        if self.page is None or self.page.is_closed():
            raise ShopError("The Zepto window is closed. Check your Zepto orders.")
        ordered = bool(self.page.get_by_text(PLACED).count())
        return self._result(screen=self._picture(), ordered=ordered)


SHOP = Shop()


# ── routes on the brain ─────────────────────────────────────────────

ARGS = {"open": (), "login_start": ("phone",), "login_otp": ("code",), "logout": (), "area_search": ("query",),
        "area_pick": ("index",), "use_address": ("label",), "search": ("query",), "add": ("query", "count"), "cart": (), "remove": ("name",),
        "show": (), "checkout": (), "pay_qr": ("total",), "pay_cod": ("total",), "pay_status": (), "order_upi": ("query", "count")}


def register(app, request, jsonify, shop: Shop = SHOP):
    @app.route("/api/build_f/zepto", methods=["GET"])
    def zepto_status():
        pay = shop.state.get("pay")
        if pay and time.time() - pay["id"] > QR_SHOWN_S:
            shop.state["pay"] = None
        return jsonify({"ok": True, "available": shop.available(), **shop.state})

    @app.route("/api/build_f/zepto", methods=["POST"])
    def zepto_action():
        """{action, ...its ARGS, wait?}. `wait` is how long to hold the answer (her voice tool must not be cut off and
        asked again, which would add things twice): past it the job carries on and the answer says so."""
        if request.headers.get("Origin") or request.headers.get("X-Build-F-Action") != "zepto":
            return jsonify({"ok": False, "error": "Use the Project Miku page for this action."}), 403
        value = request.get_json(silent=True) if request.is_json else None
        if not isinstance(value, dict) or value.get("action") not in ARGS:
            return jsonify({"ok": False, "error": "Unknown Zepto action."}), 400
        action = value["action"]
        try:
            wait = max(1.0, min(float(value.get("wait") or 90), 90.0))
            future = shop.submit(action, {key: value[key] for key in ARGS[action] if key in value})
            result = future.result(timeout=wait)
        except concurrent.futures.TimeoutError:
            return jsonify({"ok": True, "working": True, **shop.state})
        except ShopError as error:
            return jsonify({"ok": False, "error": str(error)}), 400
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "Those details are not right."}), 400
        return jsonify({"ok": True, **result})
