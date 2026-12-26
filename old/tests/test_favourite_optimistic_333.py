"""Favourite flips at once and rolls back on error (L-ui-modernisation-333)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_star_flips_before_the_request_and_rolls_back() -> None:
    js = frontend_text("entry-card.js")
    body = js.split("function favouriteButton(entry) {", 1)[1].split("return button;", 1)[0]
    assert body.index("show(!was);") < body.index("await api(")
    assert "show(was);" in body.split("catch (error)", 1)[1].split("}", 1)[0]
