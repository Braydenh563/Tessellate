"""Source text: the order of the main tabs (L-general-4506, owner 2026-12-23). That other surfaces read the
one order and that the stylesheet hides past the fourth are facts about files; the drawing and the drag rule run.

index.html states the default; a person's own order is `tabOrder`; the bar's
buttons are the one order the phone's bar, More, Go to and the accent list
read (`tabBarOrder`, navigation-tabs.js; changing it is tab-order.js). The pure parts run here in Node; dragging,
the menu and a reload were driven in a browser.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
DEFAULT = ["dashboard", "notes", "library", "reminders", "timeline", "graph", "chat"]


def _read(name: str) -> str:
    return (FRONTEND / name).read_text(encoding="utf-8")


def _bar() -> str:
    html = _read("index.html")
    return html[html.index('<nav id="tab-bar"') : html.index("</nav>", html.index('<nav id="tab-bar"'))]


#: As much of a DOM element as `drawTabOrder` reads and moves, and `drawn`: the order it leaves the bar in.
BAR = """
const drawn = (home, order) => {
  const all = [];
  const make = (name) => ({ dataset: { tab: name }, get nextElementSibling() { return all[all.indexOf(this) + 1] || null; } });
  all.push(...home.map(make));
  const bar = {
    querySelector: (selector) => all.find((b) => selector === `[data-tab="${b.dataset.tab}"]`) || null,
    append: (b) => all.push(all.splice(all.indexOf(b), 1)[0]),
  };
  drawTabOrder(bar, order);
  return all.map((b) => b.dataset.tab);
};
"""


def _pure(name: str, holding: str) -> str:
    source = _read(name)
    at = source.rindex("//: pure:start", 0, source.index(holding))
    return source[at : source.index("//: pure:end", at)]


def _run(expression: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    pure = BAR + _pure("js/navigation-tabs.js", "function drawTabOrder") + "\n" + _pure("js/tab-order.js", "function tabDragStarts")
    out = subprocess.run(
        [node, "-e", f"{pure}\nprocess.stdout.write(JSON.stringify({expression}));"],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def test_the_page_states_the_default_order():
    assert re.findall(r'data-tab="(\w+)"', _bar()) == DEFAULT


def test_the_phones_bar_is_the_first_four_in_whatever_order():
    """By position, in CSS, so no script has to mark the tabs behind More."""
    assert "#tab-bar button:nth-of-type(n+5)" in _read("css/10-responsive.css")


def test_a_saved_order_keeps_a_new_tab_beside_its_present_neighbour():
    home = json.dumps(DEFAULT)
    saved = ["chat", "notes", "dashboard", "graph", "timeline", "library"]  # "reminders" is new to it
    assert _run(f"drawn({home}, {json.dumps(saved)})") == [
        "chat", "notes", "dashboard", "graph", "timeline", "library", "reminders",
    ]
    assert _run('drawn(["notes","new","chat"], ["chat","gone","chat","notes"])') == ["chat", "notes", "new"]
    assert _run('drawn(["new","b"], ["b"])') == ["new", "b"]
    assert _run(f'drawn({home}, [""])') == DEFAULT


def test_the_dashboard_stays_first_whatever_was_saved():
    """The owner, 2026-12-24: "should the dashboard be kept permanently in the first position". It is where a load opens."""
    home = json.dumps(DEFAULT)
    assert _run(f'pinnedTabOrder({home}, ["chat", "notes", "dashboard"])') == ["dashboard", "chat", "notes"]
    assert _run(f'pinnedTabOrder({home}, [""])')[0] == "dashboard"
    text = _read("js/tab-order.js")
    assert "[name, other].includes(home[0])" in text and "tab.dataset.tab === home[0]" in text


def test_a_plain_press_never_drags():
    assert _run('tabDragStarts("mouse", 0, 900)') is False
    assert _run('tabDragStarts("mouse", 5, 20)') is False
    assert _run('tabDragStarts("mouse", 7, 20)') is True
    assert _run('tabDragStarts("touch", 0, 900)') is False, "a hold is not a drag"
    assert _run('tabDragStarts("touch", 40, 100)') is False, "a swipe is not a drag"
    assert _run('tabDragStarts("touch", 12, 400)') is True


def test_the_order_is_kept_with_the_other_preferences():
    assert '"tabOrder"' in _read("js/ai-tools.js").split("MIRRORED_UI_EXTRAS = [")[1].split("];")[0]


def test_no_reader_types_the_order_again():
    for name in ("js/phone-shell.js", "js/phone-more.js", "js/settings-controls-appearance.js"):
        text = _read(name)
        assert "PHONE_MORE_TABS" not in text and "ACCENT_TABS" not in text, name
    assert 'id="tab-btn-graph"' not in _read("css/10-responsive.css")
    assert "#tab-btn-graph" not in _read("css/10-responsive.css")
    for name in ("js/chord-guide.js", "js/shortcut-fixed.js"):
        assert "tabBarOrder.names().indexOf" in _read(name), name


def test_settings_offers_the_reset():
    assert 'id="tab-order-reset"' in _read("surfaces/settings.html")
    assert "Reset the tab order" in _read("surfaces/settings.html")
