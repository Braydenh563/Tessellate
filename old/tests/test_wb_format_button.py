"""INBOX 1322a: a Format button beside Library in the whiteboard top bar."""
from tests._app_js import frontend_text, index_html_text
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_format_button_beside_library_and_wired():
    html = (ROOT / "frontend/index.html").read_text()
    lib = html.index('id="wb-add-note"')
    fmt = html.index('id="wb-format-btn"')
    assert 0 < fmt - lib < 600
    js = (ROOT / "frontend/js/whiteboard-format.js").read_text()
    assert 'on("wb-format-btn", "click", () => wbFormatToggle())' in js
    assert "wbFmtMarkButton(true)" in js and "wbFmtMarkButton(false)" in js


def test_format_button_in_help():
    from tessellate.ai import help_chat

    body = next(t["body"] for t in help_chat.HELP_TOPICS if t["id"] == "board-format")
    assert "top bar's Format button" in body
    cmds = (ROOT / "frontend/js/whiteboard-commands.js").read_text()
    assert "top bar button" in cmds


def test_the_format_button_is_on_a_map_too() -> None:
    """The owner, 2026-10-19: on a map the Format panel was "useless and empty", so the button was hidden there. It
    holds the map's look now (MINDMAP_PLAN 12.6), so the button stands where it does on a board."""
    source = frontend_text("whiteboard-map.js")
    body = source[source.index("function wbSyncToolSurfaces(") :]
    body = body[: body.index("\n}\n")]
    assert "wb-format-btn" not in body and "format.hidden" not in body
    assert 'id="wb-map-look"' in index_html_text()
