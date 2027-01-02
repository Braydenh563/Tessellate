"""A private chat (INBOX 1481), the page's half.

The server half, "nothing is persisted", is `test_private_chat.py`. Here: the
three ways in (the composer's settings, the chat head's menu, the palette),
the mark and the one-line empty state, the three writes the page skips, the
flag it sends, and the one confirm before a private chat with messages goes.
The new code is a lazy file (the boot budget), registered with its stylesheet.
"""

from __future__ import annotations

import re

from tests._app_js import INDEX_HTML, JS_DIR, app_js_text, lazy_modules_source, stand_ins_source
from tests._app_js import with_pieces
from tests._app_js import frontend_text
from tests._css_paths import CSS_DIR
from tests._js_run import function, run

PRIVATE_JS = (JS_DIR / "chat-private.js").read_text(encoding="utf-8")


def _function(source: str, name: str) -> str:
    start = source.index(f"function {name}(")
    line = source[source.rfind("\n", 0, start) + 1 : start]
    indent = line[: len(line) - len(line.lstrip())]  # a wrapped script (row 37a) indents its functions
    return source[start : source.index("\n" + indent + "}\n", start)]


def test_there_are_three_ways_in():
    js = app_js_text()
    html = INDEX_HTML.read_text(encoding="utf-8")
    # The composer's settings panel
    panel = html[html.index('id="chat-dock-more-panel"') :]
    assert 'id="chat-private-toggle"' in panel[: panel.index('id="persona-peek-panel"')]
    assert '$("chat-private-toggle").addEventListener("click", chatPrivateToggle)' in js
    # The chat head's menu
    menu = js[js.index("function mountChatActionsMenu") :]
    assert '{ label: "ph:ghost Private chat", group: "chat", run: () => chatPrivateToggle() }' in menu[:2500]
    # The palette
    assert '{ label: "ph:ghost Private chat", reveal: "chat-private"' in js
    assert '"chat-private": { tab: "chat", open: () => chatPrivateStart()' in js


def test_the_head_carries_a_quiet_mark_with_a_title():
    html = INDEX_HTML.read_text(encoding="utf-8")
    mark = re.search(r'<span id="chat-private-mark"[^>]*>.*?</span>', html, re.S).group(0)
    assert "hidden" in mark and "ph-ghost" in mark and "Private" in mark
    assert 'aria-description="Private chat: nothing here is saved or remembered"' in mark
    assert 'class="chat-usage chat-private-mark"' in mark  # the head's own pill, not a new shape


def test_the_empty_state_is_one_line():
    assert 'const PRIVATE_EMPTY_LINE = "Private chat. Nothing here is saved or remembered.";' in PRIVATE_JS
    assert "if (chatConv.private) return chatPrivateEmpty(box);" in app_js_text()
    assert chr(0x2014) not in PRIVATE_JS and "!" not in PRIVATE_EMPTY_COPY()


def PRIVATE_EMPTY_COPY() -> str:
    return re.search(r'PRIVATE_EMPTY_LINE = "([^"]+)"', PRIVATE_JS).group(1)


def _stage(file: str, *names: str) -> str:
    """These methods of one chat turn file's `stage` object, as `STAGE`."""
    js = (JS_DIR / file).read_text(encoding="utf-8")
    found = [re.search(rf"^( +)(?:async )?{name}\([^\n]*\) \{{\n.*?^\1\}},$", js, re.M | re.S) for name in names]
    assert all(found), names
    return "const STAGE = {\n" + "\n".join(m[0] for m in found) + "\n};"


