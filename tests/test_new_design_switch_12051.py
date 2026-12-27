"""Source text: what the switch does ends in a page read again, which no test page can follow.

The new design has a switch in the app: the owner could not find it, and the desktop window has no address bar to
type `?design=blend` into (L-ui-modernisation-12051)."""

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def _js(name: str) -> str:
    return (FRONTEND / "js" / name).read_text(encoding="utf-8")


def test_the_switch_is_in_appearance_and_on_until_the_old_one_is_chosen():
    #: On since the owner's "Make it the default" (2026-12-27); it was a preview, off until chosen, before that.
    page = (FRONTEND / "surfaces" / "settings.html").read_text(encoding="utf-8")
    look = page[page.index('data-fold-key="appearance-look" data-look-now') : page.index('data-fold-key="appearance-themes">')]
    assert re.search(r'<input type="checkbox" id="design-toggle">\s*<span>\s*New design\s*<small', look)
    assert 'design: { default: "blend"' in _js("prefs.js")
    assert '$("design-toggle").checked = prefs.get("design") !== "now"' in _js("settings-appearance.js")


def test_a_press_keeps_the_choice_and_reads_the_page_again_without_the_address_deciding():
    wired = _js("settings-controls-appearance.js")
    pressed = wired[wired.index('wire("design-toggle")') :]
    #: Kept at the press: a pane's Reset sets several rows in one go, before the page goes.
    assert pressed.index('prefs.set("design"') < pressed.index("afterFrames(() => prefs.design(") < pressed.index("\n  });")
    body = _js("status-late.js")
    body = body[body.index("prefs.design = ") :]
    kept, dropped, reload = (body.index(word) for word in ('prefs.set("design"', 'searchParams.delete("design")', "location.reload()"))
    assert kept < dropped < reload


def test_the_new_design_says_what_it_is_once_with_the_way_back():
    said = _js("blend.js")
    said = said[said.index('sessionStorage.removeItem("design-new")') :]
    assert '["Old design", () => lazyScript("/js/status-late.js").then(() => prefs.design("now"))]' in said[:400]


def test_it_can_be_found_and_put_back():
    assert '{ key: "design", id: "design-toggle", on: "blend", base: "blend" }' in _js("settings-rows.js")
    assert '"set-design": { settings: "appearance", el: "design-toggle" }' in _js("reveal-targets.js")
    assert 'reveal: "set-design"' in _js("app-features.js")
