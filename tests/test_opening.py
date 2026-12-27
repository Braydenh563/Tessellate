"""Source text: the splash is PowerShell, which cannot run here, so its colours
and places are read from its source and compared with what Python resolves.

One opening from the launcher's splash to the lock screen.

Owner, 2026-12-22: "could the launcher splash be a better colour??". Measured
before: the splash was grey, the loading window near black whatever the theme,
the boot splash and lock near white; the mark was 64, 46, 40, then 76 pixels
and the bar 440, 300, then 176. Owner, 2026-12-27: "can you redesign the
splash with the new style? ... the launcher splash mainly", so the four now
share the new design's paper and one picture, the notebook as tiles, and these
tests hold the four files to each other.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tessellate import launcher_loading
from tessellate.core import opening

REPO = Path(__file__).resolve().parents[1]
PS1 = (REPO / "scripts" / "splash.ps1").read_text(encoding="utf-8")
SHELL_CSS = (REPO / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
THEMES_CSS = (REPO / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
BLEND_CSS = (REPO / "frontend" / "css" / "blend.css").read_text(encoding="utf-8")
INDEX = (REPO / "frontend" / "index.html").read_text(encoding="utf-8")
SETTINGS_JS = (REPO / "frontend" / "js" / "settings.js").read_text(encoding="utf-8")


def _hues() -> list[str]:
    """Every accent a look or a swatch can give, and the corners of the picker."""
    looks = re.findall(r"--accent: (#[0-9a-fA-F]{6});", SHELL_CSS + THEMES_CSS)
    swatches = re.findall(r'swatch: "(#[0-9a-fA-F]{6})"', SETTINGS_JS)
    assert len(set(looks)) > 15 and len(set(swatches)) > 20
    corners = ["#000000", "#ffffff", "#808080", "#ff0000", "#00ff00", "#0000ff", "#ffff00", "#00ffff", "#ff00ff"]
    return sorted({h.lower() for h in looks + swatches + corners})


def _luminance(hex_colour: str) -> float:
    r, g, b = (
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        for c in (int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5))
    )
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("mode", ["dark", "light"])
def test_every_accent_reads_on_its_own_ground(mode):
    for hue in _hues():
        t = opening.colours({"opening-hue": hue})[mode]
        for ground in ("ground", "panel"):
            assert _contrast(t["ink"], t[ground]) >= 10, (hue, ground)
            for words in ("muted", "good", "warn", "bad"):
                assert _contrast(t[words], t[ground]) >= 4.5, (hue, words, ground, t)
            assert _contrast(t["bar"], t[ground]) >= 3, (hue, ground)


def _spread(hex_colour: str) -> int:
    parts = [int(hex_colour[i : i + 2], 16) for i in (1, 3, 5)]
    return max(parts) - min(parts)


def test_the_ground_is_neutral_whatever_the_accent_and_the_bar_carries_the_colour():
    """Owner, 2026-12-22, of a navy ground: "should the launcher splash be this blue??"."""
    for hue in _hues():
        for mode in ("dark", "light"):
            t = opening.colours({"opening-hue": hue})[mode]
            assert max(_spread(t["ground"]), _spread(t["panel"])) <= 8, (hue, mode, t)
    for mode in ("dark", "light"):
        assert _spread(opening.colours({})[mode]["bar"]) > 80


def test_nothing_stored_is_the_marks_indigo_not_grey():
    assert opening.MARK_HUE in (REPO / "frontend" / "favicon.svg").read_text(encoding="utf-8")
    bar = opening.colours({})["dark"]["bar"]
    assert int(bar[5:7], 16) - int(bar[1:3], 16) > 80
    for broken in (None, {"opening-hue": ""}, {"opening-hue": "blue"}, {"opening-hue": "#12"}):
        assert opening.colours(broken) == opening.colours({})


def test_more_contrast_lifts_the_quiet_words():
    t = opening.colours({"contrast": "on"})
    assert t["dark"]["muted"] == t["dark"]["ink"] and t["light"]["muted"] == t["light"]["ink"]


def test_the_page_states_the_same_recipe():
    """The paper is the new design's own (below); its words and its one colour are this recipe."""
    for name, prop in (("ink", "--ink"), ("muted", "--muted"), ("bar", "--accent")):
        pair = [f"oklch(from var(--opening-hue) {light:g} min(c, {most:g}) h)"
                for light, most in (opening.RECIPE[m][name] for m in ("light", "dark"))]
        assert f"{prop}: light-dark({pair[0]}, {pair[1]});" in SHELL_CSS, prop
    # The default look is grey: it wears the mark's colour here.
    block = THEMES_CSS[THEMES_CSS.index(':root[data-palette="utilitarian"] {'):]
    assert f"--opening-hue: {opening.MARK_HUE};" in block[: block.index("}")]


