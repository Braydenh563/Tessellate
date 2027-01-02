"""Source text: the list of styles against screensaver-list.js is the only way to see that a new one is of a kind
the rule reaches; the rule itself is run, not read.

The one rule of every animated background: quiet text straight on the page
keeps 4.5:1 over it, in both themes, at any Intensity.

A place or a saver is put through the tone pass as it is shown (bg-art-scenes.js
`toneFor`). A canvas style makes its own colours, so each is held to the same
rule as it is made (`BgArtKit.holds`). Here each canvas style is run in node
through `bgArtRun` itself on a canvas that records every colour it is given. A
background in `BG_ART_STYLES` is one kind or the other, so a new one is covered
or fails. The pixels themselves: `scratchpad/ui-sweeps/bgartcontrast.js`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import shared_js
from tests.test_bg_art_styles import FRONTEND, SETTINGS, _styles_const

JS = FRONTEND / "js"
CANVAS = "aurora constellation waves bubbles mesh microbes mycelium dusk ripples fireflies rain wander drift contours sand marble".split()

_SCRIPT = r"""
const fs = require("fs");
const vm = require("vm");
const luma = fs.readFileSync(process.argv[3], "utf8").match(/function bgLuma[\s\S]*?\n}\n/)[0];
const [main, ...rest] = [process.argv[2], ...process.argv.slice(4)].map((f) => fs.readFileSync(f, "utf8"));
const seen = new Set();
const noop = () => {};
const see = (v) => { if (typeof v === "string") seen.add(v); };
function canvas() {
  const el = { width: 300, height: 150, style: {}, dataset: {}, set id(v) {} };
  el.classList = { add: noop, remove: noop, toggle: noop };
  for (const one of ["setAttribute", "remove", "append", "appendChild", "toBlob"]) el[one] = noop;
  el.animate = () => ({ finished: Promise.resolve() });
  let last = "#000";
  const own = {
    createImageData: (w, h) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4) }),
    getImageData: () => ({ data: [...[1, 3, 5].map((i) => parseInt(last.slice(i, i + 2), 16)), 255] }),
    putImageData: (img) => { const d = img.data; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 8) seen.add(`rgba(${d[i]},${d[i + 1]},${d[i + 2]},1)`); },
    createLinearGradient: () => ({ addColorStop: (_, c) => see(c) }),
    createRadialGradient: () => ({ addColorStop: (_, c) => see(c) }),
    createPattern: () => ({}),
    measureText: () => ({ width: 1 }),
  };
  const state = {};
  el.g = new Proxy(own, {
    get: (t, k) => (k in t ? t[k] : k in state ? state[k] : noop),
    set: (t, k, v) => {
      if (k === "fillStyle" || k === "strokeStyle") { see(v); if (typeof v === "string") last = v; }
      if (k === "globalCompositeOperation" && !["source-over", "destination-out", "copy"].includes(v)) seen.add(`composite ${v}`);
      state[k] = v;
      return true;
    },
  });
  el.getContext = () => el.g;
  el.toDataURL = () => "";
  return el;
}
const tokens = {};
const worn = new Set();
const box = {
  console, setTimeout: () => 0, clearTimeout: noop, setInterval: () => 0, clearInterval: noop,
  requestAnimationFrame: () => 0, cancelAnimationFrame: noop, performance: { now: () => 0 }, navigator: {}, URL,
  getComputedStyle: () => ({ getPropertyValue: (n) => tokens[n] || "" }),
  currentAccentHex: { worn: () => tokens["--page"] }, screensaverScenes: [], onViewportResize: noop,
  afterFrames: noop, reducedMotionWanted: () => true, perfModeOn: () => false, Image: class {},
  CustomEvent: class {}, $: () => null, //: Settings is closed here
};
box.document = { addEventListener: noop, createElement: canvas, createElementNS: canvas, documentElement: { style: { setProperty: noop } }, dispatchEvent: noop };
for (const one of ["getElementById", "querySelector", "elementFromPoint"]) box.document[one] = () => null;
box.document.querySelectorAll = () => [];
box.document.body = { appendChild: noop, style: { setProperty: (name, value) => worn.add(`${name}: ${value}`), getPropertyValue: () => "", removeProperty: noop } };
box.window = Object.assign(box, { addEventListener: noop, removeEventListener: noop, innerWidth: 640, innerHeight: 400, devicePixelRatio: 1 });
vm.createContext(box);
vm.runInContext(shared + luma + main + rest.join("\n"), box);
const kit = box.BgArtKit;
const themes = {
  dark: { "--page": "#14161f", "--muted": "#9aa0b4", "--ink": "#e8eaf2" },
  light: { "--page": "#f6f7fb", "--muted": "#5b6170", "--ink": "#1b1e27" },
};
const rgba = (text) => {
  const m = text.match(/[\d.]+/g).map(Number);
  if (text.startsWith("rgb")) return m;
  const [h, s, l, a] = [m[0], m[1] / 100, m[2] / 100, m[3] ?? 1];
  const f = (n) => { const k = (n + h / 30) % 12; return 255 * (l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1))); };
  return [f(0), f(8), f(4), a];
};
const out = {};
for (const [theme, set] of Object.entries(themes)) {
  for (const most of ["0.85", "1"]) {
    Object.assign(tokens, set, { "--bg-art-opacity": most });
    const mix = (i) => [1, 3, 5].map((k) => parseInt(set[i].slice(k, k + 2), 16));
    const words = mix("--muted").map((v, i) => Math.round(v + (mix("--ink")[i] - v) * 0.6));
    const passes = kit.scenePasser([mix("--page")], words, Number(most));
    for (const name of CANVAS) {
      seen.clear();
      const build = kit.BG_ART_BUILDERS[name];
      let made = null;
      kit.BG_ART_BUILDERS[name] = (p, ctx) => (made = build(p, ctx));
      box.bgArtRun({ style: name, dark: theme === "dark", accent: "#4664f0", density: 1, seedText: "Tessellate", still: false, how: {} });
      for (let i = 1; i <= FRAMES; i += 1) made.frame(i * 0.01);
      kit.BG_ART_BUILDERS[name] = build;
      const bad = [...seen].filter((c) => c.startsWith("composite") || (/^(rgb|hsl)/.test(c) && rgba(c)[3] !== 0 && !passes(rgba(c))));
      out[`${theme} ${most} ${name}`] = { colours: seen.size, bad: bad.slice(0, 5) };
    }
  }
}
console.log(JSON.stringify({ out, worn: [...worn] }));
"""


def test_every_background_is_held_one_way_or_the_other():
    listed = (JS / "screensaver-list.js").read_text(encoding="utf-8")
    places = set(re.findall(r'"id": "([a-z]+)", "group": "[a-z]+", "behind":', listed))
    assert set(_styles_const()) == places | set(CANVAS), "a new background needs the rule: see this file's docstring"
    assert not places & set(CANVAS)


def test_every_colour_a_canvas_style_uses_leaves_quiet_text_readable(tmp_path):
    node = shutil.which("node")
    if not node:  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    script = tmp_path / "quiet.js"
    head = f"const shared = {json.dumps(shared_js())}; const CANVAS = {json.dumps(CANVAS)}; const FRAMES = 1200;"
    script.write_text(head + _SCRIPT, encoding="utf-8")
    files = [JS / "bg-art.js", SETTINGS, *[JS / f"bg-art-{one}.js" for one in ("microbes", "webs", "nature", "ground", "scenes")]]
    run = subprocess.run([node, str(script), *map(str, files)], capture_output=True, text=True, timeout=90, check=False)
    assert run.returncode == 0, run.stderr
    told = json.loads(run.stdout)
    out = told["out"]
    assert len(out) == 4 * len(CANVAS)
    assert {key: got["bad"] for key, got in out.items() if got["bad"]} == {}
    assert all(got["colours"] for got in out.values())
    #: The shade the page wears follows the theme by itself. It was a colour made from the theme of the moment, and dark
    #: mode's pale one stayed on light cards when the next picture did not finish (the owner, 2026-12-27).
    assert told["worn"] == ["--muted: color-mix(in srgb, var(--muted-theme), var(--ink) 60%)"]


_LIGHTS = r"""
const fs = require("fs");
const vm = require("vm");
const tokens = { "--page": "#f6f7fb", "--muted": "#5b6170", "--ink": "#1b1e27", "--bg-art-opacity": "0.85" };
let last = "";
const read = {
  clearRect() {}, fillRect() {}, set fillStyle(v) { last = v; },
  getImageData() {
    if (last.startsWith("#")) return { data: [...[1, 3, 5].map((i) => parseInt(last.slice(i, i + 2), 16)), 255] };
    const [r, g, b, a = 1] = last === "transparent" ? [0, 0, 0, 0] : last.match(/[\d.]+/g).map(Number);
    return { data: [r, g, b, a * 255] };
  },
};
const box = {
  getComputedStyle: () => ({ getPropertyValue: (n) => tokens[n] || "" }),
  currentAccentHex: { worn: () => Object.values(tokens).join() },
  document: { createElement: () => ({ getContext: () => read }), documentElement: {}, body: { style: { setProperty() {}, getPropertyValue: () => "" } } },
  $: () => null, screensaverScenes: [],
};
box.window = Object.assign(box, { BgArtKit: {}, addEventListener() {}, removeEventListener() {} });
vm.createContext(box);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), box);
//: The darkest grey that stands behind the quiet text, on the bare page and on the page under a light.
const edge = () => { const passes = box.BgArtKit.holds(); let grey = 255; while (grey && passes([grey - 1, grey - 1, grey - 1])) grey -= 1; return grey; };
const bare = edge();
tokens["--blob-a"] = "rgba(197, 84, 5, 0.30)";
tokens["--blob-b"] = "transparent";
console.log(JSON.stringify({ bare, lit: edge() }));
"""


def test_the_pages_own_lights_count_as_ground_behind_a_picture(tmp_path):
    """L-ui-modernisation-7100: the rule read `--page` alone, and the accent's soft light over it is darker."""
    node = shutil.which("node")
    if not node:  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    script = tmp_path / "lights.js"
    script.write_text(_LIGHTS, encoding="utf-8")
    run = subprocess.run(
        [node, str(script), str(JS / "bg-art-scenes.js")], capture_output=True, text=True, timeout=60, check=False
    )
    assert run.returncode == 0, run.stderr
    found = json.loads(run.stdout)
    assert found["lit"] >= found["bare"] + 4, found
