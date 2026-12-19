/* Project Miku: the helper's figure, a puppy that stands in for Hermes / nanoMuse beside her.
 * Original art, drawn here as SVG and moved with CSS. live2d-engine.js seats it when avatar/models/ has no model
 * whose banks.json says "role": "agent", and drives it like one: x / y / scale for dragging and zooming,
 * setState() for its mood (idle, working, talk, listen, happy, worried, surprise), focus() for glances. */
(function () {
  "use strict";

  const W = 220, H = 240;

  const SVG = `
<svg viewBox="0 0 220 240" width="220" height="240" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="mhFur" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fffaf2"/><stop offset="1" stop-color="#f6e3c9"/></linearGradient>
    <linearGradient id="mhEar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d9a374"/><stop offset="1" stop-color="#b77c55"/></linearGradient>
  </defs>
  <ellipse class="mh-shadow" cx="110" cy="229" rx="66" ry="8" fill="#0d0822" opacity=".28"/>
  <g class="mh-all" stroke="#7a5446" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">
    <path class="mh-tail" d="M152 196 C178 196 196 180 192 156 C190 145 176 147 177 158 C178 172 168 179 150 178 Z" fill="url(#mhEar)"/>
    <ellipse cx="66" cy="212" rx="24" ry="15" fill="url(#mhFur)"/>
    <ellipse cx="154" cy="212" rx="24" ry="15" fill="url(#mhFur)"/>
    <path d="M110 128 C74 128 58 172 62 196 C66 218 84 224 110 224 C136 224 154 218 158 196 C162 172 146 128 110 128 Z" fill="url(#mhFur)"/>
    <ellipse cx="110" cy="182" rx="27" ry="33" fill="#fff" stroke="none"/>
    <path d="M87 182 L86 217 C86 229 108 229 107 217 L106 188" fill="url(#mhFur)"/>
    <path class="mh-paw" d="M133 182 L134 217 C134 229 112 229 113 217 L114 188" fill="url(#mhFur)"/>
    <path d="M93 220 v5 M100 220 v5 M120 220 v5 M127 220 v5" fill="none" stroke-width="1.8"/>
    <path d="M73 142 C90 160 130 160 147 142 L150 151 C132 172 88 172 70 151 Z" fill="#8f6fe0"/>
    <circle cx="110" cy="171" r="10" fill="#5fe0d6"/>
    <path d="M110 165 l1.8 3.9 4.2 .5 -3.1 2.9 .8 4.2 -3.7 -2.1 -3.7 2.1 .8 -4.2 -3.1 -2.9 4.2 -.5 Z" fill="#fff" stroke="none"/>

    <g class="mh-head">
      <path d="M110 34 C62 34 42 66 44 96 C46 132 76 150 110 150 C144 150 174 132 176 96 C178 66 158 34 110 34 Z" fill="url(#mhFur)"/>
      <path d="M126 70 C142 60 164 70 162 90 C160 108 138 112 128 100 C118 90 116 76 126 70 Z" fill="#edcfae" stroke="none"/>
      <path d="M102 36 c2 -10 10 -14 16 -12 c-5 2 -7 6 -6 11" fill="url(#mhFur)"/>
      <path class="mh-ear mh-ear-l" d="M70 44 C44 40 18 66 20 100 C21 122 38 130 50 118 C62 106 64 78 80 54 C82 48 78 45 70 44 Z" fill="url(#mhEar)"/>
      <path class="mh-ear mh-ear-r" d="M150 44 C176 40 202 66 200 100 C199 122 182 130 170 118 C158 106 156 78 140 54 C138 48 142 45 150 44 Z" fill="url(#mhEar)"/>
      <ellipse cx="68" cy="112" rx="11" ry="7" fill="#ff9fb4" opacity=".55" stroke="none"/>
      <ellipse cx="152" cy="112" rx="11" ry="7" fill="#ff9fb4" opacity=".55" stroke="none"/>
      <ellipse cx="110" cy="117" rx="34" ry="25" fill="#fff" stroke="none"/>

      <g class="mh-look" stroke="none">
        <g class="mh-eyes mh-eyes-open">
          <g class="mh-blink"><ellipse cx="82" cy="92" rx="9" ry="11" fill="#3b2830"/><circle cx="85" cy="87" r="3.6" fill="#fff"/><circle cx="79" cy="96" r="1.6" fill="#fff"/></g>
          <g class="mh-blink"><ellipse cx="138" cy="92" rx="9" ry="11" fill="#3b2830"/><circle cx="141" cy="87" r="3.6" fill="#fff"/><circle cx="135" cy="96" r="1.6" fill="#fff"/></g>
        </g>
        <path class="mh-eyes mh-eyes-happy" d="M72 95 q10 -13 20 0 M128 95 q10 -13 20 0" fill="none" stroke="#3b2830" stroke-width="4.4"/>
        <g class="mh-eyes mh-eyes-wide">
          <circle cx="82" cy="91" r="12.5" fill="#3b2830"/><circle cx="86" cy="86" r="4.6" fill="#fff"/>
          <circle cx="138" cy="91" r="12.5" fill="#3b2830"/><circle cx="142" cy="86" r="4.6" fill="#fff"/>
        </g>
        <path class="mh-brows" d="M70 76 q10 -2 20 -9 M150 76 q-10 -2 -20 -9" fill="none" stroke="#7a5446" stroke-width="3"/>
      </g>

      <path d="M99 105 C99 98 121 98 121 105 C121 111 114 116 110 116 C106 116 99 111 99 105 Z" fill="#4a3038" stroke="none"/>
      <ellipse cx="106" cy="104" rx="4" ry="2" fill="#fff" opacity=".5" stroke="none"/>
      <path class="mh-mouth mh-smile" d="M110 116 v7 M110 123 q-8 9 -16 1 M110 123 q8 9 16 1" fill="none"/>
      <g class="mh-mouth mh-open">
        <path d="M95 123 C100 121 120 121 125 123 C124 137 117 142 110 142 C103 142 96 137 95 123 Z" fill="#6b2f43"/>
        <path d="M101 135 C104 128 116 128 119 135 C117 144 103 144 101 135 Z" fill="#ff8aa6" stroke="none"/>
      </g>
      <ellipse class="mh-mouth mh-oh" cx="110" cy="129" rx="6" ry="8" fill="#6b2f43"/>
      <path class="mh-mouth mh-sad" d="M97 132 q6 -8 13 -2 q7 -6 13 2" fill="none"/>
    </g>
  </g>
  <g class="mh-dots" fill="#fff" stroke="#8f6fe0" stroke-width="2.2"><circle cx="172" cy="42" r="6"/><circle cx="188" cy="28" r="7.5"/><circle cx="207" cy="17" r="9"/></g>
  <g class="mh-bang" fill="#ffd45e" stroke="#7a5446" stroke-width="2.4"><path d="M182 14 h14 l-3 28 h-8 Z"/><circle cx="189" cy="52" r="6"/></g>
  <path class="mh-heart" d="M188 58 c-16 -10 -20 -19 -14 -25 c5 -5 12 -3 14 3 c2 -6 9 -8 14 -3 c6 6 2 15 -14 25 Z" fill="#ff8aa6" stroke="#fff" stroke-width="2.4"/>
</svg>`;

  const CSS = `
.miku-helper { position: absolute; left: 0; top: 0; width: ${W}px; height: ${H}px; transform-origin: 0 0; pointer-events: none; }
.miku-helper svg { display: block; overflow: visible; filter: drop-shadow(0 6px 10px rgba(14, 8, 36, .35)); }
.miku-helper svg * { transform-box: view-box; }
.miku-helper .mh-all   { transform-origin: 110px 226px; animation: mh-breathe 3.2s ease-in-out infinite; }
.miku-helper .mh-head  { transform-origin: 110px 140px; transition: transform .35s cubic-bezier(.3,1.5,.5,1); }
.miku-helper .mh-tail  { transform-origin: 154px 190px; animation: mh-wag 1.6s ease-in-out infinite; }
.miku-helper .mh-ear-l { transform-origin: 74px 50px; transition: transform .35s cubic-bezier(.3,1.5,.5,1); }
.miku-helper .mh-ear-r { transform-origin: 146px 50px; transition: transform .35s cubic-bezier(.3,1.5,.5,1); }
.miku-helper .mh-blink { transform-origin: 110px 92px; animation: mh-blink 4.4s infinite; }
.miku-helper .mh-look  { transform: translate(var(--lx, 0px), var(--ly, 0px)); transition: transform .5s ease; }
.miku-helper .mh-eyes-happy, .miku-helper .mh-eyes-wide, .miku-helper .mh-brows,
.miku-helper .mh-open, .miku-helper .mh-oh, .miku-helper .mh-sad,
.miku-helper .mh-dots, .miku-helper .mh-bang, .miku-helper .mh-heart { display: none; }

.miku-helper[data-state="listen"] .mh-head  { transform: rotate(-9deg); }
.miku-helper[data-state="listen"] .mh-ear-l { transform: rotate(17deg); }
.miku-helper[data-state="listen"] .mh-ear-r { transform: rotate(-17deg); }

.miku-helper[data-state="working"] .mh-head { transform: rotate(5deg); }
.miku-helper[data-state="working"] .mh-look { transform: translate(5px, -5px); }
.miku-helper[data-state="working"] .mh-dots { display: inline; }
.miku-helper[data-state="working"] .mh-dots circle { animation: mh-dot 1.2s ease-in-out infinite; }
.miku-helper[data-state="working"] .mh-dots circle:nth-child(2) { animation-delay: .2s; }
.miku-helper[data-state="working"] .mh-dots circle:nth-child(3) { animation-delay: .4s; }
.miku-helper[data-state="working"] .mh-paw  { animation: mh-tap .5s ease-in-out infinite; }

.miku-helper[data-state="talk"] .mh-smile { display: none; }
.miku-helper[data-state="talk"] .mh-open  { display: inline; transform-origin: 110px 123px; animation: mh-talk .34s ease-in-out infinite alternate; }
.miku-helper[data-state="talk"] .mh-head  { animation: mh-nod .68s ease-in-out infinite; }

.miku-helper[data-state="happy"] .mh-eyes-open, .miku-helper[data-state="happy"] .mh-smile { display: none; }
.miku-helper[data-state="happy"] .mh-eyes-happy, .miku-helper[data-state="happy"] .mh-open { display: inline; }
.miku-helper[data-state="happy"] .mh-heart { display: inline; animation: mh-float 1.4s ease-in-out infinite; }
.miku-helper[data-state="happy"] .mh-tail  { animation-duration: .28s; }
.miku-helper[data-state="happy"] .mh-all   { animation: mh-bounce .6s ease-in-out infinite; }

.miku-helper[data-state="worried"] .mh-brows, .miku-helper[data-state="worried"] .mh-sad { display: inline; }
.miku-helper[data-state="worried"] .mh-smile { display: none; }
.miku-helper[data-state="worried"] .mh-head  { transform: translateY(5px) rotate(-3deg); }
.miku-helper[data-state="worried"] .mh-ear-l { transform: rotate(-13deg); }
.miku-helper[data-state="worried"] .mh-ear-r { transform: rotate(13deg); }
.miku-helper[data-state="worried"] .mh-tail  { animation: none; transform: rotate(34deg); }

.miku-helper[data-state="surprise"] .mh-eyes-open, .miku-helper[data-state="surprise"] .mh-smile { display: none; }
.miku-helper[data-state="surprise"] .mh-eyes-wide, .miku-helper[data-state="surprise"] .mh-oh,
.miku-helper[data-state="surprise"] .mh-bang { display: inline; }
.miku-helper[data-state="surprise"] .mh-ear-l { transform: rotate(26deg); }
.miku-helper[data-state="surprise"] .mh-ear-r { transform: rotate(-26deg); }
.miku-helper[data-state="surprise"] .mh-all   { animation: mh-jump .5s ease-out 1; }

@keyframes mh-breathe { 0%, 100% { transform: scale(1, 1); } 50% { transform: scale(1.012, .982); } }
@keyframes mh-wag     { 0%, 100% { transform: rotate(-9deg); } 50% { transform: rotate(13deg); } }
@keyframes mh-blink   { 0%, 92%, 100% { transform: scaleY(1); } 95% { transform: scaleY(.1); } }
@keyframes mh-dot     { 0%, 100% { opacity: .35; } 50% { opacity: 1; } }
@keyframes mh-tap     { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-7px); } }
@keyframes mh-talk    { from { transform: scaleY(.45); } to { transform: scaleY(1); } }
@keyframes mh-nod     { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(3px); } }
@keyframes mh-float   { 0%, 100% { transform: translateY(3px); } 50% { transform: translateY(-7px); } }
@keyframes mh-bounce  { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-13px); } }
@keyframes mh-jump    { 0%, 100% { transform: translateY(0); } 40% { transform: translateY(-20px); } }
@media (prefers-reduced-motion: reduce) { .miku-helper * { animation: none !important; transition: none !important; } }
`;

  /* A stand-in for a Live2D model: the few things the engine reads and sets on the figure. Centre-anchored. */
  function create(area, after) {
    if (!document.getElementById("mikuHelperCss")) {
      const style = document.createElement("style");
      style.id = "mikuHelperCss"; style.textContent = CSS;
      document.head.appendChild(style);
    }
    const el = document.createElement("div");
    el.className = "miku-helper";
    el.setAttribute("aria-hidden", "true");
    el.dataset.state = "idle";
    el.innerHTML = SVG;
    el.style.display = "none";
    area.insertBefore(el, after ? after.nextSibling : null);

    let x = 0, y = 0, s = 1, visible = false;
    const draw = () => { el.style.transform = `translate(${x - (W * s) / 2}px, ${y - (H * s) / 2}px) scale(${s})`; };

    return {
      isHelper: true, baseW: W, baseH: H,
      get x() { return x; }, set x(v) { x = v; draw(); },
      get y() { return y; }, set y(v) { y = v; draw(); },
      scale: { get x() { return s; }, set(v) { s = v; draw(); } },
      get width() { return W * s; },
      get height() { return H * s; },
      get visible() { return visible; }, set visible(v) { visible = !!v; el.style.display = visible ? "" : "none"; },
      getBounds() { return { x: x - (W * s) / 2, y: y - (H * s) / 2, width: W * s, height: H * s }; },
      setAlpha(a) { el.style.opacity = a; },
      setState(name) { if (el.dataset.state !== name) el.dataset.state = name; },
      internalModel: {
        focusController: {   // the eyes turn toward her; fy points up
          focus(fx, fy) { el.style.setProperty("--lx", `${fx * 6}px`); el.style.setProperty("--ly", `${-fy * 4}px`); },
        },
      },
    };
  }

  window.MikuHelper = { create };
})();