def test_the_paper_is_the_notebooks():
    for mode, selector in (("light", '[data-palette="utilitarian"] {'), ("dark", '[data-palette="utilitarian"][data-mode="dark"] {')):
        block = BLEND_CSS[BLEND_CSS.index(':root[data-design="blend"]' + selector):]
        block = block[: block.index("}")]
        paper = opening.PAPER[mode]
        assert f"--ground: {paper['ground']};" in block
        assert f"-ground: {paper['panel']};" in block or f"--modal-bg: {paper['panel']};" in block
        # An outline is blend.css's `--line`: 13% of the ink over the ground.
        ink = re.search(r"--ink: (#[0-9a-f]{6});", block)[1]
        mixed = [round(int(paper["ground"][i : i + 2], 16) * 0.87 + int(ink[i : i + 2], 16) * 0.13) for i in (1, 3, 5)]
        assert all(abs(a - int(paper["line"][i : i + 2], 16)) <= 1 for a, i in zip(mixed, (1, 3, 5), strict=True)), mixed


def test_every_window_draws_the_same_tiles():
    """The page's drawing is the source of the picture; Python and the splash keep it as ten lines of letters."""
    art = INDEX[INDEX.index('<symbol id="open-tiles"'):]
    art = art[: art.index("</symbol>")]
    assert f'viewBox="0 0 {opening.ART[0]} {opening.ART[1]}"' in art
    drawn = {}
    subject = -1
    for part in re.finditer(r'<g>|<path(?: class="is-(\w+)")? d="([^"]*)"', art):
        if part[0] == "<g>":
            subject += 1
        elif part[1] != "edge":
            kind = subject + 7 * {None: 0, "mid": 1, "new": 2}[part[1]]
            for x, y in re.findall(r"M([\d.]+) ([\d.]+)l10.7 6.2v12.3l-10.7 6.2-10.7 -6.2v-12.3z", part[2]):
                drawn[float(x), float(y) + 12.35] = kind
    tiles = opening.tiles()
    assert len(tiles) == len(drawn) == 81
    for (x, y), kind in drawn.items():
        near = [k for tx, ty, k in tiles if abs(tx - x) <= 0.11 and abs(ty - y) <= 0.06]
        assert near == [kind], (x, y)
    # Laid a subject at a time, its oldest notes first.
    assert [k % 7 for _, _, k in tiles] == sorted(k % 7 for _, _, k in tiles)
    # A name is one variable whatever its case in PowerShell, so the picture and the tiles made from it have two.
    copy = PS1[PS1.index("$notebook = @("):]
    assert tuple(re.findall(r'"([a-u.]{22})"', copy[: copy.index("$tileTones")])) == opening.TILES
    for mode in ("dark", "light"):
        table = re.search(rf"\b{mode} = @\((.*?)\n    \)", PS1, re.S)
        assert re.findall(r'"(#[0-9a-f]{6})"', table[1]) == opening.tile_colours(mode), mode
    assert launcher_loading._LOADING_HTML.count('<path class="tile"') == 81


