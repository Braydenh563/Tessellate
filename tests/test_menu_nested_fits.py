"""A submenu that replaces the menu's rows can be wider than them: at 390 the board's "Save to the library" level
ran 40px off the right of the screen (measured, L-general-6364)."""

from tests._js_run import function, run

STANDS = """
class HTMLElement {}
const element = () => {
  const names = new Set();
  const el = { kids: [], attrs: {}, on: {}, style: {}, set className(v) { String(v).split(" ").forEach((n) => names.add(n)); },
    classList: { add: (n) => names.add(n), remove: (n) => names.delete(n), contains: (n) => names.has(n) },
    setAttribute(k, v) { el.attrs[k] = v; }, addEventListener(type, fn) { el.on[type] = fn; }, focus() {},
    append(...kids) { el.kids.push(...kids); }, appendChild(kid) { el.kids.push(kid); }, prepend(kid) { el.kids.unshift(kid); },
    querySelector: () => null, get firstElementChild() { return el.kids[0]; } };
  return el;
};
const host = element(), moved = {};
host.style = { setProperty: (k, v) => (moved[k] = v), removeProperty: (k) => delete moved[k] };
host.getBoundingClientRect = () => ({ right: 430, bottom: 435 });
const document = { createElement: element }, window = { matchMedia: () => ({ matches: true }), innerWidth: 390, innerHeight: 844 };
const SUBMENU_STACK = "(max-width: 819.98px)", setLabel = () => {}, buildMenuItemButton = () => element();
let openGroupSubmenu = null;
"""


def test_a_stacked_level_is_pulled_back_into_the_window():
    seen = run(function("menus.js", "pullIntoWindow") + "\n" + function("menus.js", "buildMenuGroupButton"), STANDS, """
    const wrap = buildMenuGroupButton("Save to the library", [{ label: "Save this style…" }]);
    wrap.closest = () => host;
    wrap.parentElement = host;
    wrap.kids[0].on.click({ stopPropagation() {} });
    return [host.classList.contains("menu-nested"), moved];
    """)
    assert seen == [True, {"--nest-x": "-48px", "--nest-y": "0px"}], "left by what ran off the right, not moved down the page"
