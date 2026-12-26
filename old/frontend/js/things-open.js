// things-open.js: **the one way to open a thing**, `openThing("goal", 3)`, from any list, chip, link or search result
// (L-general-3325). The kinds, their icons and words are things.js. Lazy (the `things` bundle, a stand-in in
// lazy-entries.js), since only a press reaches it.
(() => {
  const inList = (kind) => (id) => ensureModule("captureAskMore").then(() => flashReminder.one(kind, id));
  const documentAt = (id, item) => {
    switchTab("documents");
    //: A code file opens on the line that matched, a document at the section (`item.line`, from 1; L-documents-2126, L-chat-837), as the Go to line control would.
    return Promise.resolve(openDocument(id)).then(() => item.line && jumpToDocLine(item.line - 1));
  };
  const noteAt = (id, item) => flashEntry(id, item.terms ? { terms: item.terms } : undefined);
  const boardAt = (id) => openWhiteboardBoard(id);
  //: A picture or a file opens its own item, by the table its id is in (`routeHashFor`, L-general-551), which a search hit's
  //: `source` names; with neither, its card in the Library.
  const uploadAt = (kind) => (id, item) => {
    const address = routeHashFor(kind, id, item.source || item.store);
    if (!address) return ensureModule("libraryList").then(() => flashLibraryItem(kind, id));
    return ensureModule("replyKit").then(() => openCitationPeek.openAddress(address));
  };

  //: `(id, item)`: `item` is the caller's row, for what an id alone does not say.
  const OPENERS = {
    note: noteAt,
    document: documentAt,
    board: boardAt,
    map: boardAt,
    //: A Mermaid diagram, a code file and a study set are documents of a type (L-general-177, 178).
    diagram: documentAt,
    code: (id, item) => (item.source === "snippets" ? ensureModule("search").then(() => finderState.kinds.openSnippet({ ...item, id })) : documentAt(id, item)),
    study: documentAt,
    file: uploadAt("file"),
    image: uploadAt("image"),
    sketch: uploadAt("image"),
    recording: (id) => ensureModule("meetings").then(() => openRecordings(id)),
    bookmark: inList("bookmark"),
    reminder: inList("reminder"),
    goal: inList("goal"),
    contact: inList("contact"),
    //: Somebody named, by the name: their contact, else their page, else an offer to make one (mention.js).
    person: (name) => ensureModule("mention").then(() => openMention(name)),
    //: A meeting is a note: its sheet, or with the words a search matched, the note at those words.
    meeting: (id, item) => (item.terms ? noteAt(id, item) : ensureModule("meetings").then(() => openMeetingSheet(id))),
    //: With words to find (`item.terms`) or an Ask turn (`item.source`), the finder's own opener.
    chat: (id, item) => {
      if (item.terms || item.source === "ask_turns") return ensureModule("search").then(() => finderState.kinds.openChat({ ...item, id }));
      switchTab("chat");
      return openConversation(id, item.turn);
    },
    space: (id) => setActiveSpace(id),
    view: (id, item) => ensureModule("search").then(() => finderState.kinds.openView({ ...item, id })),
    template: (id) => openSettingsModal("templates").then(() => openSettingsModal.template(id)),
  };

  //: False for a kind nothing opens, so a caller can say so.
  function openThing(kind, id, item = {}) {
    const open = OPENERS[thingKind.key(kind)];
    if (!open || id == null) return Promise.resolve(false);
    return Promise.resolve(open(id, item));
  }

  // ---- what points at a thing ---------------------------------------------------------------------------
  //: One row for it, which a bookmark's, a contact's and a person's page draw too, and the sheet a goal, a reminder and a
  //: recording open from their menu, `referencedBy("goal", 3, "Run")` (L-general-3332). The server finds them
  //: (`entry/by_address.py`).

  //: Its kind, its day, and done for a ticked reminder, under the name that opens it. `leave` closes the page it is on.
  function row({ kind, id, title, at, done }, leave) {
    const box = document.createElement("div");
    box.className = "inbox-row";
    const open = document.createElement("button");
    open.type = "button";
    open.className = "linklike inbox-row-title";
    const icon = Object.assign(document.createElement("i"), { className: `ph ${thingIcon.glyph(kind)} ph-lead` });
    icon.setAttribute("aria-hidden", "true");
    open.append(icon, title);
    const word = thingKind(kind).one;
    open.title = `Open this ${word}`;
    open.addEventListener("click", () => (leave?.(), openThing(kind, id)));
    const when = document.createElement("span");
    when.className = "muted entity-row-sub";
    when.textContent = [word[0].toUpperCase() + word.slice(1), at && new Date(at).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }), done && "done"].filter(Boolean).join(", ");
    box.append(open, when);
    return box;
  }

  async function referencedBy(kind, id, name) {
    const answer = await apiJson(`/references/${kind}/${id}`).catch(() => null);
    const items = answer?.items || [];
    openSheet({
      label: "Referenced by",
      sub: name,
      name: "referenced-by",
      build: (card, close) => {
        const body = document.createElement("div");
        body.className = "entity-section";
        body.append(...items.map((item) => row(item, close)));
        if (!items.length) {
          const none = document.createElement("p");
          none.className = "muted inbox-empty";
          //: Two answers, as a note's list has them: nothing points at it, and nobody could be asked.
          none.textContent = answer ? `Nothing points at this ${thingKind(kind).one} yet. Link to it from a note with the link button.` : "Couldn't check what points at it.";
          body.append(none);
        }
        card.append(body);
      },
    });
  }
  referencedBy.row = row;

  Object.assign(window, { openThing, referencedBy });
})();
