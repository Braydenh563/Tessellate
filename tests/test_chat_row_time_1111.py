"""OPEN #593: the chat list row reads "3h ago" and its tooltip repeated the same words.

The row stays relative (it is one line by design); the hover now leads with the exact
date and time of the last message, in the viewer's locale, and keeps the turns and
tokens after it.
"""

from tests._app_js import app_js_text
from tests._js_run import function, run


def _row_builder() -> str:
    js = app_js_text()
    start = js.index('meta.className = "conv-meta muted";')
    return js[start : start + 1400]


#: A row is built on stand-in elements; what was set on the line under the name is read back.
ROW_STANDS = r"""
process.env.TZ = "Asia/Tokyo"; // a server time read as local would be nine hours out
const made = [];
const node = () => {
  const el = {
    className: "", textContent: "", title: "", dataset: {}, classList: { add() {} },
    append() {}, appendChild() {}, addEventListener() {}, setAttribute() {},
  };
  made.push(el);
  return el;
};
const document = { createElement: node };
const window = {}, chatConv = { id: null }, loadConversationList = { menuItems: () => [] };
const setLabel = () => {}, nounCount = (n, noun) => `${n} ${noun}s`, clockOptions = () => ({ timeZone: "UTC", hour12: false });
clockOptions.day = (when, options) => when.toLocaleDateString(undefined, options);
const kebabMenu = node, smallButton = node;
"""


def test_the_chat_row_hover_leads_with_the_exact_time_of_the_last_message() -> None:
    source = "\n".join(
        [function("sheets-selects.js", name) for name in ("formatTokens", "parseServerTime", "relativeTime")]
        + [function("chat-list.js", "loadConversationList.row")]
    )
    #: A server time with no zone is UTC; the expected words are the locale's own for that instant.
    hovers, full = run(source, ROW_STANDS, """
    const hover = (extra) => {
      made.length = 0;
      loadConversationList.row({ id: 1, title: "Trip", last_at: "2026-03-04T21:15:00", ...extra });
      return made.find((el) => el.className === "conv-meta muted").title;
    };
    return [[hover({ turns: 3, tokens: 2400 }), hover({ turns: 1 }), hover({ turns: 0 })],
      new Date(Date.UTC(2026, 2, 4, 21, 15)).toLocaleString(undefined, { dateStyle: "full", timeStyle: "short", timeZone: "UTC", hour12: false })];
    """)
    assert "2026" in full and "21:15" in full
    assert hovers == [f"{full} · 3 exchanges · 2.4k tokens", f"{full} · 1 exchange", full]


def test_the_chat_row_text_stays_relative() -> None:
    row = _row_builder()
    # The row says the time and nothing else (L-ui-modernisation-6970); the count is in the hover.
    assert "meta.textContent = bits[0];" in row and "conv-count" not in row
    assert "const bits = [relativeTime(conversation.last_at)];" in row
