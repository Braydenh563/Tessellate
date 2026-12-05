"""Sweep 1028b W11: the space dialogs submit on Enter and name their icon group.

The inputs belong to an (empty) form by `form=`; the radiogroup is labelled by
a visible label, not by the hidden input (which has no accessible name).

Reads source text because: the icon button is built when a dialog opens, and the
link from the visible label to it is one attribute set in `spaceIconChoice`.
"""

from __future__ import annotations

import re
from tests._app_js import app_js_text, index_html_text

HTML = index_html_text()


def test_each_space_dialog_has_a_form_its_fields_and_button_belong_to():
    for kind in ("create", "edit"):
        assert f'<form id="space-{kind}-form"' in HTML
        assert re.search(rf'<input[^>]*id="space-{kind}-name"[^>]*form="space-{kind}-form"', HTML)
        assert re.search(rf'<button[^>]*type="submit"[^>]*form="space-{kind}-form"[^>]*id="space-{kind}-submit"', HTML)


def test_the_icon_group_is_named_by_a_visible_label():
    # VC9 (2026-12-05) replaced the radiogroup of eighteen glyphs with one
    # button that opens the icon picker; the visible label still names it, by
    # `aria-describedby` from `spaceIconChoice`, and never the hidden input.
    js = app_js_text()
    body = js[js.index("function spaceIconChoice(") :]
    assert 'setAttribute("aria-describedby", container.id.replace(/-picker$/, "-label"))' in body[:600]
    for kind in ("create", "edit"):
        assert f'id="space-{kind}-icon-label"' in HTML
        assert f'id="space-{kind}-icon-picker"' in HTML
        assert f'aria-labelledby="space-{kind}-icon"' not in HTML