def test_the_page_between_shows_the_picture_whole():
    """The desktop window goes through origin-bridge.html on its way to the app; it showed the old mark for a moment
    between two copies of the same picture."""
    svg = (REPO / "frontend" / "open-tiles.svg").read_text(encoding="utf-8")
    shapes = re.findall(r'<path fill="var\(--t(\d+)\)" d="([^"]+)"/>', launcher_loading._art().replace('class="tile" ', ""))
    assert re.findall(r'<path class="t(\d+)" d="([^"]+)"/>', svg) == shapes and len(shapes) == 81
    light, dark = svg[: svg.index("</style>")].split("@media (prefers-color-scheme:dark)")
    for mode, rules in (("light", light), ("dark", dark)):
        assert re.findall(r"\.t\d+\{fill:(#[0-9a-f]{6})\}", rules) == opening.tile_colours(mode), mode
        assert f".edge{{fill:none;stroke:{opening.PAPER[mode]['line']}}}" in rules
    bridge = (REPO / "frontend" / "origin-bridge.html").read_text(encoding="utf-8")
    assert 'src="/open-tiles.svg"' in bridge and "Your notes, pieced together" in bridge
    bridge = (REPO / "frontend" / "css" / "origin-bridge-lazy.css").read_text(encoding="utf-8")
    rule = bridge[bridge.index(".boot-splash.is-bridge {"):][:700]
    assert f"light-dark({opening.PAPER['light']['ground']}, {opening.PAPER['dark']['ground']})" in rule
    for line in ("flex-basis: calc(50% - 17.5rem);", "width: min(16rem, 34dvh);", "height: calc(min(16rem, 34dvh) * 204 / 261 + 1.75rem);"):
        assert line in rule, line


def test_the_tiles_wear_the_pages_colours():
    shades = {m: opening.SHADES[m] for m in ("light", "dark")}
    for at, prop in ((0, "--tile-new"), (1, "--tile-old")):
        pair = [f"oklch(from var(--subject) {shades[m][at][0]:g} {shades[m][at][1]:g} h)" for m in ("light", "dark")]
        assert f"  {prop}: light-dark({pair[0]}, {pair[1]});" in BLEND_CSS
    hues = re.findall(r"#open-tiles > g:nth-of-type\(\d\) \{\n  --subject: oklch\(0\.62 0\.13 (\d+)\);", BLEND_CSS)
    assert tuple(map(int, hues)) == opening.SUBJECTS
    assert "#open-tiles .is-mid {\n  fill: color-mix(in oklab, var(--tile-new) 46%, var(--tile-old));" in BLEND_CSS


def test_the_splash_falls_back_to_the_same_colours():
    for mode in ("dark", "light"):
        table = re.search(rf"\b{mode}\s*=\s*@\{{(.*?)\}}", PS1, re.S)
        assert table, mode
        found = dict(re.findall(r'(\w+)\s*=\s*"(#[0-9a-f]{6})"', table[1]))
        assert found == opening.colours({})[mode], mode


def _splash_box(name: str) -> list[int]:
    consts = {k: int(v) for k, v in re.findall(r"^\s*\$([A-Z_]+)\s*= (\d+)", PS1, re.M)}

    def number(text: str) -> int:
        text = re.sub(r"\$([A-Z_]+)", lambda m: str(consts[m[1]]), text)
        assert re.fullmatch(r"[\d\s()+*/-]+", text), text
        return int(eval(text))  # noqa: S307 - digits and operators only

    place = re.search(rf"\${name}\.Location\s*= New-Object System\.Drawing\.Point\((.+), (.+?)\)\s*$", PS1, re.M)
    size = re.search(rf"\${name}\.Size\s*= New-Object System\.Drawing\.Size\((.+), (.+?)\)\s*$", PS1, re.M)
    return [number(v) for v in (*place.groups(), *size.groups())]