def test_a_private_turn_writes_nothing_and_says_so_to_the_server():
    """The turn's checkpoint, save, stream and request run in node with every way out of the page trapped."""
    #: Every door out of the page records itself: the server and the browser's stores.
    traps = """
    const out = [];
    const trap = (name) => new Proxy(function () {}, { get: (_, k) => (k === "then" ? undefined : trap(`${name}.${String(k)}`)), apply: () => { out.push(name); } });
    const apiJson = trap("apiJson"), api = trap("api"), fetch = trap("fetch"), localStorage = trap("localStorage");
    const sessionStorage = trap("sessionStorage"), indexedDB = trap("indexedDB"), caches = trap("caches");
    const chatHistoryToSend = () => [], savedElsewhere = () => false, loadConversationList = () => {}, followupsInHand = () => [];
    chatHistoryToSend.saved = () => {};
    const savedPersona = () => null, streamChatEvents = { heldBody: () => ({}) };
    """
    #: A long turn's checkpoints and the finished turn's save: kept in the page's memory alone, for Copy chat.
    kit = traps + """
    const Kit = { assistantMessageActions: () => {}, chatTurnPayload: () => ({ answer: "kept words" }), chatSendTurn: {} };
    """
    seen = run(_stage("chat-turn-after.js", "keepInMemory", "persist", "saved", "checkpointTurn", "writeCheckpoint"), kit, """
    Kit.chatSendTurn.stage = STAGE;
    STAGE.record = () => ({ question: "q" });
    STAGE.saveFailed = () => out.push("saveFailed");
    const convRef = { id: null, private: true, turns: [] };
    const t = { opts: {}, question: "q", bubble: {}, convRef, viewing: () => false, answerRaw: "", toolEvents: [], sentImages: [],
      sentDocuments: [], sentFiles: [], sentMediaFiles: [], sentAttachments: [], sentBoards: [],
      timeline: { text: () => "so far", thinkingText: () => "", serialise: () => [] } };
    await STAGE.checkpointTurn(t);
    await STAGE.persist(t);
    return [out, convRef.id, convRef.turns[0].kept.answer];
    """)
    assert seen == [[], None, "kept words"]

    #: And the flag goes on the wire: the turn hands it to the stream, the stream puts it in the request's body.
    sent = run(_stage("chat-turn-stream.js", "stream"), """
    const $ = () => ({ value: "" }), chatHistoryToSend = () => [], setTimeout = () => 0;
    const chatGuides = { attached: [] };
    const Kit = { chatSendTurn: { stage: { onStreamStart: () => ({}), onStreamTools: () => ({}), onStreamExtras: () => ({}) } } };
    let options; const streamChat = async (o) => { options = o; throw new Error("sent"); };
    """, """
    const flags = [];
    for (const priv of [true, false]) {
      try { await STAGE.stream({ opts: {}, convRef: { private: priv }, controller: {}, sentAttachments: [], sentBoards: [] }); } catch (e) { if (e.message !== "sent") throw e; }
      flags.push(options.isPrivate);
    }
    return flags;
    """)
    assert sent == [True, False]
    bodies = run(function("answer-kit.js", "streamChatEvents"), """
    const bodies = [], ensureModule = () => Promise.resolve(), chatConv = {}, screenContext = async () => null;
    const Kit = { askOpenContext: () => ({}) };
    const api = { stream: async (url, init) => { bodies.push(JSON.parse(init.body)); throw new Error("sent"); } };
    streamChatEvents.attachmentsBody = () => {}; streamChatEvents.skillBody = () => {};
    """, """
    for (const isPrivate of [true, false]) {
      try { await streamChatEvents({ question: "q", isPrivate }); } catch (e) { if (e.message !== "sent") throw e; }
    }
    return bodies.map((b) => b.private ?? false);
    """)
    assert bodies == [True, False]


def test_leaving_a_private_chat_with_messages_asks_once_then_discards():
    js = app_js_text()
    held = _function(js, "chatLeaveHeld")
    assert "!chatConv.private" in held and "chatConv.turns.length" in held and "chatStreaming?.conv === chatConv" in held
    # every way out of the pane goes through it
    assert "if (chatLeaveHeld(newChatConversation)) return;" in js
    assert "if (chatLeaveHeld(() => openConversation(id))) return;" in js
    assert re.search(r"async function deleteCurrentChat\(\) \{\s+if \(chatConv\.private \|\|", js)
    leave = _function(PRIVATE_JS, "chatPrivateLeave")
    assert leave.count("confirmDialog(") == 1
    assert '"Discard this private chat?' in leave and 'confirmLabel: "Discard"' in leave
    assert "chatController?.abort()" in leave and "chatConv = { id: null, turns: [] };" in leave
    assert leave.index("if (!ok) return;") < leave.index("retry();")
    # closing the tab asks too
    #: the app's one guard (navigation.js), not a second listener here
    nav = frontend_text("navigation.js")
    assert 'addEventListener("beforeunload"' not in PRIVATE_JS
    assert "chatConv.private && chatConv.turns.length" in nav


