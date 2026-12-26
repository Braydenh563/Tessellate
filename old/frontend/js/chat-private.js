// A private chat (INBOX 1481), loaded by `chatPrivate` (lazy-entries.js) on the first
// press of its switch.
//: **A chat that is not kept** (the owner: "privat chat sessions might be
//: good??"). While `chatConv.private` is on: no row is written (the three
//: writes in chat-attach.js's `chatSendTurn` skip it), the turn goes to the
//: server marked `private` (`streamChatEvents`' `isPrivate`), which keeps
//: nothing of it (`ChatRequest.private`, routes_chat.py), and the transcript
//: lives in this page only. The answer still comes from the notes.
//:
//: Three ways in, one function: the switch in the composer's settings, the
//: chat head's ⋯ and the palette's "Private chat". Leaving a private chat that
//: has messages (New chat, another chat, Delete, closing the page) asks once
//: and then discards it.
(() => {
  const PRIVATE_EMPTY_LINE = "Private chat. Nothing here is saved or remembered.";

  //: What is kept and what is not, as the server has it (`ChatRequest.private`):
  //: a change to a note or a file, and a copy saved by hand, stay.
  const PRIVATE_FACTS = [
    ["ph-eye-slash", "Not saved", "This chat, its history and anything learned from it."],
    ["ph-floppy-disk", "Still saved", "Changes to your notes and files, and copies you keep."],
  ];

  function chatPrivateEl(tag, className, text) {
    const el = document.createElement(tag);
    el.className = className;
    if (text) el.textContent = text;
    return el;
  }

  function chatPrivateIcon(name) {
    const glyph = chatPrivateEl("i", `ph ${name}`);
    glyph.setAttribute("aria-hidden", "true");
    return glyph;
  }

  //: The empty pane, in place of the welcome and the starters: what this is,
  //: what it keeps, and the way out.
  function chatPrivateEmpty(box) {
    const empty = chatPrivateEl("div", "chat-empty chat-empty-private");
    const emblem = chatPrivateEl("div", "chat-private-emblem");
    emblem.append(chatPrivateIcon("ph-ghost"));
    const facts = chatPrivateEl("ul", "chat-private-facts");
    for (const [icon, label, words] of PRIVATE_FACTS) {
      const fact = chatPrivateEl("li", "");
      const said = chatPrivateEl("span", "");
      said.append(chatPrivateEl("strong", "", label), chatPrivateEl("span", "muted", words));
      fact.append(chatPrivateIcon(icon), said);
      facts.append(fact);
    }
    const end = chatPrivateEl("button", "ghost small chat-private-end");
    end.type = "button";
    end.append(chatPrivateIcon("ph-sign-out"), " End private chat");
    end.addEventListener("click", () => {
      chatPrivateToggle();
      $("chat-input").focus(); // the button leaves with the pane it is on
    });
    empty.append(
      emblem,
      chatPrivateEl("p", "empty-title", "Off the record"),
      chatPrivateEl("p", "muted chat-empty-line", PRIVATE_EMPTY_LINE),
      facts,
      end,
    );
    box.appendChild(empty);
    fitChatEmpty(); // a short pane gets the tighter card (`.is-short`)
  }

  //: **One transition, both ways** (the owner, 2026-12-22: "no smooth
  //: transition"): the chat pane, head to composer, crossfades as one picture
  //: (a view transition, so nothing moves and nothing is cloned). The change
  //: itself runs a frame later, so a press that lands first applies it at once
  //: (`settle`), and the last press wins.
  let waiting = null;
  let latest = null;

  function settle() {
    const change = waiting;
    waiting = null;
    return change?.();
  }

  function chatPrivateShift(change) {
    settle();
    const root = document.documentElement;
    if (reducedMotionWanted() || root.dataset.uiMotion === "off" || !document.startViewTransition) return change();
    waiting = change;
    root.classList.add("chat-private-shift");
    const shift = (latest = document.startViewTransition(settle));
    for (const promise of [shift.ready, shift.updateCallbackDone]) promise?.catch(() => {}); // skipped by a newer one: not an error
    shift.finished.catch(() => {}).then(() => {
      if (shift === latest) root.classList.remove("chat-private-shift");
    });
  }

  function chatPrivateRepaint() {
    clearChatEmptyState();
    $("chat-messages").replaceChildren();
    renderChatEmptyState();
    syncChatPrivate();
  }

  //: Switch the open, empty chat to private in place, or start a fresh one first.
  function chatPrivateStart() {
    settle();
    if (chatConv.private) return;
    chatPrivateShift(() => {
      const fresh = chatConv.id === null && !chatConv.turns.length && !chatStreaming;
      if (!fresh) newChatConversation();
      chatConv.private = true;
      chatPrivateRepaint();
      $("chat-input").focus();
    });
  }

  //: The one switch: on starts one, on a private chat it ends it.
  function chatPrivateToggle() {
    settle();
    if (!chatConv.private) return chatPrivateStart();
    if (chatConv.turns.length || chatStreaming?.conv === chatConv) return newChatConversation();
    chatPrivateShift(() => {
      chatConv.private = false;
      chatPrivateRepaint();
    });
  }

  //: Asked once, then gone: a stream still running is stopped, the messages are
  //: dropped, and `retry` (the New chat or the chat that was being opened) goes
  //: on. An empty one has nothing to ask about and only takes the crossfade.
  async function chatPrivateLeave(retry, hasMessages) {
    const ok =
      !hasMessages ||
      (await confirmDialog("Discard this private chat? Its messages are not saved anywhere.", {
        confirmLabel: "Discard",
      }));
    if (!ok) return;
    chatPrivateShift(() => {
      //: Only its own stream (this one may be open over another chat's answer),
      //: and no "still answering, the reply will appear there" for a discarded one.
      if (chatStreaming?.conv === chatConv) {
        chatStreaming.announced = true;
        chatController?.abort();
      }
      chatQueue.items = []; // its waiting messages go with it, not into the next chat
      chatConv = { id: null, turns: [] };
      return retry();
    });
  }

  //: A closed tab is a closed chat: the browser asks before it goes (the one
  //: `beforeunload` guard, navigation.js, reads `chatConv.private`).

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { chatPrivateEmpty, chatPrivateLeave, chatPrivateStart, chatPrivateToggle });
})();
