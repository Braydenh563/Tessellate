"""Source text: the shipped block is lifted out and run in node, since the page needs a browser.

Share a look as one line of text (L-ui-modernisation-8501).

The shipped LOOK FILE block, run under node: every theme and 200 random looks come back whole, and a hostile
line is proved as a hostile file is."""

from __future__ import annotations

import json
from pathlib import Path

from tests.test_look_share_1108 import SETTINGS, _block, _run

ROOT = Path(__file__).resolve().parent.parent


def test_every_theme_and_random_looks_round_trip():
    bad = _run(
        r"""
        const L = settingsLook.lookText;
        let seed = 8501;
        const rnd = (n) => (seed = (seed * 48271) % 2147483647) % n;
        const pick = (list) => list[rnd(list.length)];
        const hex = () => "#" + rnd(1 << 24).toString(16).padStart(6, "0");
        const any = {
          theme: () => pick(["light", "dark", "system"]), palette: () => pick([...PALETTES.map((p) => p.id), "own"]),
          "palette-own": () => `${hex()}/${pick(["monochromatic", "analogous", "complementary", "triadic"])}`,
          accent: () => pick(ACCENTS.map((a) => a.name)), "accent-custom": hex,
          "page-bg": () => pick([hex(), `linear-gradient(135deg, ${hex()} 0%, ${hex()} 100%)`]),
          font: () => pick(["system", "serif", "literata"]), glass: () => pick(["on", "off"]), radius: () => String(rnd(23)),
          "glass-opacity": () => String(rnd(101)), "note-font": () => pick(["app", "mono"]), bgArt: () => pick(["on", "off"]),
        };
        const themes = Object.keys(any);
        const bad = [];
        for (let i = 0; i < 200; i += 1) {
          const values = {};
          for (const key of themes) if (rnd(2)) values[key] = any[key]();
          //: A look worn as Yours always holds the colour it is made from; without it the palette is refused.
          if (values.palette === "own") values["palette-own"] ||= any["palette-own"]();
          if (!Object.keys(values).length) values.radius = "4";
          const line = L.text(values, i % 3 ? "" : "ocean");
          const back = L.parse(`Here is mine: ${line} enjoy it`);
          const sorted = (o) => JSON.stringify(Object.keys(o).sort().map((k) => [k, o[k]]));
          if (line.includes("\n") || back.error || back.skipped.length || sorted(back.values) !== sorted(values)
            || back.preset !== (i % 3 ? "" : "ocean")) bad.push({ line, back });
        }
        console.log(JSON.stringify(bad.slice(0, 3)));
        """
    )
    assert bad == []


def test_every_theme_round_trips():
    boot = _block((ROOT / "frontend/js/theme-boot.js").read_text(encoding="utf-8"), "const LOOK = {", "\n};")
    body = boot + _block(SETTINGS, "const THEME_PRESETS = {", "\n};").replace("const THEME_PRESETS", "const REAL")
    bad = _run(
        body + """
        const L = settingsLook.lookText;
        const bad = [];
        for (const [name, { values }] of Object.entries(REAL)) {
          const kept = Object.fromEntries(Object.entries(values).filter(([k]) => LOOK_KEYS.includes(k)));
          const back = L.parse(L.text(kept, name in THEME_PRESETS ? name : ""));
          if (back.error || back.skipped.length || JSON.stringify(back.values) !== JSON.stringify(Object.fromEntries(
            LOOK_KEYS.filter((k) => k in kept).map((k) => [k, String(kept[k])])))) bad.push([name, back]);
        }
        console.log(JSON.stringify([Object.keys(REAL).length, bad]));
        """
    )
    assert bad == [31, []]  # the four glass looks joined the twenty-seven


def test_the_line_lists_keys_in_look_order():
    line = _run('console.log(JSON.stringify(settingsLook.lookText.text({radius:"16", font:"serif", palette:"sage"}, "")))')
    assert line == "Tessellate look: palette=sage font=serif radius=16"


def test_hostile_lines_apply_nothing_they_cannot_prove():
    lines = [
        "", "hello", "Tessellate look:", "Tessellate look: enjoy",
        "Tessellate look: page-bg=url(https%3A%2F%2Fexample.com%2Fa.png)",
        "Tessellate look: page-bg=linear-gradient(red%2C%20url(x))",
        "Tessellate look: __proto__=x constructor=y toString=z",
        "Tessellate look: accent-custom=red%3Bbackground%3Aurl(x) radius=NaN palette=%E0%A4%A",
        "Tessellate look: palette-own=%23123456%2Ftriadic%7Dbody%7B preset=__proto__",
        "Tessellate look: palette=<img%20src=x%20onerror=alert(1)>",
        "x" * 100000,
    ]
    out = _run(f"console.log(JSON.stringify({json.dumps(lines)}.map((t)=>settingsLook.lookText.parse(t))))")
    for line, check in zip(lines, out):
        assert check["values"] == {} and check["preset"] == "" and check["error"], (line[:80], check)


def test_unknown_keys_are_skipped_and_said():
    out = _run('console.log(JSON.stringify(settingsLook.lookText.parse("Tessellate look: radius=8 sound=loud")))')
    assert out["values"] == {"radius": "8"} and out["skipped"] == ["sound (not part of a look)"]