def test_the_switch_ends_an_empty_private_chat_in_place_and_asks_for_a_full_one():
    toggle = _function(PRIVATE_JS, "chatPrivateToggle")
    assert "return newChatConversation();" in toggle  # the guard asks
    assert "chatConv.private = false;" in toggle
    start = _function(PRIVATE_JS, "chatPrivateStart")
    assert "chatConv.private = true;" in start and "newChatConversation()" in start


def test_the_code_is_a_lazy_file_with_its_stylesheet_and_stand_ins():
    modules = lazy_modules_source()
    assert '"/css/chat-private-lazy.css", "/js/chat-private.js"' in modules
    stand_ins = stand_ins_source()
    for name in ("chatPrivateStart", "chatPrivateToggle", "chatPrivateLeave"):
        assert name in stand_ins
    # nothing at boot defines them: the boot scripts only call upward into the stand-ins
    boot_text = with_pieces("chat-attach.js") + with_pieces("chat.js")
    assert not re.search(r"function chatPrivate(Start|Toggle|Leave)\(", boot_text)


def test_the_empty_pane_says_what_is_kept_and_offers_the_way_out():
    """The owner, 2026-12-22: "the new private chat could look a lot better"."""
    empty = _function(PRIVATE_JS, "chatPrivateEmpty")
    assert '"Off the record"' in empty and "PRIVATE_EMPTY_LINE" in empty and "ph-ghost" in empty
    assert '"Not saved"' in PRIVATE_JS and '"Still saved"' in PRIVATE_JS
    assert '" End private chat"' in empty and "chatPrivateToggle();" in empty


def test_going_in_and_out_is_one_crossfade_that_a_second_press_cannot_confuse():
    """The owner, 2026-12-22: "the visual transition ... has no smooth transition"."""
    shift = _function(PRIVATE_JS, "chatPrivateShift")
    assert "document.startViewTransition(settle)" in shift
    #: reduced motion, interface animations off and an older engine change at once
    assert re.search(r'reducedMotionWanted\(\) \|\| root\.dataset\.uiMotion === "off" \|\| !document\.startViewTransition\) return change\(\);', shift)
    #: a change still waiting for its frame is applied before the next press reads the state
    for name in ("chatPrivateStart", "chatPrivateToggle"):
        body = _function(PRIVATE_JS, name)
        assert body.index("settle();") < body.index("chatConv.private")
        assert "chatPrivateShift(" in body
    leave = _function(PRIVATE_JS, "chatPrivateLeave")
    assert "chatPrivateShift(" in leave
    #: only the discarded chat's own stream is stopped, and it is not announced as still coming
    assert re.search(r"if \(chatStreaming\?\.conv === chatConv\) \{\s+chatStreaming\.announced = true;\s+chatController\?\.abort\(\);", leave)
    #: New chat on an empty private one takes the crossfade too, with nothing to ask
    held = _function(app_js_text(), "chatLeaveHeld")
    assert "retry === newChatConversation" in held and "chatPrivateLeave(retry, full);" in held


def test_the_crossfade_names_only_the_chat_pane_and_only_while_it_runs():
    css = (CSS_DIR / "chat-private-lazy.css").read_text(encoding="utf-8")
    named = re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{[^{}]*view-transition-name: chat-private-pane", css)
    assert [n.strip().split("\n")[-1] for n in named] == [":root.chat-private-shift #chat-main"]
    assert "animation-duration: var(--ui-slow);" in css and "pointer-events: none;" in css
