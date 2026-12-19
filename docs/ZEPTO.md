# Zepto

The installer switches the Zepto tools on; turn them off on the Tools page. She can put things in your Zepto cart and, when you say "order", show the UPI payment QR. Nothing is ordered until you
pay it with your own UPI app. Cash on delivery takes your click on the panel.

## Set up (on the PC she runs on)

1. Install the browser library once: `envs\brain\Scripts\python.exe -m pip install -r brain\requirements-zepto.txt`
   (it drives the Microsoft Edge the PC already has).
2. Copy the `zepto` entry of `config/tools.example.json` into `config/tools.json`, set `"enabled": true`, keep
   helpers switched on, and restart her.
3. Use page → **Settings** → **Zepto**: log in with your mobile number and the OTP. She then delivers to the address
   saved as **Home** in your account; without a login, find your delivery area there instead.

## Use

"Order a white Monster" puts it in the cart and the QR on screen (for everything in the cart). "Add toned milk 500 ml
to my cart", "what's in my cart?", "take the bread out". The panel lists the cart. To pay, press
**Checkout**, then **UPI: show the QR** (scan it with your UPI app) or **Cash on delivery** (asks once more, then
places the order). **Open in Zepto window** shows Zepto itself for anything else.

## Good to know

- The login is a browser profile in `brain/zepto_profile/` on this PC (gitignored). It lasts until Zepto ends the
  session; **Forget my Zepto login** clears it. Your number and OTP are not stored or logged.
- A real Edge window opens while she works and closes after 15 quiet minutes.
- This drives Zepto's website. A site redesign can break it, and Zepto's terms may not allow automated use.
