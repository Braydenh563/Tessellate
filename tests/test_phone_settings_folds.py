"""Source text: the folds and landmark are DOM behaviour in a browser (measured by a Playwright sweep), so this pins the source.

L-ui-modernisation-372 and 376: phone Settings lists fold; the phone tab dock is a landmark."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_extras_rows_fold_their_description_on_a_phone():
    js = read("frontend/js/settings-packages.js")
    assert 'more.className = "extras-more"' in js
    assert "(max-width: 599.98px)" in js
    # Description, facts and caveats sit inside the fold, not beside the head.
    assert "more.append(enables)" in js and "more.append(meta)" in js
    assert "more.appendChild(caveat)" in js
    css = read("frontend/css/09-editor.css")
    assert re.search(r"\.extras-more > summary \{[^}]*min-height: var\(--target-min\)", css)


def test_tool_groups_fold_on_a_phone_and_a_filter_shows_every_match():
    js = read("frontend/js/settings-controls-panes.js")
    assert 'fold.className = "linklike tool-group-fold"' in js
    assert 'list.classList.toggle("is-filtering"' in js
    css = read("frontend/css/03-dashboard-widgets.css")
    assert "#tool-list:not(.is-filtering) > li.is-folded" in css


def test_phone_tab_dock_is_a_named_landmark():
    html = read("frontend/index.html")
    assert re.search(r'<div id="phone-tab-dock"[^>]*role="navigation"[^>]*aria-label="Tab bar"', html)
