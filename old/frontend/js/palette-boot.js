// palette-boot.js: what boot and the eager files read synchronously from palette.js (L-general-153):
// the tab and open-subject readers, the popup's element handles and the composer queue (Chat's is
// registered at load). palette.js itself is lazy (bundle `palette`, lazy-entries.js); its doors are stand-ins there.

//: **And the ones that only make sense where you are** (INBOX 190: "it needs
//: to be more versatile and usable across the whole app, the user should be
//: able to use it as the guiding hand"). The twelve above are the agent's
//: whole repertoire wherever it is opened, which is right for a panel that
//: floats over everything and wrong as the *first* thing offered: opened over
//: a document, "Tag my untagged notes" is the least likely thing anybody
//: wants, and "summarise this document" was not on the list at all.
//:
//: So each tab names two, shown first under the tab's own name, and the
//: twelve follow unchanged. Two rather than five: a starter list long enough
//: to read is a starter list nobody reads, and the box is right there.
const AGENT_TAB_STARTERS = {
  dashboard: [
    { label: "What changed today?", text: "What changed in my notebook today?" },
    { label: "What should I pick up?", text: "What loose ends should I pick up next?" },
  ],
  notes: [
    { label: "Summarise what I have open", text: "Summarise the note I have open." },
    { label: "Tag this note", text: "Suggest tags for the note I have open." },
  ],
  chat: [
    { label: "Summarise this conversation", text: "Summarise this conversation." },
    { label: "File the last answer", text: "Save the last answer as a note." },
  ],
  graph: [
    { label: "What links to this?", text: "What is linked to the note I have open?" },
    { label: "Link related notes", text: "Link notes that belong together." },
  ],
  library: [
    { label: "Summarise what I have open", text: "Summarise the document or board I have open." },
    { label: "What is in here?", text: "What is in the board or map I have open?" },
  ],
  documents: [
    { label: "Summarise this document", text: "Summarise the document I have open." },
    { label: "Pull out the key points", text: "List the key points of the document I have open." },
  ],
  timeline: [
    { label: "What did I write this week?", text: "What did I write this week?" },
    { label: "What changed today?", text: "What changed in my notebook today?" },
  ],
  reminders: [
    { label: "What is due?", text: "What is due?" },
    { label: "Remind me to…", text: "Remind me to " },
  ],
};

//: Which tab the palette is floating over. `switchTab` keeps this in
//: `localStorage` (it is also how the app restores the last tab on a reload),
//: and Documents is its own surface inside the Library tab, so it is asked
//: for separately: a starter offering to summarise "the document I have open"
//: is only sensible where a document actually is open.
function agentCurrentTab() {
  if (!$("tab-documents")?.classList.contains("hidden")) return "documents";
  const tab = (() => {
    try {
      return prefs.get("activeTab", null);
    } catch {
      return null;
    }
  })();
  return AGENT_TAB_STARTERS[tab] ? tab : "notes";
}

