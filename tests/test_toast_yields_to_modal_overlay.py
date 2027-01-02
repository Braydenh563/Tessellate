"""L-whiteboard-1587: a toast steps aside for an open modal overlay dialog's fields, not only its buttons.

`toastYield` runs in node over stand-in geometry: one select in a dialog, the toast on it or clear of it."""

from tests._js_run import function, run

STANDS = r"""
const innerWidth = 1440, innerHeight = 900, classes = new Set();
const rect = (left, top, width, height) => ({ left, top, width, height, right: left + width, bottom: top + height });
let toastAt, dialogId, focusOn;
const box = { get children() { return [{ toastTimer: 1, getBoundingClientRect: () => rect(toastAt, 700, 200, 40) }]; }, contains: () => false,
  classList: { remove: (...c) => c.forEach((n) => classes.delete(n)), toggle: (c, on) => (on ? classes.add(c) : classes.delete(c)) } };
const overlay = (sel) => sel.includes(".modal-overlay") && !(sel.includes(":not(#settings-modal)") && dialogId === "settings-modal");
const field = { checkVisibility: () => true, getBoundingClientRect: () => rect(1200, 700, 150, 32) };
const dialog = {
  role: "dialog", matches: overlay, closest: (sel) => (sel === "[role=dialog]" ? dialog : null), getBoundingClientRect: () => rect(0, 0, 1440, 900),
  querySelectorAll: (sel) => (sel.startsWith("select") ? [field] : []),
};
const button = { matches: () => false, closest: (sel) => (sel === "[role=dialog]" ? dialog : null), getBoundingClientRect: () => rect(20, 20, 30, 30) };
const $ = (id) => (id === "toast-box" ? box : null);
const document = { body: {}, activeElement: null, querySelectorAll: (sel) => (overlay(sel) ? [dialog] : []) };
"""


def test_toast_yield_counts_modal_overlay_controls():
    seen = run(function("status.js", "toastYield"), STANDS, """
    const yields = (id, focus, x) => { classes.clear(); dialogId = id; toastAt = x; toastYield(focus); return classes.has("is-yielding"); };
    return {
      focused: yields("map-look", button, 1150),
      nothingFocused: yields("map-look", document.body, 1150),
      clear: yields("map-look", button, 100),
      settings: yields("settings-modal", button, 1150),
    };
    """)
    #: Settings has its own rule: its panes' fields do not dim a toast.
    assert seen == {"focused": True, "nothingFocused": True, "clear": False, "settings": False}
