"""Source text: the sidebar mark is drawn in the browser; the running-app
measure (selected rows after New chat, 1 to 0) is in the CHANGELOG line, and
this pins the wiring that keeps every way into a new or saved pane honest.

Owner, 2026-12-13: after "New chat" the list still marked the previous chat as
the open one. The mark is drawn with the list, so each entry point re-reads
`chatConv` through `loadConversationList.current`."""

from tests._app_js import app_js_text


def test_a_new_chat_leaves_no_sidebar_row_marked_open():
    js = app_js_text()
    assert "loadConversationList.current = function ()" in js
    assert 'chatConv.id !== null && li.dataset.convId === String(chatConv.id)' in js
    assert 'li.classList.toggle("active-conv", open);' in js and 'li.setAttribute("aria-current", open ? "true" : "false");' in js
    new = js[js.index("function newChatConversation()"):]
    #: chat-list.js is lazy, so a new chat made before Chat opened calls the redraw only when it exists (2026-12-13).
    assert "chatConv = { id: null, turns: [] };" in new[:400] and "loadConversationList.current?.();" in new[:600]
    assert "convId: conversation.id" in js
    assert "chatConv = { id: full.id, turns: [], space: full.workspace_id };\n  loadConversationList.current();" in js
