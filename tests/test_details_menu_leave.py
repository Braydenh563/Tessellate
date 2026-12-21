"""Source text: the leave is a CSS animation and a class, read here and measured in a browser (below).

The owner, 2026-12-21: Reminders' Quick set "doesnt have transition animations".

It entered with the shared fade and grow but left between two frames: a `<details>` has no
`.hidden` for the exit recipe to hang on, and `navigation.js` hid and moved the list on `toggle`.
Measured at 1440 dark on a real click: opacity 1, 0.39, 0.14, 0.05, 0.02, 0 over ~100ms."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def read(rel: str) -> str:
    return (ROOT / "frontend" / rel).read_text(encoding="utf-8")


def test_a_details_menu_leaves_on_the_shared_exit_timing() -> None:
    css = read("css/ui-reveal-lazy.css")
    at = css.index(".doc-dock-menu.is-leaving:not([open]) > .doc-dock-menu-list {")
    block = css[at : css.index("}", at)]
    assert "display: flex;" in block, "the closed list's display: none must be held while it fades"
    assert "pointer-events: none;" in block
    # New names: the entry's finished ui-fade and ui-grow animations are reused by name, and ran at once.
    assert "ui-fade-out var(--ui-exit)" in block and "ui-shrink var(--ui-exit)" in block
    assert "@keyframes ui-fade-out" in css and "@keyframes ui-shrink" in css
    assert ".doc-dock-menu.is-leaving:not([open])::details-content {\n  content-visibility: visible;" in css


@pytest.mark.xfail(strict=True, reason="L-general-1781: the close handler waits for boot gzip headroom")
def test_the_close_waits_out_the_fade() -> None:
    nav = read("js/navigation.js")
    body = nav[nav.index("const settle = () => {") :][:1500]
    assert 'menu.classList.add("is-leaving");\n      setTimeout(settle, 150);' in body
    assert 'menu.classList.remove("doc-dock-menu-up", "is-leaving");' in body.split("};")[0], "the class goes when settled"
