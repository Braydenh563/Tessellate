"""Source text: the shipped lexicon is run in node, and its wiring to the page is read.

A palette said in words, and how much of its colour the page carries (L-ui-modernisation-8501).

No model: own-palette.js holds the words, node runs the shipped file, tests/_colour_model.py measures what it makes."""

from __future__ import annotations

import json
import re

from tests._colour_model import floor, measure, tokens
from tests._repo_files import ROOT
from tests.test_own_palette_8501 import KINDS, run

#: The hue family a person would name for the accent of each phrase (LOOK.own's own colour words, loosely grouped).
FAMILY = {
    "blue": "sky|stormy sea|ocean at midnight|rain|winter lake|frosty morning|denim|blue forest|navy|a calm river|starry night|cobalt|ice",
    "green": "forest|autumn forest|mossy wood|herb garden|emerald|spring meadow|jungle|old pine|sage|matcha|jade|a leafy park|cactus",
    "brown": "rainy library|coffee|cosy cabin|leather books|chocolate|espresso|walnut desk|brown|rainy library in autumn light",
    "orange": "autumn|sunset|sunny beach|honey|pumpkin|golden dunes|foxes|desert|amber|sunflowers|terracotta",
    "red": "fire|cherry red|volcano|strawberries|crimson|chilli|ember",
    "pink": "blossom|sakura|pink|rose wine|berries|candy|peonies",
    "purple": "lavender|dusk|purple rain|grapes|violet|magic|twilight|lilac|heather",
}
NAMES = {
    "blue": {"blue", "cyan", "teal"}, "green": {"green", "olive", "teal", "yellow"}, "brown": {"orange", "red", "yellow"},
    "orange": {"orange", "yellow", "red"}, "red": {"red", "rose"}, "pink": {"rose", "plum", "red"}, "purple": {"violet", "plum"},
}


def _said(phrases):
    return run(f"console.log(JSON.stringify({json.dumps(phrases)}.map((p)=>{{const m=LOOK.own.words(p);const [L,C,h]=m.hex?LOOK.own.lchOf(m.hex):[];"
               "return {...m,L,C,deg:((h*180)/Math.PI+360)%360}})))")


def _family(degrees):
    source = (ROOT / "frontend" / "js" / "own-palette.js").read_text(encoding="utf-8")
    hues = re.findall(r'\[(\d+), "(\w+)"\]', source.split("const HUES", 1)[1].split("];", 1)[0])
    return next(name for up_to, name in hues if degrees < int(up_to))


def test_phrases_land_in_the_family_a_person_would_name():
    phrases = [(family, p) for family, line in FAMILY.items() for p in line.split("|")]
    assert len(phrases) >= 60
    wrong = [(p, family, _family(m["deg"]), m["hex"]) for (family, p), m in zip(phrases, _said([p for _, p in phrases]))
             if not m["hex"] or _family(m["deg"]) not in NAMES[family]]
    assert not wrong, wrong


def test_the_same_words_are_the_same_palette_and_a_word_it_does_not_know_is_said():
    a, b, odd, none, empty = _said(["Rainy library", "rainy  LIBRARY!", "zorp forest", "zorp", ""])
    assert a == b and a["kind"] == "complementary"
    assert odd["hex"] and odd["unknown"] == ["zorp"] and odd["known"] == ["forest"]
    assert none["hex"] == "" and none["unknown"] == ["zorp"] and empty["hex"] == ""


def test_tone_words_set_how_much_the_page_carries():
    pale, deep, plain = _said(["pale sky", "moody ocean", "ocean"])
    assert [pale["depth"], deep["depth"], plain["depth"]] == ["hint", "deep", "tinted"]
    assert not (pale["unknown"] or deep["unknown"])


def test_every_depth_reads():
    seeds = ["#ffee58", "#0000ff", "#ff0000", "#00ff00", "#8a5a3b", "#33507f", "#d0628f", "#808080", "#c4452f", "#1f8a83", "#7a55c7", "#111111"]
    depths = ["hint", "tinted", "deep"]
    made = run(f"console.log(JSON.stringify({json.dumps(seeds)}.map((s)=>{json.dumps(KINDS)}.map((k)=>{json.dumps(depths)}.map((d)=>LOOK.own.palette(s,k,d))))))")
    base = {mode: tokens("own", mode) for mode in ("light", "dark")}
    low = [(seed, kind, depth, mode, pair, round(value, 2))
           for seed, kinds in zip(seeds, made) for kind, row in zip(KINDS, kinds) for depth, palette in zip(depths, row)
           for mode in ("light", "dark") for pair, value in measure(base[mode] | palette[mode], mode).items() if value < floor(pair) - 0.005]
    assert not low, f"{len(low)} short, e.g. {low[:8]}"


def test_a_depth_is_kept_and_only_a_known_one():
    good, old, bad = run("console.log(JSON.stringify(['#35627c/analogous/deep','#35627c/analogous','#35627c/analogous/x'].map(LOOK.own.css)))")
    assert good and old and good != old and bad == ""
    looks = (ROOT / "frontend" / "js" / "settings-looks.js").read_text(encoding="utf-8")
    assert "(\\/(tinted|deep))?" in looks, "a look shared as text would lose its depth"


def test_make_your_own_is_on_the_first_view_and_opens_the_words():
    page = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    first = page.split("data-look-now open", 1)[1].split("</details>", 1)[0]
    assert "data-look-make>Make your own" in first
    js = (ROOT / "frontend" / "js" / "settings-appearance.js").read_text(encoding="utf-8")
    body = js.split("function makeALook()", 1)[1].split("\n  }", 1)[0]
    assert '$("own-words").focus(' in body and "afterFrames(" in body


def test_your_own_palette_changing_under_its_one_name_is_seen():
    """From one palette of your own to another the root still says "own": the kept accent answered with the last one, so
    the emblem and every swatch stayed a look behind (measured #1f7392 on a green look)."""
    js = ROOT / "frontend" / "js"
    assert "LOOK.turn = (LOOK.turn || 0) + 1" in (js / "theme-boot.js").read_text(encoding="utf-8")
    worn = (js / "settings.js").read_text(encoding="utf-8").split("currentAccentHex.worn = ", 1)[1].split("};", 1)[0]
    assert "LOOK.turn" in worn
    own = (js / "own-palette.js").read_text(encoding="utf-8")
    assert 'changeWithUndo("Palette", "Palette: Yours."' in own, "choosing Yours has an Undo as every palette has"
