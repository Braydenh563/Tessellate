"""Source text: the dot's painter and the menu live in boot scripts, drawn by a
browser probe (measured at 390 and 1440, light and dark), so their wiring is
pinned here; the route, the listing and the validator are behaviour.

L-ui-modernisation-1379: a category wears an icon of its own, picked from the
one picker: `ph-` and a Phosphor name or one emoji, in place of its dot."""

from __future__ import annotations

from pathlib import Path

import pytest

from tessellate.core.emoji import icon_or_none
from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parent.parent


def _work(client) -> dict:
    entry = client.post("/entries", json={"content": "a"}).json()
    client.put(f"/entries/{entry['id']}", json={"category": "Work"})
    return next(c for c in client.get("/categories").json() if c["name"] == "Work")


def test_a_category_wears_the_icon_chosen_and_null_takes_it_off(client):
    """With automatic icons off, as it was before them: on, null means "you
    choose" (`tests/test_category_icons_auto.py`; owner, 2026-12-22)."""
    client.put("/preferences", json={"category_icons_auto": False})
    work = _work(client)
    assert work["icon"] is None
    for icon in ("ph-airplane", "✈️", "👩🏽‍💻", "#️⃣"):
        sent = client.put(f"/categories/{work['id']}/icon", json={"icon": icon})
        assert sent.status_code == 200, (icon, sent.text)
        listed = client.get("/categories").json()
        assert next(c for c in listed if c["id"] == work["id"])["icon"] == icon
    cleared = client.put(f"/categories/{work['id']}/icon", json={"icon": None})
    assert cleared.json()["icon"] is None


@pytest.mark.parametrize("icon", ["ph-x onclick", "<b>", "Work", "ph-", "ph-UPPER", "", "😀 hi"])
def test_anything_but_the_two_shapes_is_refused(client, icon):
    work = _work(client)
    refused = client.put(f"/categories/{work['id']}/icon", json={"icon": icon})
    assert refused.status_code == 422
    assert icon_or_none(icon) is None


def test_an_empty_body_is_refused_rather_than_read_as_clear(client):
    work = _work(client)
    refused = client.put(f"/categories/{work['id']}/icon", json={})
    assert refused.status_code == 422


def test_the_dot_wears_the_icon_and_the_menu_offers_it():
    """Brief w-caticons-1222 moved two things on purpose: every place wears the icon (a chip too, on its own mark, so
    its words stay the name), and colour and icon are chosen in one sheet (category-look.js)."""
    js = app_js_text()
    assert 'el.matches(".category-mark") ? el : el.querySelector(":scope > .category-mark")' in js
    assert '/^ph-[a-z0-9-]+$/.test(icon || "")' in js, "a name becomes a class only in the closed shape"
    assert js.count('"ph:palette Colour and icon…"') == 2, "the row's menu and the badge's"
    look = (ROOT / "frontend/js/category-look.js").read_text(encoding="utf-8")
    assert "pickIconOrEmoji({" in look and '["colour", "icon"]' in look and "/categories/${meta.id}/${part}`" in look
    assert "offerUndo(" in look
