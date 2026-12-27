// The margin reader: earlier notes that bear on what is being written, said
// quietly beside it (WORLD_CLASS_PLAN I2, H8; L-ui-modernisation-8508).
//
// It never moves the text or the caret and never opens anything by itself.
// With room beside the words the notes stand in that room, level with the
// paragraph (`marginGutter`); with none, a narrow window or a phone, the best
// one is a single line in the bar at the foot (`marginLine`). No earlier note
// that bears on it: nothing at all. One press reads the note beside the page,
// one cites it at the caret, one hides it here for good.
//
// On until switched off: one switch in the dock's menu ("While you write") and
// in a note's foot, remembered per device. Loaded with the Library bundle after
// documents.js (one global scope, classic scripts).
//
// The timing: 1.2 s after typing stops in a paragraph, one request in flight, a
// reply for a paragraph that has since changed is dropped, and a paragraph
// already read is not read again. That request is the local reading (no model).
// Staying on the paragraph for five seconds more asks the model, once, whether
// what was found agrees; its answer replaces the first only if the paragraph is
// still the same.

(() => {
  const MARGIN_KEY = "doc-margin-reader";
  const MARGIN_HIDDEN_KEY = "margin-not-this";
  const MARGIN_PAUSE_MS = 1200;
  const MARGIN_JUDGE_MS = 5000;
  //: The narrowest room (px) a note can be read in beside the text, and the widest it takes.
  //: `arrow`: what the back-to-top arrow takes at the foot of a long document.
  const MARGIN_ROOM = { least: 160, most: 264, gap: 16, arrow: 72 };
  //: A foot narrower than this has no room for a line beside its buttons (`.is-tight`).
  const MARGIN_FOOT_TIGHT = 640;
  const MARGIN_KIND_WORDS = {
    repeats: "Repeats",
    contradicts: "Differs",
    answers: "Answers",
    date: "Date",
    related: "Related",
  };

  //: The reader's state in this editing session, one name in the shared scope.
  //: `note` is the note editor's textarea and column while its form is open
  //: (`note-margin-mount`); null means the document editor is the one read.
  //: `asked` is the paragraph last read, `judged` the one the model has seen,
  //: `drawn` what is on screen, so an unchanged reading leaves the page alone.
  const marginState = { on: false, timer: null, judgeTimer: null, inFlight: false, asked: "", judged: "", drawn: "", from: 0, cards: [], held: null, follows: null, place: "", note: null };
  //: What was hidden beside the document or note being written: source ids and,
  //: for a date card, `date:<when>` keys (see `marginCardKey`). Kept per place.
  const marginDismissed = new Set();
  //: Held, not looked up: it moves between the text's row and the bar at the foot.
  const marginDocHost = $("doc-margin");

  //: What "Not this" remembers a card by: its source note, or for a date card,
  //: which has none, the day it names. Without one the card came back (X27).
  function marginCardKey(card) {
    if (card.source_entry_id) return card.source_entry_id;
    return card.kind === "date" && card.when ? `date:${card.when}` : null;
  }

  //: A margin that cannot read stays quiet, but the lag log (Settings, Logs)
  //: now has the reason; the log is a lazy module, so it may not be there yet.
  function marginLogError(error) {
    window.lagNoteError?.(`Margin reader: ${error?.message || error}`, error?.stack);
  }

  //: The note form being written in: one left open on another tab waits there, and the document is what is read.
  function marginNote() {
    const note = marginState.note;
    if (note && !note.textarea.isConnected) marginState.note = null;
    return marginState.note?.surface?.offsetParent ? note : null;
  }

  function marginHost() {
    return marginNote()?.host || marginDocHost;
  }

  function marginNoteView(textarea) {
    return typeof noteSurfaceViews !== "undefined" ? noteSurfaceViews.get(textarea) : null;
  }

  function marginDocView() {
    return typeof docCmView !== "undefined" ? docCmView : null;
  }

  //: The same paragraph rule as the document's, over a textarea: the lines
  //: around the caret up to the blank ones.
  function marginNoteParagraph(textarea) {
    //: Once the rendering editor is mounted the textarea is only its mirror.
    const view = marginNoteView(textarea);
    const value = view ? view.state.doc.toString() : textarea.value;
    const lines = value.split("\n");
    const head = view ? view.state.selection.main.head : textarea.selectionStart;
    const caret = value.slice(0, head).split("\n").length - 1;
    let first = caret;
    let last = caret;
    while (first > 0 && lines[first - 1].trim() !== "") first--;
    while (last < lines.length - 1 && lines[last + 1].trim() !== "") last++;
    const from = lines.slice(0, first).reduce((at, line) => at + line.length + 1, 0);
    return { text: lines.slice(first, last + 1).join("\n").trim(), from, ordinal: first + 1 };
  }

  function marginParagraphAtCaret() {
    const note = marginNote();
    if (note) return marginNoteParagraph(note.textarea);
    const view = marginDocView();
    //: A code file, a diagram or a table is not prose (nor is a page offered as Python), and Read has no caret.
    if ($("doc-python-offer")) return null;
    if (!view || !currentDoc || $("doc-margin-reader").classList.contains("hidden") || !view.dom.offsetParent) return null;
    const doc = view.state.doc;
    let first = doc.lineAt(view.state.selection.main.head).number;
    let last = first;
    while (first > 1 && doc.line(first - 1).text.trim() !== "") first--;
    while (last < doc.lines && doc.line(last + 1).text.trim() !== "") last++;
    const from = doc.line(first).from;
    return { text: doc.sliceString(from, doc.line(last).to).trim(), from, ordinal: first };
  }

  //: --- What was hidden, per document or note ----------------------------------

  function marginLoadPlace() {
    const note = marginNote();
    const id = note ? note.entryId : currentDoc?.id;
    const place = id ? `${note ? "note" : "document"}:${id}` : "";
    if (place === marginState.place) return;
    marginState.place = place;
    marginDismissed.clear();
    for (const key of prefs.json(MARGIN_HIDDEN_KEY, {})[place] || []) marginDismissed.add(key);
  }

  //: The newest forty places, thirty notes each: a preference, not a record.
  function marginSavePlace() {
    if (!marginState.place) return;
    const { [marginState.place]: _was, ...rest } = prefs.json(MARGIN_HIDDEN_KEY, {});
    const kept = Object.entries(rest).slice(-39);
    if (marginDismissed.size) kept.push([marginState.place, [...marginDismissed].slice(-30)]);
    prefs.setJSON(MARGIN_HIDDEN_KEY, Object.fromEntries(kept));
  }

  //: --- One earlier note --------------------------------------------------------

  async function marginRemind(card, button) {
    button.disabled = true;
    try {
      const made = await apiJson("/reminders", { method: "POST", body: JSON.stringify({ text: card.paragraph.slice(0, 200), due_at: card.when }) });
      reminderMadeUndo(made);
      toast(`Reminder set for ${card.phrase}.`);
      marginDrop(card);
    } catch (error) {
      toast(error.message || voiceLine("failed", "make that reminder"), true);
      button.disabled = false;
    }
  }

  //: `[[Title]]` where the caret is, on a press only, and one Undo takes it back.
  function marginCite(card) {
    const note = marginNote();
    const box = note ? noteSurfaceFor(note.textarea) || textareaSurface(note.textarea) : docSurface();
    const { from, to } = box.selection();
    const name = card.source_title.replace(/[[\]|]/g, " ").replace(/\s+/g, " ").trim();
    const before = from > 0 ? box.text.slice(from - 1, from) : "";
    box.setRangeText(`${before && !/[\s([]/.test(before) ? " " : ""}[[${name}]]`, from, to, "end");
    box.focus();
    marginDrop(card);
  }

  function marginDrop(card) {
    marginRender(marginState.cards.filter((one) => one !== card));
  }

  //: The first time, where they all go off: the one line on a phone has no head to hold the switch.
  function marginHiddenSaid() {
    const first = !marginHiddenSaid.said;
    marginHiddenSaid.said = true;
    if (!first) return "Hidden here from now on.";
    return `Hidden here from now on. ${marginNote() ? "The notepad button below the note" : "Margin reader, in the document's More menu,"} turns them all off.`;
  }

  function marginCard(card) {
    const box = document.createElement("article");
    box.className = `doc-margin-card is-${card.kind}`;
    //: A note's own heading marks ("# Title") are markdown, not words to read (L-ui-modernisation-343).
    const plain = (text) => String(text || "").replace(/^\s{0,3}#{1,6}\s+/gm, "");
    const isDate = card.kind === "date";
    const said = plain(isDate ? card.text : card.source_text || card.text);
    const name = plain(card.source_title) || (card.kind === "answers" ? "Your open question" : "");
    const open = document.createElement("button");
    open.type = "button";
    open.className = "doc-margin-open";
    //: The one line has no heading over it, so a glyph says what it is.
    const glyph = document.createElement("i");
    glyph.className = `ph ph-${isDate ? "calendar-blank" : "notepad"} ph-lead doc-margin-glyph`;
    glyph.setAttribute("aria-hidden", "true");
    open.append(glyph);
    const kind = MARGIN_KIND_WORDS[card.kind] || card.kind;
    //: "Related" is what every one of them is, so only the others say their kind.
    if (card.kind !== "related" && !isDate) open.append(chip(kind, `item-label${card.kind === "contradicts" ? " is-warn" : ""}`));
    if (card.judged_by) open.append(chip("from the model", "item-label"));
    if (name) {
      const title = document.createElement("strong");
      title.className = "doc-margin-card-title";
      title.textContent = name;
      open.append(title, " ");
    }
    //: A note that is one line is its own title: said once.
    const more = said.startsWith(name.replace(/…$/, "")) ? said.slice(name.replace(/…$/, "").length).replace(/^[\s.:,;]+/, "") : said;
    if (more) {
      const text = document.createElement("span");
      text.className = "doc-margin-card-text";
      text.textContent = more;
      open.append(text);
    }
    open.title = shortcutTitle(isDate ? "Make a reminder" : "Read it beside this page", "marginNote");
    if (card.reason) open.setAttribute("aria-description", card.reason);
    open.addEventListener("click", () => (isDate ? marginRemind(card, open) : openBeside("note", card.source_entry_id)));
    const actions = document.createElement("div");
    actions.className = "doc-margin-card-actions";
    const button = (glyph, label, onClick) => {
      const b = smallButton(`ph:${glyph}`, label, onClick);
      b.classList.add("icon-only");
      b.setAttribute("aria-label", name ? `${label}: ${name}` : label);
      actions.append(b);
    };
    if (card.source_title) button("quotes", "Cite it here", () => marginCite(card));
    button("x", "Not this", () => {
      const key = marginCardKey(card);
      const place = marginState.place;
      if (key) marginDismissed.add(key);
      marginSavePlace();
      const held = box.contains(document.activeElement);
      marginDrop(card);
      if (held) marginFocus() || marginBack();
      toast(marginHiddenSaid(), false, {
        action: ["Undo", () => {
          //: Another page opened since: the note comes back on the page it was hidden from.
          if (place !== marginState.place) {
            const kept = prefs.json(MARGIN_HIDDEN_KEY, {});
            prefs.setJSON(MARGIN_HIDDEN_KEY, { ...kept, [place]: (kept[place] || []).filter((one) => one !== key) });
            return;
          }
          marginDismissed.delete(key);
          marginSavePlace();
          marginRender([card, ...marginState.cards]);
        }],
      });
    });
    const reason = document.createElement("p");
    reason.className = "doc-margin-card-reason";
    reason.textContent = isDate ? "" : card.reason || "";
    box.append(open, reason, actions);
    return box;
  }

  //: --- Where it stands ----------------------------------------------------------

  //: The room right of the words, clear of the scrollbar, in the row the text stands in.
  function marginRoom(note) {
    const words = note ? note.surface : marginDocView().scrollDOM;
    const box = note ? words.parentElement : $("doc-source-wrap");
    const line = note ? null : words.querySelector(".cm-line");
    const edge = (!note && window.blendPage?.().right) || Math.max(words.getBoundingClientRect().right, line?.getBoundingClientRect().right || 0);
    const pad = note ? parseFloat(getComputedStyle(box).paddingRight) || 0 : MARGIN_ROOM.gap;
    const row = box.getBoundingClientRect();
    return { box, words, left: edge - row.left + MARGIN_ROOM.gap, width: row.right - pad - edge - MARGIN_ROOM.gap };
  }

  function marginPlace() {
    const note = marginNote();
    const host = marginHost();
    if (!note && !marginDocView()) return;
    $("doc-statusbar")?.classList.remove("is-whispering");
    const room = marginRoom(note);
    const beside = room.width >= MARGIN_ROOM.least;
    host.classList.toggle("is-line", !beside);
    host.classList.toggle("is-beside", beside);
    host.style.clipPath = host.style.transform = host.style.width = "";
    if (beside) marginGutter(note, host, room);
    else marginLine(note, host);
  }

  function marginGutter(note, host, room) {
    if (host.parentElement !== room.box) room.box.append(host);
    host.style.left = `${Math.round(room.left)}px`;
    host.style.width = `${Math.round(Math.min(room.width, MARGIN_ROOM.most))}px`;
    const list = host.querySelector(".doc-margin-cards");
    for (const card of list.children) card.hidden = false;
    const height = note ? room.words.offsetTop + room.words.offsetHeight : room.box.clientHeight - MARGIN_ROOM.arrow;
    //: As many as fit without reaching past the box, so nothing grows for them.
    for (const card of [...list.children].slice(1).reverse()) {
      if (host.offsetHeight <= height) break;
      card.hidden = true;
    }
    const view = note ? marginNoteView(note.textarea) : marginDocView();
    const at = view?.coordsAtPos(Math.min(marginState.from, view.state.doc.length));
    const level = at ? at.top - room.box.getBoundingClientRect().top : 0;
    const top = Math.round(Math.max(0, Math.min(level, height - host.offsetHeight)));
    host.style.top = `${top}px`;
    marginState.held = { scrolled: room.words.scrollTop, above: top, below: height + (note ? 0 : MARGIN_ROOM.arrow) - host.offsetHeight - top };
    marginFollow();
    if (note || marginState.follows === room.words) return;
    marginState.follows = room.words;
    room.words.addEventListener("scroll", marginFollow, { passive: true });
  }

  //: The notes stay level with their paragraph and end where the page does: two styles on one small box, no layout.
  function marginFollow() {
    if (!marginDocHost.classList.contains("is-beside") || !marginState.follows) return;
    const { scrolled, above, below } = marginState.held;
    const by = scrolled - marginState.follows.scrollTop;
    marginDocHost.style.transform = by ? `translateY(${by}px)` : "";
    marginDocHost.style.clipPath = -by > above || by > below ? `inset(${Math.max(0, -by - above)}px 0 ${Math.max(0, by - below)}px)` : "";
  }

  function marginLine(note, host) {
    //: The blended design has no bar at the foot, so there the line lies over the last of the page.
    const foot = note ? note.button.parentElement : window.blendPage ? $("doc-panes").parentElement : $("doc-statusbar");
    if (host.parentElement !== foot) {
      if (note) note.button.after(host);
      else if (window.blendPage) foot.append(host);
      else foot.querySelector(".doc-statusbar-spacer").before(host);
    }
    [...host.querySelectorAll(".doc-margin-card")].forEach((card, i) => { card.hidden = i > 0; });
    if (note || window.blendPage) return;
    //: A bar with no room for a readable line gives it the whole of itself, but for the file type and Stop reading.
    foot.classList.toggle("is-whispering", host.offsetWidth < 280);
  }

  //: A note's foot keeps a line for it where its buttons fill the row, with the
  //: word count in it at rest: a line that came and went would move Save.
  function marginFoot() {
    const note = marginNote();
    const foot = note?.button.parentElement;
    foot?.classList.toggle("is-tight", marginState.on && foot.offsetWidth < MARGIN_FOOT_TIGHT);
  }

  function marginRender(cards) {
    const host = marginHost();
    if (!host) return;
    marginState.cards = cards;
    const drawn = cards.map((card) => `${marginCardKey(card)}:${card.kind}:${card.judged_by || ""}`).join("|");
    if (drawn !== marginState.drawn) {
      marginState.drawn = drawn;
      const head = document.createElement("div");
      head.className = "doc-margin-head";
      const from = document.createElement("span");
      from.textContent = "From your notes";
      //: I9: the way into Settings, Learned from your notes, from the notes themselves.
      const learned = openSettingsModal.learnedLink("");
      learned.setAttribute("aria-label", learned.textContent.trim());
      learned.classList.add("icon-only");
      learned.querySelector(".ph-text")?.remove();
      const off = smallButton("ph:eye-slash", "Turn off the margin reader", marginToggle);
      off.classList.add("icon-only");
      off.setAttribute("aria-label", "Turn off the margin reader");
      head.append(from, learned, off);
      const list = document.createElement("div");
      list.className = "doc-margin-cards";
      for (const card of cards) list.append(marginCard(card));
      host.replaceChildren(...(cards.length ? [head, list] : []));
    }
    host.classList.toggle("hidden", !cards.length);
    if (cards.length) marginPlace();
    else $("doc-statusbar")?.classList.remove("is-whispering");
    document.dispatchEvent(new Event("doc-margin"));
  }

  function marginClear() {
    clearTimeout(marginState.timer);
    clearTimeout(marginState.judgeTimer);
    marginState.asked = marginState.judged = "";
    marginRender([]);
  }

  //: --- Keys ----------------------------------------------------------------------

  function marginFocus() {
    const first = marginHost()?.querySelector(".doc-margin-card:not([hidden]) .doc-margin-open");
    if (!first?.offsetParent) return false;
    first.focus({ preventScroll: true });
    return true;
  }

  function marginBack() {
    const note = marginNote();
    const view = note ? marginNoteView(note.textarea) : marginDocView();
    (view || note?.textarea)?.focus({ preventScroll: true });
  }

  //: The shortcut (`marginNote`, settings-wiring.js): to the note beside the words, and back.
  window.marginGo = () => {
    if (marginHost()?.contains(document.activeElement)) marginBack();
    else if (!marginFocus()) toast("No earlier note beside this paragraph.", "info");
  };

  //: --- Reading ----------------------------------------------------------------------

  async function marginAsk(judge) {
    const at = marginParagraphAtCaret();
    if (!at || at.text.length < 12) {
      if (marginState.cards.length) marginClear();
      return;
    }
    marginLoadPlace();
    if (judge ? marginState.judged === at.text : marginState.asked === at.text) return;
    if (marginState.inFlight) {
      marginSchedule();
      return;
    }
    marginState.inFlight = true;
    const note = marginNote();
    const place = marginState.place;
    const body = {
      paragraph: at.text,
      ordinal: at.ordinal,
      document_id: note || !currentDoc ? null : currentDoc.id,
      entry_id: marginNote()?.entryId ?? null,
      exclude: [...marginDismissed].filter(Number.isInteger),
      judge,
    };
    try {
      const reply = await apiJson("/editor/read", { method: "POST", body: JSON.stringify(body) });
      const now = marginParagraphAtCaret();
      if (!marginState.on || !now || now.text !== at.text || place !== marginState.place) return; // the paragraph moved on
      marginState.asked = at.text;
      if (judge) marginState.judged = at.text;
      if (reply.off) {
        marginClear();
        if (prefs.get(MARGIN_KEY, null) === "1") marginOffNote();
        return;
      }
      //: Nothing changes under a hand that is on it.
      if (marginHost().contains(document.activeElement)) return;
      marginState.from = now.from;
      //: A note being written has its own "Remind me" offer (quickadd.js), so a date is said once.
      const cards = (reply.cards || []).filter((c) => !marginDismissed.has(marginCardKey(c)) && !(note && c.kind === "date"));
      for (const card of cards) card.paragraph = at.text;
      marginRender(cards.sort((a, b) => (a.kind === "date") - (b.kind === "date")));
      const judgeable = cards.some((c) => c.kind === "related" || c.kind === "repeats");
      if (!judge && judgeable) marginState.judgeTimer = setTimeout(() => marginAsk(true), MARGIN_JUDGE_MS);
    } catch (error) {
      // A margin that cannot read says nothing rather than a toast per pause.
      marginLogError(error);
    } finally {
      marginState.inFlight = false;
    }
  }

  //: Only for somebody who turned it on by hand here: anyone else sees nothing.
  function marginOffNote() {
    marginOffNote.said ||= toast("The margin reader is switched off in Settings, What it knows about you.", "info") || true;
  }

  function marginSchedule() {
    if (!marginState.on) return;
    clearTimeout(marginState.timer);
    clearTimeout(marginState.judgeTimer);
    marginState.timer = setTimeout(() => marginAsk(false), MARGIN_PAUSE_MS);
  }

  function applyMarginReader(on) {
    marginState.on = on;
    const button = $("doc-margin-reader");
    if (button) {
      button.setAttribute("aria-pressed", String(on));
      button.title = on ? "Hide the margin reader" : "Show related notes in the margin";
    }
    marginNote()?.button.setAttribute("aria-pressed", String(on));
    marginFoot();
    if (on) marginSchedule();
    else marginClear();
  }

  function marginToggle() {
    try {
      prefs.set(MARGIN_KEY, marginState.on ? "0" : "1");
    } catch {
      // A private window can refuse storage; the switch still applies for now.
    }
    applyMarginReader(!marginState.on);
    //: It is one switch for documents and notes, so turning it off here says so, with the way back.
    if (!marginState.on) toast("Earlier notes are off, in documents and in notes.", false, { action: ["Undo", () => marginState.on || marginToggle()] });
  }

  $("doc-margin-reader")?.addEventListener("click", marginToggle);

  //: Escape goes back to the words: the notes are reached from them.
  function marginKeys(host) {
    host?.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      event.stopPropagation();
      marginBack();
    });
  }

  //: A pane opened, a window made narrower: the same notes, put where there is room now.
  //: The document gutters' own observer reports it (the wake sources are capped).
  function marginWatch(area) {
    if (!area) return;
    area.dataset.marginRoom = "";
    watchDocGutter(area);
  }
  window.marginFit = () => {
    marginFoot();
    if (marginState.cards.length) marginPlace();
  };
  marginWatch($("doc-source-wrap"));

  //: The note editor's margin (WORLD_CLASS_PLAN I2, the note half): the same
  //: reader and the same switch. Called by the edit form with a
  //: `note-margin-mount` event once the Library bundle is here (note-edit-panels.js).
  document.addEventListener("note-margin-mount", ({ detail: { textarea, host, button, entryId } }) => {
    marginClear();
    const surface = textarea.closest(".note-composer");
    marginState.note = { textarea, host, button, entryId, surface };
    marginState.place = "";
    button.addEventListener("click", marginToggle);
    marginKeys(host);
    //: The surface holds both the textarea and, once mounted, its editor.
    for (const type of ["keyup", "mouseup"]) surface?.addEventListener(type, marginSchedule);
    marginWatch(surface?.parentElement);
    applyMarginReader(marginState.on);
  });

  //: Typing and moving the caret both mean "this paragraph": the editor's own
  //: DOM events, so this file needs no hook inside the CodeMirror setup.
  for (const type of ["keyup", "mouseup"]) {
    $("doc-editor")?.addEventListener(type, marginSchedule);
  }
  marginKeys(marginDocHost);
  //: One brought back in Settings (L-ui-modernisation-9500): the place's list is read again, and its paragraph.
  document.addEventListener("margin-hidden-changed", () => {
    marginState.place = marginState.asked = marginState.judged = "";
    marginSchedule();
  });
  //: Another document, or none: its notes go with it.
  document.addEventListener("doc-shown", () => {
    if (marginNote()) return;
    marginClear();
  });

  let kept = null;
  try {
    kept = prefs.get(MARGIN_KEY, null);
  } catch {
    // No storage: the margin starts on, which is its default anyway.
  }
  applyMarginReader(kept !== "0");
})();
