"""Source text: the repaint and toggle are DOM behaviour measured in the running app. L-general-1768 (owner): Manage categories multi-select."""

from tests._app_js import app_js_text


def _fn(js: str, head: str) -> str:
    i = js.index(head)
    return js[i : js.index("\n  }\n", i)]


def test_select_repaints_in_place_and_uncategorised_toggles():
    js = app_js_text()
    click = js[js.index('li.addEventListener("click"') : js.index('li.addEventListener("dblclick"')]
    assert "Uncategorised" not in click and "showCategoryNotes" not in click
    assert "drawManageCategoryRows" not in click and "syncManageSelection" in click
    assert 'setAttribute("aria-selected"' in _fn(js, "function syncManageSelection")


def test_select_all_and_deselect_all_exist_and_uncategorised_is_never_acted_on():
    js = app_js_text()
    assert '"Select all"' in js and '"Deselect all"' in js
    foot = _fn(js, "function drawManageCategoryFooter")
    assert 'name !== "Uncategorised"' in foot