def test_the_splash_is_drawn_at_the_screens_own_resolution():
    """Undeclared, Windows stretched a 100% picture: at 200% each letter was 2x2 blocks (owner's screenshot).
    What is set after `Set-Scale` has run goes through `Px`, or it would be a 100% size on a grown window."""
    aware = PS1.index("SetProcessDPIAware()\n    $screenDc")
    assert aware < PS1.index("New-Object System.Windows.Forms.Form")
    scaled = PS1.index("\n  Set-Scale $form\n")
    assert scaled > PS1.index("$form.Controls.AddRange(")
    after = PS1[scaled:]
    assert not re.findall(r"System\.Drawing\.Size\(\d", after)
    assert not re.findall(r"\.(?:Width|Height|Left|Top)\s*=\s*\d", after)
    assert not re.findall(r"\$(?:WIDTH|HEIGHT|ART_W|PANEL_H)\b", after)


def test_the_picture_keeps_its_size_and_its_place_in_every_window():
    """It was the mark and the bar until 2026-12-27; the tiles are both now. The splash is a small window and the others
    fill the app's own, so the splash shares the size, and the loading window the place too."""
    art, title, tag, status, count, panel = (_splash_box(n) for n in ("art", "title", "tag", "status", "count", "list"))
    assert art[2:] == [245, 191] and abs(art[0] * 2 + art[2] - 520) <= 1
    assert title[1] - (art[1] + art[3]) == 28 and title[1] + 34 == tag[1]
    assert tag[1] + 20 < status[1] and status[1] + 20 == count[1]
    # Details stands where the picture and the name are, and covers nothing else.
    assert panel[1] + panel[3] <= status[1]

    page = launcher_loading._LOADING_HTML
    assert "margin-top: max(24px, calc(50vh - 280px));" in page and "  flex-basis: calc(50% - 17.5rem);" in BLEND_CSS
    assert "width: min(256px, 34vh); aspect-ratio: 261 / 204; margin: 0 auto 28px;" in page
    assert "  width: min(16rem, 34dvh);\n  aspect-ratio: 261 / 204;\n  margin: 0 auto 1.75rem;" in BLEND_CSS
    assert ".name { font-size: 24px; line-height: 34px; font-weight: 600; }" in page
    assert "margin: auto 0 32px;" in page and "  margin-block: auto 2rem;" in BLEND_CSS


def test_the_lock_screen_stands_where_the_opening_stood():
    forms = (REPO / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    assert '.boot-splash,\n#lock-overlay:not([data-mode="prompt"]) {' in SHELL_CSS
    card = forms[forms.index('#lock-overlay:not([data-mode="prompt"]) .lock-card {'):]
    for line in ("background: none;", "box-shadow: none;", "line-height: 34px;"):
        assert line in card[:900], line
    assert '["lock-emblem", 64, true]' in (REPO / "frontend" / "js" / "phone-shell.js").read_text(encoding="utf-8")


def test_the_loading_window_opens_where_the_splash_stopped():
    """The splash counts the running step as half done. The window counted it
    as not started, so its bar ran backwards at the handoff (90% to 80%)."""
    assert "$done + 0.5" in PS1
    assert "var mmHalf = mmSteps.length ? 0.5 : 0;" in launcher_loading._LOADING_HTML


def test_saving_the_look_writes_the_colours_for_the_next_splash(client):
    from tessellate.core.config import resolved_data_dir

    state = {"opening-hue": "#0e9f6e", "theme": "dark"}
    saved = client.put("/preferences", json={"ui_state": state})
    assert saved.status_code == 200
    kept = json.loads((Path(resolved_data_dir()) / opening.FILE_NAME).read_text(encoding="utf-8"))
    assert kept == opening.colours(state)


def test_the_app_mirrors_the_hue_it_wears():
    tools = (REPO / "frontend" / "js" / "ai-tools.js").read_text(encoding="utf-8")
    assert '  "opening-hue",\n' in tools
    assert 'prefs.set("opening-hue", hue)' in tools
    boot = (REPO / "frontend" / "js" / "theme-boot.js").read_text(encoding="utf-8")
    assert '_r.style.setProperty("--opening-hue", pref("opening-hue", ""))' in boot