//: **What "the open note" means** (decision 9's "Use the open note" toggle,
//: which scopes a run to the entry on screen). In order: the document open in
//: the editor while the Library's document pane is showing, then the note
//: being edited, then the last note opened in this session. The palette floats
//: over every tab, so "on screen" has to be answered from what the app knows
//: rather than from what happens to be scrolled into view.
function agentOpenSubject() {
  //: `getElementById`, not `$`: `$` builds the surface holding an id it cannot find, and a chat
  //: send asking whether the board view showed built it every time (51 ms of the Enter at 4x).
  //: A page never built is not on screen.
  const shown = (id) => {
    const el = document.getElementById(id);
    return Boolean(el) && !el.classList.contains("hidden");
  };
  const showing = (name) => shown(`tab-${name}`);
  if (showing("documents") && typeof currentDoc !== "undefined" && currentDoc?.id) {
    return { kind: "document", id: currentDoc.id, label: currentDoc.title || "this document" };
  }
  //: **A board is not a note, and saying so was the whole report** (INBOX
  //: 189, the owner: "I think the test note the popup agent is referring to
  //: is the mind map I just made called test"). A board and a mind map are
  //: `Entry` rows like everything else here, so the last thing opened can be
  //: one of them, and this called it a note: the toggle offered "Use test",
  //: the run sent it as `note_ids`, and the model was handed a note whose
  //: whole content is `# test`. `mapBoardById` is the one place that knows
  //: which entry ids are boards, and a board row carries its own `type`, so a
  //: map is named a map and a board a board.
  const asBoard = (id) => {
    const board = mapBoardById(id);
    if (!board) return null;
    const kind = (board.type || "map") === "map" ? "map" : "board";
    return { kind, id, label: board.title || `${kind} ${id}` };
  };
  //: The canvas first: a board open in front of you is more "the thing on
  //: screen" than whichever note was last opened before you came here.
  const openBoardId = typeof window !== "undefined" ? window.currentBoardId : null;
  if (openBoardId && shown("library-view-whiteboard") && showing("library")) {
    return asBoard(openBoardId) || { kind: "board", id: openBoardId, label: `board ${openBoardId}` };
  }
  const noteId = appState.get("note") || lastOpenedEntryId;
  if (!noteId) return null;
  const board = asBoard(noteId);
  if (board) return board;
  const entry = (typeof allEntries !== "undefined" ? allEntries : []).find(
    (row) => row.id === noteId
  );
  return { kind: "note", id: noteId, label: entry ? noteLabel(entry, 40) : `note ${noteId}` };
}

const cmdPaletteOverlay = $("command-palette-overlay");
//: The card is a surface template: these two are set when it is built (`toggleAgentPalette`).
let cmdPaletteInput = null;
let cmdPaletteResults = null;
onSurface("palette", () => {
  cmdPaletteInput = $("command-palette-input");
  cmdPaletteResults = $("command-palette-results");
});
//: **One composer queue for Chat, the popup agent and the Guide** (CHAT_PLAN
//: B3): a send made while that surface's reply runs waits by its box, with
//: Edit and Remove (reply-kit.js, `composerQueue.paint`), and the next one
//: goes as the reply ends. Defined here, not in chat.js, because this file is
//: not one of the boot scripts whose gzip total is capped; chat.js's
//: `chatQueue` is a spec until this line makes it a queue, and nothing reads
//: it before then. `composerQueue(name)` returns a surface's queue.
function composerQueue(name, spec) {
  const all = (composerQueue.all ||= {});
  if (!spec) return all[name];
  const q = (all[name] = Object.assign(spec, { items: [], held: false }));
  q.show = () => (q.items.length || q.list) && ensureModule("replyKit").then((ok) => ok && composerQueue.paint(q));
  q.take = (text) => q.busy() && (text && q.items.push(text), q.show(), true);
  q.next = () => (!q.held && q.items.length && !q.busy() && q.send(q.items.shift()), q.show());
  return q;
}
composerQueue("chat", chatQueue);
composerQueue("agent", {
  input: () => cmdPaletteInput,
  busy: () => cmdPaletteRun !== null,
  send: (text) => cmdPaletteAsk(text),
  before: () => $("command-palette-attachments"),
});

let cmdPaletteRun = null;

//: **Notes in the command palette** (audit, 2026-10-03: "manage",
//: "categories", "#food" and "move" found nothing). Rows in the editor
//: group's shape (`docPaletteCommands`): a group, a label, a `run`.
//: `paletteMatches` (settings-panes.js) adds them with the typed query and
//: filters them by label like any other row; the per-category and per-tag
//: rows wait for a query so the empty list stays the app's own commands.
//: Each `run` waits a task: the palette runs a row on Enter's keydown, and a
//: sheet that opens and focuses its first row there took that Enter's
//: keypress as a press on it (measured: the Move sheet closed unseen).
const paletteLater = (fn) => () => setTimeout(fn);
