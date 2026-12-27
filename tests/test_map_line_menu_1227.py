"""Alt+Shift+L on a map opened the Branch line menu in the window's corner (L-mindmap-8504): the topic's bar, which
stands aside while a name is typed, never came back, and the key clicked its hidden button."""

from tests._js_run import function, run

STANDS = """
const log = [];
const strip = { hidden: true };
const bar = () => ({ classList: { remove() {} , contains: () => strip.hidden } });
const door = { getAttribute: () => "false", click: () => log.push("click"), closest: () => bar() };
const document = { querySelector: () => null, getElementById: () => bar() };
const wbCloseMapRadial = () => log.push("ring");
const wbMapLineDoor = () => door;
const wbDetachEditorMenu = () => {};
const wbQueueSelectionBar = () => log.push("bar");
const wbSyncMapStrip = {};
"""


def test_ending_a_name_edit_brings_the_topics_bar_back():
    log = run(
        function("whiteboard-textedit.js", "wbEndTextEdit"),
        STANDS,
        "wbEndTextEdit({ setAttribute() {}, closest: () => ({ classList: { remove() {} } }) }); return log;",
    )
    assert log == ["bar"]


def test_the_line_key_places_the_bar_before_it_opens_the_menu():
    source = function("whiteboard-map-strip.js", "wbSyncMapStrip.openLines")
    shown = run(source, STANDS, "globalThis.wbUpdateSelectionBar = () => { log.push('place'); strip.hidden = false; }; wbSyncMapStrip.openLines(); return log;")
    assert shown == ["ring", "place", "click"]
    held = run(source, STANDS, "globalThis.wbUpdateSelectionBar = () => log.push('place'); wbSyncMapStrip.openLines(); return log;")
    assert held == ["ring", "place"], "a bar that cannot show has no menu to open in the corner"
