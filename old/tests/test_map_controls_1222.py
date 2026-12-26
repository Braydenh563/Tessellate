"""Source text: which bar, menu or panel holds a control is a fact about the markup; what a control does is run in node where it can be.

One place for each map control (MINDMAP_PLAN 12.6, 2026-12-23).

The owner: "if existing features dont meet modern day or design standards, fix, improve, and redesign them". A map's look
was a window over the map it changed, opened from four places, while the Format button was hidden on a map."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tests._app_js import frontend_text, index_html_text

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"


def _src(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _node(script: str):
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout)


def test_the_look_of_a_map_is_in_the_format_panel_and_nowhere_over_the_map():
    html = index_html_text()
    body = html[html.index('id="wb-format-body"') :]
    assert 'id="wb-map-look"' in body[: body.index("</aside>")]
    dialogs = _src("whiteboard-map-dialogs.js")
    opened = dialogs[dialogs.index("function wbMapThemeDialog() {") :].split("\n}\n")[0]
    assert "wbFormatOpen(null" in opened and "showModal" not in opened and "openSheet" not in opened
    assert "format.hidden" not in _src("whiteboard-map-strip.js"), "the Format button is on a map as on a board"
    assert "wbMapThemeDialog.sync()" in _src("whiteboard-format.js"), "the panel reads the map again after an Undo"


def test_the_panel_has_three_groups_and_every_theme_field_is_in_one():
    theme = _src("whiteboard-map-theme.js")
    groups = theme[theme.index("WB_MAP_THEME_GROUPS = [") :]
    groups = groups[: groups.index("\n];")]
    assert re.findall(r'label: "(\w+)"', groups)[:1] == ["Map"]
    for label in ("Map", "Topics", "Lines"):
        assert f'label: "{label}"' in groups
    assert '"edge_style"' in groups, "the line shape left the dock for the Lines group"


def test_the_dock_and_the_sidebar_repeat_no_command():
    html = index_html_text()
    for gone in ("wb-map-link-style", "wb-map-places-help", "wb-side-map-look", "wb-side-map-expand", "wb-side-map-fold", "wb-side-map-tidy"):
        assert f'id="{gone}"' not in html, gone
        assert gone not in frontend_text("whiteboard.js"), gone
    #: Each job keeps its one place.
    for kept in ("wb-map-fold-all", "wb-map-expand-all", "wb-map-tidy", "wb-map-theme-item"):
        assert html.count(f'id="{kept}"') == 1, kept


def test_the_word_for_a_box_on_a_map_is_topic():
    for name in ("whiteboard-map-edit.js", "whiteboard-map-link.js", "whiteboard-map-tidy.js", "whiteboard-map-record.js", "whiteboard-present.js", "whiteboard-ctxmenu.js"):
        said = re.findall(r'(?:toast|smallButton|sub|row)\((?:"[^"]*", )?["`]([^"`]*)["`]', _src(name))
        assert not [words for words in said if re.search(r"\bnodes?\b", words)], name


def test_a_topic_slides_clear_of_a_panel_and_of_a_phones_edge_with_its_own_buttons():
    """The Outline stood over the centre topic (x 102 under a panel that ends at 333), and a centre topic at x 25 on a
    phone had its + and link buttons cut off at -17."""
    src = _src("whiteboard-groups.js")
    fn = src[src.index("  function wbRevealAcross(") :]
    fn = fn[: fn.index("\n  }\n") + 5]
    area = "{left:0,right:390}"
    got = _node(
        f"{fn}\nconsole.log(JSON.stringify(["
        f"wbRevealAcross({area},25,168),"  # the phone's edge
        f"wbRevealAcross({area},60,300),"  # clear already
        f"wbRevealAcross({area},25,380),"  # too wide to clear both sides
        f"wbRevealAcross({area},200,400),"  # past the right side
        "wbRevealAcross({left:333,right:1440},102,302)]))"
    )
    assert got == [23, 0, 0, -24, 279]
    opened = _src("whiteboard-library.js")
    assert "wbQueueReveal.opened(showing);" in opened
    assert "if (already || !wbIsMap()) return;" in src, "only as the sidebar opens, never at a tab change"


def test_the_strip_steps_aside_while_a_name_is_typed():
    edit = _src("whiteboard-textedit.js")
    begin = edit[edit.index("function wbBeginTextEdit(") :]
    assert "wbQueueSelectionBar();" in begin[: begin.index("contentEl.focus({ preventScroll: true });")]


def test_a_maps_thumbnail_paints_its_centre_as_the_canvas_does():
    """The centre has no branch colour, so its block was white paper in the gallery and blue on the canvas."""
    assert 'mapPreviewCentre(board, item) ? "board-minimap-root"' in _src("map-preview.js")
    css = frontend_text("css/07-whiteboard-misc.css")
    assert re.search(r"\.board-minimap-root \{\s*fill: var\(--accent\)", css)


def test_a_phone_can_write_a_map_as_a_document():
    """The phone's Board menu is drawn from the commands list, which had this row for boards only."""
    commands = (ROOT / "frontend" / "js" / "whiteboard-commands.js").read_text(encoding="utf-8")
    row = next((line for line in commands.splitlines() if 'wbClickId("wb-map-to-doc")' in line), "")
    assert 'surface: "map"' in row and 'menu: "Write map as a document"' in row
