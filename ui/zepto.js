/* Use page → Settings → Zepto: delivery area, login with mobile number and OTP, and the cart (brain/zepto.py).
   The number and the OTP are sent once and cleared; nothing here keeps them. The pay buttons are for a click: her
   voice tool cannot reach them, and cash on delivery asks a second time. */
(() => {
  const card = document.getElementById("zeptoCard");
  if (!card) return;
  const $ = (id) => document.getElementById(id);
  const buttons = () => card.querySelectorAll("button");
  let busy = false;

  const make = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  };

  const say = (text, bad) => {
    $("zpStatus").textContent = text;
    $("zpStatus").classList.toggle("bad", !!bad);
  };

  function show(state) {
    const where = state.area ? "Delivering to " + state.area : "No delivery area set yet";
    const who = state.logged_in === true ? "logged in" : state.logged_in === false ? "not logged in" : "login not checked";
    // nothing read yet since she started: the login and area are still in the browser's profile
    say(state.logged_in === null && !state.area ? "Press Refresh cart to check your area and login." : where + " · " + who);
    $("zpLogin").hidden = state.logged_in === true;
    $("zpLogoutBtn").hidden = state.logged_in !== true;
    $("zpHomeBtn").hidden = state.logged_in !== true;
    $("zpOtpRow").hidden = !state.otp_wanted;
    const cart = $("zpCart");
    cart.textContent = "";
    for (const item of state.items || []) {
      const row = make("div", "u-zp-row");
      const text = make("span", "", item.name);
      text.append(make("small", "", [item.size, "× " + item.qty, item.price].filter(Boolean).join(" · ")));
      const remove = make("button", "u-btn", "Remove");
      remove.type = "button";
      remove.addEventListener("click", () => act("remove", { name: item.name }, "Removing…"));
      row.append(text, remove);
      cart.append(row);
    }
    if (state.total) cart.append(make("div", "u-zp-total", "Total " + state.total));
    $("zpPayBtn").hidden = !(state.logged_in === true && (state.items || []).length);
    showPay(state.checkout);
  }

  const button = (label, run) => {
    const node = make("button", "u-btn", label);
    node.type = "button";
    node.addEventListener("click", run);
    return node;
  };

  // the two ways to pay, once Zepto's payment screen is open
  function showPay(checkout) {
    const box = $("zpPay");
    box.textContent = "";
    if (!checkout) return;
    const total = checkout.total;
    box.append(make("div", "u-zp-total", "To pay " + total));
    if (checkout.ways.includes("upi_qr")) {
      box.append(button("UPI: show the QR", async () => paid(await act("pay_qr", { total }, "Getting the QR…"))));
    }
    if (checkout.ways.includes("cod")) {
      const cod = button("Cash on delivery", () => {
        const sure = button("Yes, place the order: " + total + ", pay on delivery",
          async () => paid(await act("pay_cod", { total }, "Placing the order…")));
        const no = button("Cancel", () => showPay(checkout));
        sure.classList.add("u-zp-place");
        cod.replaceWith(sure, no);
      });
      box.append(cod);
    }
    if (!checkout.ways.length) box.append(make("p", "u-zp-note", "Zepto offers neither here: use the Zepto window."));
  }

  // what came back from paying: the QR, or a picture of Zepto's screen
  function paid(state) {
    if (!state) return;
    const box = $("zpPaid");
    box.textContent = "";
    if (state.ordered) box.append(make("div", "u-zp-total", "Zepto says the order is placed."));
    if (state.qr) box.append(make("p", "u-zp-note", "Scan with your UPI app. Paying places a real order."));
    else if (!state.ordered) box.append(make("p", "u-zp-note", "This is what Zepto shows. Check your Zepto orders before paying again."));
    const picture = make("img", state.qr ? "u-zp-qr" : "u-zp-screen");
    picture.alt = state.qr ? "UPI QR code" : "The Zepto window";
    picture.src = state.qr || state.screen;
    box.append(picture);
    if (!state.ordered) box.append(button("Check payment", async () => paid(await act("pay_status", {}, "Looking…"))));
  }

  async function call(payload) {
    const options = payload ? {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Build-F-Action": "zepto" },
      body: JSON.stringify(payload),
    } : {};
    const response = await fetch("/api/build_f/zepto", options);
    const state = await response.json().catch(() => null);
    if (!response.ok || !state) {
      const detail = state && state.detail;
      throw new Error((detail && detail.message) || (typeof detail === "string" && detail) || "HTTP " + response.status);
    }
    return state;
  }

  async function act(action, args, working) {
    if (busy) return null;
    busy = true;
    buttons().forEach((b) => { b.disabled = true; });
    say(working);
    try {
      const state = await call({ action, ...args });
      if (state.working) say("Zepto is slow; press Refresh cart in a moment.");
      else show(state);
      return state;
    } catch (error) {
      say(error.message, true);
      return null;
    } finally {
      busy = false;
      buttons().forEach((b) => { b.disabled = false; });
    }
  }

  function listPlaces(results) {
    const list = $("zpAreaList");
    list.textContent = "";
    (results || []).forEach((place, index) => {
      const pick = make("button", "u-btn u-zp-place", place);
      pick.type = "button";
      pick.addEventListener("click", async () => {
        if (await act("area_pick", { index }, "Setting your area…")) list.textContent = "";
      });
      list.append(pick);
    });
  }

  $("zpAreaBtn").addEventListener("click", async () => {
    const state = await act("area_search", { query: $("zpArea").value }, "Looking for that place…");
    if (state) listPlaces(state.results);
  });
  $("zpOtpBtn").addEventListener("click", async () => {
    const phone = $("zpPhone").value;
    const state = await act("login_start", { phone }, "Asking Zepto for an OTP…");
    if (state) { $("zpPhone").value = ""; if (state.otp_wanted) $("zpOtp").focus(); }
  });
  $("zpLoginBtn").addEventListener("click", async () => {
    const code = $("zpOtp").value;
    $("zpOtp").value = "";
    await act("login_otp", { code }, "Logging in…");
  });
  $("zpHomeBtn").addEventListener("click", () => act("use_address", { label: "Home" }, "Choosing your Home address…"));
  $("zpLogoutBtn").addEventListener("click", () => act("logout", {}, "Forgetting your login…"));
  $("zpPayBtn").addEventListener("click", () => { $("zpPaid").textContent = ""; act("checkout", {}, "Opening Zepto's payment options…"); });
  $("zpCartBtn").addEventListener("click", () => act("cart", {}, "Reading the cart…"));
  $("zpShowBtn").addEventListener("click", () => act("show", {}, "Opening the Zepto window…"));
  for (const [input, button] of [["zpArea", "zpAreaBtn"], ["zpPhone", "zpOtpBtn"], ["zpOtp", "zpLoginBtn"]]) {
    $(input).addEventListener("keydown", (event) => { if (event.key === "Enter") $(button).click(); });
  }

  // the QR she (or the panel) asked for, on screen wherever the page is scrolled
  let overlay = null, seen = 0, shownAs = "";
  function popup(pay) {
    const key = pay && pay.id !== seen ? [pay.id, !!pay.working, !!pay.ordered].join() : "";
    if (key === shownAs) return;                // nothing new: leave the picture as it is
    shownAs = key;
    if (overlay) { overlay.remove(); overlay = null; }
    if (!key) return;
    overlay = make("div", "u-zp-pop");
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-label", "Zepto payment");
    if (pay.working) overlay.append(make("strong", "", "Getting your UPI QR…"));
    else if (pay.error) overlay.append(make("strong", "", "No QR"), make("p", "u-zp-note", pay.error));
    else if (pay.ordered) overlay.append(make("strong", "", "Zepto says your order is placed."));
    else {
      overlay.append(make("strong", "", (pay.qr ? "Scan to pay " : "To pay ") + pay.total));
      overlay.append(make("p", "u-zp-note", (pay.items || []).join(", ")));
      const picture = make("img", pay.qr ? "u-zp-qr" : "u-zp-screen");
      picture.alt = pay.qr ? "UPI QR code" : "The Zepto window";
      picture.src = pay.qr || pay.screen;
      overlay.append(picture, make("p", "u-zp-note", "Nothing is ordered until you pay in your UPI app."));
    }
    overlay.append(button("Close", () => { seen = pay.id; popup(null); }));
    document.body.append(overlay);
  }
  setInterval(() => {
    if (card.hidden || document.hidden) return;
    call().then((state) => popup(state.pay)).catch(() => {});
  }, 3000);

  // refused (another device) or a brain without it: the card stays hidden
  const load = () => call().then((state) => {
    if (!state.available) return;
    card.hidden = false;
    show(state);
  }).catch(() => {});
  load();
  // what her voice tool did meanwhile shows when the tab is opened
  document.getElementById("t-set").addEventListener("click", () => { if (!busy) load(); });
})();
