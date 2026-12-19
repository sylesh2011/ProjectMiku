/* Liquid glass, the two things a stylesheet cannot do (the material itself is glass.css): a wallpaper behind every
   page for the glass to show, and a lens at the rim of the floating controls, which bends what is behind them.
   Loaded last on each page, after the top bar exists. The desktop pet is left alone. */
(() => {
  "use strict";
  const root = document.documentElement;
  if (new URLSearchParams(location.search).has("pet")) return;
  root.classList.add("glass");

  // ── wallpaper: the stage picture (the Use page's own, so a new one shows at once), or soft colour ──
  const wall = document.createElement("div");
  wall.className = "lg-wall lg-plain";
  wall.setAttribute("aria-hidden", "true");
  document.body.appendChild(wall);
  const show = (image) => {
    wall.style.backgroundImage = image;
    wall.classList.toggle("lg-plain", !image);
  };
  const stageBg = document.getElementById("stageBg");
  if (stageBg) {
    const mirror = () => show(stageBg.style.backgroundImage);
    new MutationObserver(mirror).observe(stageBg, { attributes: true, attributeFilter: ["style"] });
    mirror();
  } else {
    wall.classList.add("lg-reading");
    fetch("/api/stage").then((r) => r.json())
      .then((state) => show(state.background ? `url("${state.background}")` : ""))
      .catch(() => {});
  }

  // ── the lens: only Chromium draws an SVG filter as a backdrop; elsewhere the frosted pane stays ──
  const brands = (navigator.userAgentData && navigator.userAgentData.brands) || [];
  if (!brands.some((b) => b.brand === "Chromium")) return;
  if (window.matchMedia("(prefers-reduced-transparency: reduce)").matches) return;

  const SVG = "http://www.w3.org/2000/svg";
  const defs = document.createElementNS(SVG, "svg");
  defs.setAttribute("class", "lg-defs");
  defs.setAttribute("aria-hidden", "true");
  document.body.appendChild(defs);

  // Red and green say how far to reach sideways and up or down for the pixel to show: nothing in the middle, more and
  // more towards the rim of the rounded rectangle, always from further in, like the edge of a thick drop.
  function lensMap(w, h, r, bevel) {
    const canvas = document.createElement("canvas");
    canvas.width = w; canvas.height = h;
    const g = canvas.getContext("2d");
    const img = g.createImageData(w, h);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const px = x + .5 - w / 2, py = y + .5 - h / 2;
        const qx = Math.abs(px) - (w / 2 - r), qy = Math.abs(py) - (h / 2 - r);
        let depth, nx = 0, ny = 0;
        if (qx > 0 && qy > 0) {
          const len = Math.hypot(qx, qy);
          depth = r - len; nx = (qx / len) * Math.sign(px); ny = (qy / len) * Math.sign(py);
        } else if (qx > qy) { depth = r - qx; nx = Math.sign(px); }
        else { depth = r - qy; ny = Math.sign(py); }
        const bend = depth >= bevel ? 0 : (1 - Math.max(depth, 0) / bevel) ** 2;
        const i = (y * w + x) * 4;
        img.data[i] = 128 + nx * bend * 127;
        img.data[i + 1] = 128 + ny * bend * 127;
        img.data[i + 2] = 128;
        img.data[i + 3] = 255;
      }
    }
    g.putImageData(img, 0, 0);
    return canvas.toDataURL();
  }

  const node = (name, attrs) => {
    const el = document.createElementNS(SVG, name);
    for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
    return el;
  };

  let count = 0;
  function lens(el) {
    const id = `lg-lens-${++count}`;
    let drawn = "";
    const draw = () => {
      const w = el.offsetWidth, h = el.offsetHeight;
      if (!w || !h) return;
      const r = Math.min(parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0, w / 2, h / 2);
      const size = `${w}x${h}x${r}`;
      if (size === drawn) return;
      drawn = size;
      const bevel = Math.max(8, Math.min(22, h * .42));
      const filter = node("filter", { id, x: 0, y: 0, width: w, height: h, filterUnits: "userSpaceOnUse",
                                      "color-interpolation-filters": "sRGB" });
      filter.append(
        node("feImage", { href: lensMap(w, h, r, bevel), x: 0, y: 0, width: w, height: h,
                          preserveAspectRatio: "none", result: "map" }),
        node("feGaussianBlur", { in: "SourceGraphic", stdDeviation: 3.5, result: "soft" }),
        node("feDisplacementMap", { in: "soft", in2: "map", scale: -bevel * 2.4, xChannelSelector: "R",
                                    yChannelSelector: "G", result: "bent" }),
        node("feColorMatrix", { in: "bent", type: "saturate", values: 1.8 }));
      const old = document.getElementById(id);
      if (old) old.replaceWith(filter); else defs.appendChild(filter);
      el.style.setProperty("-webkit-backdrop-filter", `url(#${id})`);
      el.style.setProperty("backdrop-filter", `url(#${id})`);
    };
    new ResizeObserver(() => requestAnimationFrame(draw)).observe(el);
    draw();
  }

  document.querySelectorAll(".oa-wordmark, .oa-nav-links, .oa-nav-controls, .u-status, .u-tools, .u-dock").forEach(lens);
})();
