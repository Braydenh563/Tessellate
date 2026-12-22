"""Source text: the observer, the CSS and rimEdge are wiring whose behaviour was
measured in the running app (numbers below); the counts route is asserted live.

INBOX 2026-12-13 (the owner): the delete-space dropdown "adds scrollbars to
the popup then collapses again".

Cause, measured by a sweep at 1280x800 with glass on: `.card.space-dialog` has
`backdrop-filter`, which makes the dialog the containing block of a
`position: fixed` child, so the select's list, escaped *into* the dialog, was
drawn at 694,274 instead of under its opener at 325,472 and widened the
dialog's scroll box (scrollHeight 427 over clientHeight 268, scrollWidth 662
over 542): the scrollbars, and the scroll that closed the list. A moved panel
(`translate`, panel-movable.js) does the same. The list now goes to the top
layer as a manual popover, where no ancestor can contain or clip it.

An empty space (no rows in any space-scoped table) skips the choice: the
dropdown hides and the button says "Delete space"."""
from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent


def _place_observer() -> str:
    menus = frontend_text("menus.js")
    body = menus[menus.index("function wireEscapedActionMenu") :]
    return body[body.index("const escapeTarget") : body.index("observer.observe(menu")]


def _helper(name: str) -> str:
    menus = frontend_text("menus.js")
    body = menus[menus.index(f"function {name}(") :]
    return body[: body.index("\n  }\n") + 4]


def test_a_list_escaped_into_a_dialog_goes_to_the_top_layer():
    body = _place_observer()
    lift = _helper("liftMenuToTopLayer")
    assert 'menu.popover = "manual"' in lift
    assert "menu.showPopover()" in lift
    # Shown in the top layer before it is placed, so `place()` measures where it is drawn.
    assert "target !== document.body) liftMenuToTopLayer(menu, target)" in _helper("escapeMenuInto")
    assert body.index("escapeMenuInto(menu, target)") < body.index("place();")


def test_the_top_layer_list_leaves_it_when_it_goes_home():
    body = _place_observer()
    assert "homeParent.insertBefore(dropMenuFromTopLayer(menu), homeNext)" in body
    drop = _helper("dropMenuFromTopLayer")
    assert "hidePopover()" in drop
    assert 'removeAttribute("popover")' in drop


def test_a_dialog_that_closes_closes_its_list():
    lift = _helper("liftMenuToTopLayer")
    assert 'addEventListener("close"' in lift and "closeActionMenus" in lift


def test_the_popover_defaults_do_not_move_the_list():
    css = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    rule = css[css.index(".action-menu-escaped[popover]") :]
    rule = rule[: rule.index("}")]
    assert "inset: auto" in rule and "margin: 0" in rule


def test_counts_say_whether_the_space_is_empty(client):
    sid = client.post("/spaces", json={"name": "Empty one"}).json()["id"]
    assert client.get(f"/spaces/{sid}/counts").json()["empty"] is True
    client.post("/entries", json={"content": "one"}, headers={"X-Workspace-ID": sid})
    assert client.get(f"/spaces/{sid}/counts").json()["empty"] is False


def test_an_empty_space_skips_the_choice():
    js = frontend_text("batch-space.js")
    body = js[js.index("function rmSpace") : js.index("async function spaceDeleteSubmit")]
    assert "c.empty" in body
    assert '"Delete space"' in body
    assert "shell.hidden" in body and "fateLabel.hidden" in body


def test_a_press_outside_a_panels_box_names_no_edge():
    """The list hangs outside the dialog but is its DOM child: a row above the
    dialog read as the top edge ("n", t < 6 for any t below zero), so the press
    started a resize and its click never reached the row (sweep: the 7 rows above
    the dialog's top picked nothing, the 7 inside it picked)."""
    import json
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = frontend_text("panel-movable.js")
    body = js[js.index("panelAdopt.rimEdge = ") + len("panelAdopt.rimEdge = ") : js.index("};\n", js.index("panelAdopt.rimEdge = ")) + 2]
    script = f"const f = {body.strip().rstrip(';')};\n" + (
        "const r = {top: 100, bottom: 300, left: 100, right: 400};"
        "console.log(JSON.stringify([f(r, 200, 40), f(r, 50, 200), f(r, 200, 103), f(r, 105, 105), f(r, 200, 200)]));"
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["", "", "n", "nw", ""]
