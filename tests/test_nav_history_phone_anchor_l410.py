"""L410: Recent places opened from the phone bar's sheet anchors to Back.

Measured at 390 (probe nh.js): the bar's history button has no box there, so
the menu went to x=0 with an inline bottom of 848px. Anchored to Back it lands
at 81,54, under the header, where the long press puts it.

The rule moved with L-ui-modernisation-6975: on a computer the button is a row
of the status bar's own menu, so that menu's opener is asked first. A phone
draws no such opener, so Back is still where it lands there."""

from tests._js_run import function, run

STANDS = r"""
const window = { innerWidth: 390, innerHeight: 844 };
const element = (name, box) => ({ name, style: {}, classList: { remove() {} }, setAttribute() {},
  getClientRects: () => (box ? [box] : []), getBoundingClientRect: () => box || { left: 0, top: 0, width: 0, height: 0 } });
let drawn = {};
const menu = element("menu", { left: 0, top: 0, width: 240, height: 300 });
const $ = (id) => (id === "status-nav-history-menu" ? menu : id === "status-nav-history" ? null : element(id, drawn[id]));
const ensureModule = async () => true, renderNavHistoryMenu = () => {};
"""


def test_an_undrawn_opener_falls_back_to_back():
    """`openNavHistoryMenu` swaps a boxless anchor for the bar's ⋯, then #status-back, whichever is drawn."""
    source = "\n".join(
        [function("navigation.js", "openNavHistoryMenu"), "openNavHistoryMenu.focusFirst = () => {};",
         function("nav-history.js", "renderNavHistoryMenu.place")]
    )
    seen = run(source, STANDS, """
    const open = async (boxes, anchorBox) => {
      drawn = boxes;
      await openNavHistoryMenu(element("row", anchorBox));
      return [menu.opener.name, menu.style.left, menu.style.bottom];
    };
    const back = { left: 81, top: 10 }, more = { left: 120, top: 800 };
    return {
      phone: await open({ "status-back": back }),
      computer: await open({ "status-back": back, "status-more": more }),
      drawn: await open({ "status-back": back, "status-more": more }, { left: 30, top: 700 }),
      nothing: await open({}),
    };
    """)
    assert seen == {
        "phone": ["status-back", "81px", "838px"],
        "computer": ["status-more", "120px", "48px"],
        "drawn": ["row", "30px", "148px"],
        "nothing": ["row", "8px", "848px"],
    }
