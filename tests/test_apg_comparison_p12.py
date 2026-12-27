"""Source text: the roles, names and key handlers sit in frontend JS and CSS that no browser runs in pytest, so the comparison holds their words.

Sh1 P12: the Radix, shadcn and WAI-ARIA APG comparison, held as tests.

Brief 92 (b) asked for an element-by-element comparison of menu, select,
dialog, tabs, switch, slider, tooltip, popover and toast against the free
reference libraries (keyboard, focus, ARIA, states), each gap a fix with a
test. The record is HISTORY.md, "Radix, shadcn and APG comparison"; the gaps
it closed are held here. The DOM code cannot run in the suite, so this holds
the shape each fix took; the numbers behind them are from a driven server.
"""

from __future__ import annotations

import re

from tests._app_js import FRONTEND_DIR, JS_DIR
from tests._app_js import frontend_text
from tests._js_run import function, run

CSS_DIR = FRONTEND_DIR / "css"


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def test_a_menu_and_a_listbox_are_named():
    selects = _js("sheets-selects.js")
    assert 'if (ariaLabel) menu.setAttribute("aria-label", ariaLabel)' in selects
    assert 'menu.setAttribute("aria-label", label); // the listbox is named like its button' in selects


def test_arrow_keys_open_a_closed_menu_button_and_a_closed_select():
    nav = frontend_text("navigation.js")
    assert 'opener.getAttribute("aria-haspopup") === "menu" && opener.getAttribute("aria-expanded") === "false"' in nav
    assert "openRows[openRows.length - 1]" in nav, "ArrowUp opens on the last row"
    selects = _js("sheets-selects.js")
    assert 'opener.addEventListener("keydown"' in selects
    assert '(event.key !== "ArrowDown" && event.key !== "ArrowUp")' in selects


def test_tab_closes_an_open_menu_and_letters_find_a_row():
    menus = _js("menus.js")
    keyboard = menus[menus.index("function wireMenuKeyboard") :]
    assert 'event.key === "Tab"' in keyboard and "closeActionMenus()" in keyboard
    assert "wireMenuKeyboard.typeahead(menu, menuItems, current, event)" in keyboard
    helper = menus[menus.index("wireMenuKeyboard.typeahead = ") :]
    assert "setTimeout(() => (menu._typed" in helper, "the prefix resets"
    assert "startsWith(menu._typed)" in helper


def test_the_confirm_and_prompt_dialogs_are_named_and_described():
    app = _js("dialogs.js")
    confirm = app[app.index("function confirmDialog") : app.index("function promptDialog")]
    assert 'overlay.setAttribute("aria-labelledby"' in confirm
    assert 'overlay.setAttribute("aria-describedby", text.id)' in confirm
    prompt = app[app.index("function promptDialog") :]
    assert 'overlay.setAttribute("aria-labelledby", text.id)' in prompt[:6000]


def _css_switch_selectors() -> set[str]:
    css = re.sub(r"/\*.*?\*/", "", (CSS_DIR / "06-timeline-dialogs.css").read_text(encoding="utf-8"), flags=re.S)
    rule = re.search(r"(?:(?<=[{}])|\A)([^{}]+)\{\s*appearance: none;\s*-webkit-appearance: none;\s*width: 2rem;", css)
    assert rule, "the switch rule moved"
    return {re.sub(r"\s+", "", part).replace('"', "") for part in rule.group(1).split(",") if part.strip()}


def test_the_switch_role_list_is_the_switch_rule_selector_list():
    source = _js("sheets-selects.js")
    block = source[source.index("const SWITCH_BOXES = [") :]
    block = block[: block.index("].join")]
    ours = {re.sub(r"\s+", "", s) for s in re.findall(r'"([^"]+)"', block)}
    assert ours == _css_switch_selectors()
    assert 'box.setAttribute("role", "switch")' in source
    assert "enhanceAllSelects.stampSwitches?.(root || document)" in source


def test_a_slider_with_a_value_field_says_its_unit():
    field = _js("value-field.js")
    assert 'slider.setAttribute("aria-valuetext"' in field
    assert "valueTextOwn" in field, "a surface's own words are kept"


#: A toast on stand-in elements: the card and the words are read back for who holds `role="alert"`.
TOAST_STANDS = r"""
const node = () => ({
  kids: [], role: null, className: "", textContent: "", up: null,
  classList: { toggle() {} },
  setAttribute(name, value) { if (name === "role") this.role = value; },
  append(...k) { k.forEach((c) => this.appendChild(c)); },
  appendChild(k) { this.kids.push(k); k.up = this; return k; },
  replaceWith(other) { if (other === this) return; this.up.kids[this.up.kids.indexOf(this)] = other; other.up = this.up; },
  cloneNode() { const copy = node(); copy.className = this.className; return copy; },
  addEventListener() {},
});
const document = { createElement: node };
const box = node(), toastHost = () => box, toastStack = (host, add) => add();
const setTimeout = () => 0, clearTimeout = () => {};
const setLabel = (el, label) => { el.textContent = label; };
let lastToastKey = "";
const toastMerge = () => false, toastMark = () => {}, notificationsMuted = () => false, infoOff = () => {};
const toastActionButton = node, toastActions = node, toastCloseButton = node, keepToastAction = () => {}, dismissToast = () => {};
const SUPPORT_EMAIL = "a@b.c", TOAST_LIFE_MS = 6000;
"""


def test_an_error_toast_is_an_alert():
    """A failure takes `role="alert"` (Radix's foreground toast, the app's own load-failed.js), a plain one stays in
    #toast-box's polite region (L440). The role is on the words: the card's buttons stay outside it."""
    source = "\n".join(
        [function("status.js", name) for name in ("toast", "toast.words", "toast.life", "toast.oneStop")]
        + [function("status-late.js", "toastProgress")]
    )
    seen = run(source, TOAST_STANDS, """
    toast.refused = new Set();
    const read = () => {
      const card = box.kids.at(-1), words = card.kids[0];
      return { card: card.role, words: words.role, buttons: card.kids.slice(1).map((k) => k.role) };
    };
    const seen = {};
    toast("Saved"); seen.plain = read();
    toast("Save failed", true); seen.failed = read();
    for (const isError of [false, true]) {
      const job = toastProgress("Reading"), first = box.kids.at(-1).kids[0];
      job.done(isError ? "Reading failed" : "Read", { isError });
      seen[isError ? "jobFailed" : "jobDone"] = { ...read(), anew: box.kids.at(-1).kids[0] !== first };
    }
    return seen;
    """)
    quiet = {"card": None, "words": None}
    said = {"card": None, "words": "alert"}
    assert seen["plain"] == {**quiet, "buttons": [None]}
    assert seen["failed"] == {**said, "buttons": [None, None]}
    assert seen["jobDone"] == {**quiet, "buttons": [None], "anew": False}
    #: A new element for the failure: an alert is heard on arrival, not when added to one already there.
    assert seen["jobFailed"] == {**said, "buttons": [None], "anew": True}
