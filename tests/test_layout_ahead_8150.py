"""Source text: what the browser restyles is Chromium's to measure and pytest has no browser; the rule itself is run in node.

A page is laid out while the pointer is on its way to the tab, so the press only shows it (L-general-8150).

Chat's press at 4x CPU on 2,000 notes: 543 elements restyled and laid out in the press before, 27 after. The rule is run here
in node; what is read from the CSS is what would put the cost back (a property that inherits, taken off in the press)."""

from __future__ import annotations

import json
import re
import subprocess

from tests._app_js import JS_DIR, frontend_text
from tests.test_page_arrival_1222 import STAGE

TABS = (JS_DIR / "navigation-tabs.js").read_text(encoding="utf-8")


def _run(body: str):
    ahead = (JS_DIR / "page-ahead.js").read_text(encoding="utf-8")
    code = ahead[ahead.index("pageArrives.ahead = (name)") : ahead.rindex("})();")]
    box = TABS[TABS.index("pageArrives.box = ") :].split("\n", 1)[0]
    script = (
        STAGE
        + """
const pageArrives = { live: new Set() }, heard = {}, built = [];
const surfaceBuild = (name) => built.push(name);
const prefs = { get: () => "dashboard" };
El.prototype.setAttribute = function (k, v) { this[k] = v; };
El.prototype.removeAttribute = function (k) { delete this[k]; };
const pages = { "tab-dashboard": new El("tab-dashboard", null, false), "tab-chat": new El("tab-chat"), "tab-notes": new El("tab-notes") };
const document = { getElementById: (id) => pages[id], querySelector: () => Object.values(pages).find((p) => !p.set.has("hidden")),
  addEventListener: (type, run) => (heard[type] = run) };
const over = (name) => heard.pointerover({ target: { closest: () => ({ dataset: { tab: name } }) } });
const state = (name) => [...pages[`tab-${name}`].set].sort().join(" ");
"""
        + box
        + "\n"
        + code
        + "(async () => {const out = (x) => console.log(JSON.stringify(x));"
        + body
        + "})();"
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_pointer_on_a_tab_builds_and_lays_out_its_page_unseen():
    seen = _run("""
over("chat"); const inTheMove = state("chat"); await tick(20);
const chat = pages["tab-chat"];
out([inTheMove, built, state("chat"), chat["aria-hidden"], chat.style["--stay-width"], state("dashboard")]);
""")
    assert seen == ["hidden", ["chat"], "hidden page-ahead", "true", "100px", ""]


def test_it_goes_when_no_press_comes_at_a_key_and_for_another_tab():
    seen = _run("""
const said = [];
over("chat"); await tick(20); await tick(4100); said.push(state("chat"));
over("chat"); await tick(20); heard.keydown({}); said.push(state("chat"));
over("chat"); await tick(20); over("notes"); await tick(20); said.push(state("chat"), state("notes"));
over("dashboard"); await tick(20); said.push(state("dashboard"));
out(said);
""")
    assert seen == ["hidden", "hidden", "hidden", "hidden page-ahead", ""]


def test_beside_a_page_still_arriving_it_waits_and_goes_on_only_under_the_pointer():
    seen = _run("""
let owed = []; pageArrives.after = (run) => owed.push(run);
const shown = document.querySelector; let on = true;
document.querySelector = (sel) => (sel.endsWith(":hover") ? on : shown(sel));
pageArrives.live.add(1); over("chat"); await tick(20); const said = [state("chat")];
pageArrives.live.clear(); on = false; owed.pop()(); said.push(state("chat"));
pageArrives.live.add(1); over("chat"); await tick(20); pageArrives.live.clear(); on = true; owed.pop()(); said.push(state("chat"));
out(said);
""")
    assert seen == ["hidden", "hidden", "hidden page-ahead"]


def test_a_caret_in_a_box_never_asks_the_page_what_is_selected():
    """`getSelection()` laid the page out as Chat's composer took the focus: 113 ms of a first visit at 4x (L-general-6803)."""
    popup = frontend_text("selection.js").split("function syncSelectionPopup() {", 1)[1].split("\n}\n", 1)[0]
    assert "const selection = caret != null && caret === document.activeElement.selectionEnd ? null : window.getSelection();" in popup and popup.count("window.getSelection()") == 1


def test_the_press_lets_go_of_it_only_once_the_page_is_shown():
    """Before `hidden` goes, the page would be out of the layout for a moment and all of it be worked out again."""
    switch = frontend_text("navigation-tabs.js").split("function switchTab(", 1)[1]
    assert switch.index("revealTab(name);") < switch.index("pageArrives.ahead.end();")


def test_nothing_the_press_takes_off_a_page_is_inherited():
    css = (JS_DIR.parent / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    rule = re.search(r"\.page-ahead:not\(#_#_\) \{([^}]*)\}", css)[1]
    assert "clip-path" in rule and "visibility" not in rule and "opacity" not in rule
    for side in ("top", "left", "width", "height", "cut"):
        assert f'@property --stay-{side} {{ syntax: "*"; inherits: false; }}' in css


def test_the_back_to_top_button_has_a_home_that_is_not_body():
    """Taken out of `body` on its way to Chat's dock, it restyled every span and icon in the app: 243 of the press's elements."""
    js = frontend_text("navigation-scroll.js")
    assert "document.body.append(btn)" not in js and "document.body.append(button)" not in js
    #: Chat's dock never shows it, so nothing carries it there any more (`test_chat_first_press_1227`): only the document
    #: editor's status bar borrows it, and gives it back to its home.
    assert "home.append(button);\n  document.body.append(home);" in js
    assert 'button.parentElement?.id === "doc-statusbar") home.append(button);' in js and "place.append(btn)" not in js


def test_nothing_else_moves_the_back_to_top_button_into_body():
    """Each start put it back in `body` (`refreshActiveTab`), so the first Chat press paid the restyle its home avoids."""
    fill = frontend_text("settings-wiring.js").split("async function refreshActiveTab(", 1)[1].split("\n}\n", 1)[0]
    assert "scroll-top" not in fill
