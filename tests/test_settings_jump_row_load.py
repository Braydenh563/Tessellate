"""Source text: the fault is a load order, which only shows in a browser that has not opened Settings.

A lazy bundle's file that reads a `window.*Kit` as it loads needs the file that makes the kit
before it in the same bundle. The Settings jump row (2026-12-22) was hung on `SettingsControlsKit`
from settings-pane-tools.js, which the search box loads without the Settings window: the script
threw, and no word inside Settings was found until Settings had been opened once."""

from __future__ import annotations

import re

from tests._app_js import JS_DIR, lazy_modules_source

_MADE = re.compile(r"^  window\.(\w+Kit) (?:\|\|)?= ", re.M)
_READ = re.compile(r"^  (?:const [^=\n]+ = )?window\.(\w+Kit)\b(?! = |\?\.)", re.M)


def test_a_bundle_loads_a_kit_before_the_files_that_need_it() -> None:
    source = {path.name: path.read_text(encoding="utf-8") for path in JS_DIR.glob("*.js")}
    makers: dict[str, set[str]] = {}
    for name, text in source.items():
        for kit in _MADE.findall(text):
            makers.setdefault(kit, set()).add(name)
    rows = re.findall(r"^\s*(?:LAZY_MODULES\.)?(\w+)(?:: | = )\[(.*?)\]", lazy_modules_source(), re.M | re.S)
    assert len(rows) > 100 and "SettingsControlsKit" in makers
    bundles = {bundle: set(re.findall(r'"/js/([^"]+)"', row)) for bundle, row in rows}
    asks = {b: {n for n, text in source.items() if f'ensureModule("{b}")' in text} for b in bundles}
    #: These wait for the characters bundle whoever asks (`CHARACTER_DEPENDENTS`), so what it makes is there first.
    after_characters = re.findall(r'"(\w+)"', re.search(r"CHARACTER_DEPENDENTS = \[(.*?)\]", source["lazy-entries.js"]).group(1))
    assert "companionSettings" in after_characters
    early = []
    listed: dict[str, list[str]] = {}
    for bundle, row in rows:
        #: `...LAZY_MODULES.graph` loads that bundle's files first.
        files = [f for base, own in re.findall(r'\.\.\.LAZY_MODULES\.(\w+)|"/js/([^"]+)"', row) for f in ([own] if own else listed.get(base, []))]
        listed[bundle] = files
        for at, name in enumerate(files):
            for kit in set(_READ.findall(source.get(name, ""))):
                made = makers.get(kit, set())
                #: Or every file that asks for the bundle is only ever loaded by bundles that make the kit: then it is
                #: there before the ask (graph3d, asked for by the graph's own drawing file).
                holders = [has for has in bundles.values() if has & asks[bundle]]
                asked_after = holders and all(made & has for has in holders) and asks[bundle] <= set().union(*holders)
                before = set(files[: at + 1]) | (bundles["characters"] if bundle in after_characters else set())
                if not made & before and not asked_after:
                    early.append(f"{bundle}: {name} reads {kit} before it exists")
    assert not early, early
