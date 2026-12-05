"""VC9 (UI_MODERNISATION, vendored capabilities): a space's icon comes from the
one icon picker (`pickIconOrEmoji`, all the Phosphor glyphs), not from an
eighteen-glyph grid of its own. The server still refuses anything that is not
a `ph-` name (`_validate_icon`), so the wider choice opens no class injection.

Reads source text because: the picker opens on a press inside a dialog, and what
must hold is that only one picker exists in the code (no second grid); the server
side is asserted as behaviour.
"""

from pathlib import Path
import re

from tests._app_js import app_js_text

JS = app_js_text()
HTML = Path("frontend/index.html").read_text(encoding="utf-8")


def _body(name):
    start = JS.index(f"function {name}(")
    return JS[start : start + 1400]


def test_the_space_grid_is_gone():
    assert "function spaceIconPicker(" not in JS
    assert "SPACE_ICONS" not in JS


def test_create_and_edit_open_the_shared_picker():
    body = _body("spaceIconChoice")
    assert "pickIconOrEmoji(" in body
    assert 'modes: ["icon"]' in body
    # The pick is stored as the server's `ph-` name.
    assert "`ph-${value}`" in body
    assert "spaceIconChoice($(\"space-create-icon-picker\")" in JS
    edit = Path("frontend/js/private-spaces.js").read_text(encoding="utf-8")
    assert "spaceIconChoice($(\"space-edit-icon-picker\")" in edit


def test_the_holder_is_not_a_radiogroup_any_more():
    for which in ("create", "edit"):
        tag = re.search(rf'<div id="space-{which}-icon-picker"[^>]*>', HTML).group(0)
        assert 'role="radiogroup"' not in tag


def test_the_server_still_refuses_a_non_phosphor_icon(client):
    refused = client.post("/spaces", json={"name": "X", "icon": "heart\" onclick=\"x"})
    taken = client.post("/spaces", json={"name": "Y", "icon": "ph-circles-four"})
    assert refused.status_code == 400
    assert taken.status_code in (200, 201)
