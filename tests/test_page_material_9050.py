"""Source text: the lists a look travels through and the lazy wiring are spellings, with no browser here to drive them.

Page material (owner, 2026-12-26): one tiny tile in the look's ink on the page ground, barely there, carried like
every other look preference."""

import json
import math
import re
import shutil
import subprocess
from urllib.parse import unquote

import pytest
from tests._colour_model import colour, over, ratio, tokens
from tests._repo_files import ROOT
from tests.test_palette_contrast_8501 import PALETTES

JS = ROOT / "frontend" / "js"
NAMES = ["grain", "linen", "dots", "grid", "contours"]
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _read(name: str) -> str:
    return (ROOT / "frontend" / name).read_text(encoding="utf-8")


def _run(body: str, art: str = "false", pref: str = "none"):
    stubs = f"""
const kept = {{}}; const sheets = [];
class CSSStyleSheet {{ constructor() {{ this.text = ""; sheets.push(this); }} replaceSync(t) {{ this.text = t; }} }}
const document = {{ adoptedStyleSheets: [] }};
const LOOK = {{}}; const settingsLook = {{ held: {{}}, themePreview: "" }};
const prefs = {{ get: (k, d) => kept[k] ?? d, set: (k, v) => (kept[k] = v), remove: (k) => delete kept[k] }};
let artOn = {art}; let chosen = "{pref}";
const bgArtOn = () => artOn; const appearancePref = () => chosen;
"""
    script = stubs + _read("js/look-reach.js") + "\n" + body
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.fixture(scope="module")
def rules():
    if not shutil.which("node"):
        pytest.skip("needs node")
    return _run(f"console.log(JSON.stringify(Object.fromEntries({json.dumps(NAMES)}.map((n) => [n, LOOK.materialCss(n)]))));")


def _share(rule: str) -> float:
    """The share of the page the tile's marks cover, times the strength they are drawn at."""
    strength = float(re.search(r"opacity: ([\d.]+)", rule).group(1))
    svg = unquote(re.search(r'url\("data:image/svg\+xml,([^"]+)"\)', rule).group(1))
    side = float(re.search(r"<svg[^>]*width='(\d+)'", svg).group(1))
    area = sum(float(w) * float(h) for w, h in re.findall(r"<rect x='\S+' y='\S+' width='([\d.]+)' height='([\d.]+)'", svg))
    area += sum(math.pi * float(r) ** 2 for r in re.findall(r"<circle[^>]*r='([\d.]+)'", svg))
    for d in re.findall(r"<path d='([^']+)'", svg):
        start = [float(v) for v in re.match(r"M([-\d.]+),([-\d.]+)", d).groups()]
        for step in re.findall(r"Q([-\d.]+),([-\d.]+) ([-\d.]+),([-\d.]+)", d):
            cx, cy, x, y = map(float, step)
            last = start
            for i in range(1, 9):
                t = i / 8
                point = [(1 - t) ** 2 * start[0] + 2 * (1 - t) * t * cx + t * t * x, (1 - t) ** 2 * start[1] + 2 * (1 - t) * t * cy + t * t * y]
                area += math.dist(last, point)
                last = point
            start = [x, y]
    return strength * area / side ** 2


def test_five_materials_and_none_draws_nothing(rules):
    assert all("::before" in rules[n] and "var(--ink)" in rules[n] for n in NAMES)
    assert _run('console.log(JSON.stringify(LOOK.materialCss("none")));') == ""


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_no_contrast_on_the_page_moves_by_more_than_a_tenth(rules, mode):
    worst = 0.0
    for name in NAMES:
        share = _share(rules[name])
        assert 0.0005 < share < 0.004, (name, share)
        for palette in PALETTES:
            table = tokens(palette, mode)
            stops = re.findall(r"#[0-9a-fA-F]{6}", table["--page"]) or [table["--page"]]
            ink = colour(table["--ink"], table)
            for stop in stops:
                ground = colour(stop, table)
                marked = over((*ink[:3], share), ground)
                for word in ("--ink", "--muted", "--accent"):
                    c = colour(table[word], table)
                    worst = max(worst, abs(ratio(c, ground) - ratio(c, marked)))
    assert worst <= 0.1, worst


def test_it_is_off_in_high_contrast_clear_glass_and_forced_colours(rules):
    for rule in rules.values():
        assert ':not([data-contrast="on"])' in rule and ':not([data-glass-clear="on"])' in rule
        assert rule.startswith("@media screen and (forced-colors: none)")
        assert "pointer-events: none" in rule and "z-index: calc(var(--layer-dock) - 1)" in rule
        assert "animation" not in rule and "transition" not in rule


@needs_node
def test_it_is_off_while_background_art_is_on_and_a_preview_is_not_kept():
    out = _run("""
const seen = [];
const note = () => seen.push([sheets[0].text.length > 0, "materialCss" in kept]);
note(); artOn = true; LOOK.material(); note();
artOn = false; settingsLook.held = { "page-material": "dots" }; chosen = "dots"; LOOK.material(); note();
settingsLook.held = {}; chosen = "none"; LOOK.material(); note();
console.log(JSON.stringify(seen));""", pref="linen")
    assert out == [[True, True], [False, False], [True, False], [False, False]]


def test_it_is_there_at_first_paint():
    boot = _read("js/theme-boot.js")
    look = boot.split("\nconst LOOK = {", 1)[1].split("\n};", 1)[0]
    assert "\n  lay(css) {" in look, "in another object the call threw and the rest of the boot with it"
    assert 'LOOK.lay(pref("materialCss", ""))' in boot
    assert "LOOK.cloth?.replaceSync" in _read("js/look-reach.js")
    assert "look-reach" not in _read("index.html")


def test_it_travels_as_every_look_preference_does():
    """Source text: these are the lists a look preference is carried by."""
    assert '"page-material",' in _read("js/ai-tools.js").split("const OVERRIDABLE_KEYS = [", 1)[1].split("];", 1)[0]
    assert '"page-material": "none",' in _read("js/settings.js")
    assert '"page-material": oneOf(["none", "grain", "linen", "dots", "grid", "contours"])' in _read("js/settings-looks.js")
    assert '{ key: "page-material", id: "page-material" }' in _read("js/settings-rows.js")
    assert '"page-bg", "page-material"]' in _read("js/settings-appearance.js")
    assert "page-material" not in _read("js/theme-boot.js"), "no theme gains one"


def test_the_row_is_with_the_page_background_and_searchable():
    html = _read("surfaces/settings.html")
    colour_fold = html[html.index('settings-fold" data-fold-key="appearance-colour"'):html.index('settings-fold" data-fold-key="appearance-type"')]
    row = colour_fold[colour_fold.index('id="page-material-row"'):]
    assert colour_fold.index('id="page-bg-custom"') < colour_fold.index('id="page-material-row"')
    assert "Off while background art is on." in row and "data-synonyms=" in row[:200]
    for value in ["none", *NAMES]:
        assert f'<option value="{value}"' in row
    topics = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "src/tessellate/ai").glob("help_topics*.py"))
    assert "Page material" in topics
