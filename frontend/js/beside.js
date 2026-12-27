// beside.js: a note or a document read beside the page you are on (`openBeside`, L-general-4801 and
// L-ui-modernisation-3104). Lazy (`LAZY_MODULES.beside`). DESIGN.md recipe index, "Something to read beside the page".

(() => {
  //: **One panel, one thing in it.** An answer's source opened the Notes list, and Back returned to the end of the chat
  //: rather than to the answer; two notes could be read together only in two windows. The panel is a modeless sheet
  //: docked to the right (panel-movable.js pushes the page aside and keeps the width it is dragged to), so the page
  //: under it never moves on, and Back, Escape or its X return to the control it was opened from. Below 600 it is the
  //: phone's page. Opening another thing while it is up puts that in the same panel.
  let open = null;

  const KINDS = {
    note: {
      word: "Note", where: "Open in Notes", glyph: "ph:arrow-square-out",
      read: (id) => fullEntry(id),
      title: (note) => note.title || noteNamePlain(note.content, 80) || "Note",
      facts: () => [],
      draw(note, title, body) {
        const list = document.createElement("ul");
        list.className = "entry-list beside-note";
        const li = entryItem(note, { facts: true });
        li.querySelector(".entry-content")?.classList.remove("entry-clamped");
        for (const more of li.querySelectorAll(".entry-more, .row-expand")) more.remove();
        entryItem.dropRepeatedTitle(li, title);
        list.append(li);
        body.append(list);
        //: A name that is the first words is said once, as on the phone's note page (phone-gestures.js).
        const words = li.querySelector(".entry-content")?.textContent.replace(/\s+/g, " ").trim() || "";
        open.card.classList.toggle("is-title-said", words.startsWith(title.slice(0, 40)));
      },
      go: (id, passage) => (passage ? openNoteAtPassage(id, passage) : flashEntry(id)),
    },
    document: {
      word: "Document", where: "Open to edit", glyph: "ph:pencil-simple",
      read: (id) => apiJson(`/documents/${id}`),
      title: (doc) => doc.title || "Untitled",
      facts: (doc) => [doc.updated_at ? `Changed ${relativeTime(doc.updated_at)}` : ""],
      draw(doc, title, body) {
        const type = String(doc.file_type || "").toLowerCase();
        const words = document.createElement("div");
        words.className = "markdown-body beside-document";
        const text = doc.content || "";
        const fence = "`".repeat(Math.max(3, ...(text.match(/`+/g) || []).map((run) => run.length + 1)));
        if (!text.trim()) Object.assign(words, { textContent: "Nothing written in it yet." }).classList.add("muted");
        else renderMarkdown(words, openCitationPeek.prose.includes(type) ? text : `${fence}${type === "mmd" ? "mermaid" : type}\n${text}\n${fence}`);
        lazyScript("/js/notes-list-late.js").then((ok) => ok && wikiLinks.layer(words));
        body.append(words);
      },
      go: (id) => openDocumentFromNote(id),
    },
  };

  //: `from`: the passage to mark, or the pressed card whose answer's marks know it (`markNotePassage`).
  async function openBeside(kind, id, from = "") {
    const what = KINDS[kind];
    const opener = document.activeElement;
    const got = await Promise.all([what.read(id), ensureModule("entryCard"), ensureModule("reveal"), ensureModule("captureAskMore"), ensureModule("wikiPeek"), ensureModule("panelMovable")]).catch(() => null);
    if (!got) return toast(`That ${kind} could not be opened. It may be in the bin.`, "info");
    const fresh = !open;
    if (fresh) openPanel(opener);
    show(what, kind, id, got[0]);
    if (fresh) open.body.focus({ preventScroll: true }); // the arrows read on; the head's buttons are a Shift+Tab away
    if (!from) return;
    //: The words are found once the panel has its width: aimed at while it slid in, they were 600 px further down.
    await Promise.all(open.card.getAnimations().map((move) => move.finished.catch(() => {})));
    if (open?.id === id) markNotePassage(id, from, open.body);
  }

  function openPanel(opener) {
    const panel = (open = {});
    openSheet({
      label: "Beside", name: "beside", variant: "page", modal: false, returnFocus: opener,
      sub: (panel.sub = document.createElement("span")),
      onClose: () => {
        open = null;
        document.documentElement.classList.remove("is-beside");
      },
      build(card, close) {
        panel.card = card;
        panel.close = close;
        card.classList.add("beside-card");
        document.documentElement.classList.add("is-beside"); // a tablet's page moves aside by the sheet: panels are not docked there
        card.dataset.panelHome = "right";
        card.setAttribute("data-holds-notebook", "");
        panel.body = document.createElement("div");
        panel.body.className = "beside-body stack";
        panel.body.tabIndex = 0;
        panel.foot = document.createElement("div");
        panel.foot.className = "beside-foot";
        card.append(panel.body, panel.foot);
      },
    });
  }

  function show(what, kind, id, thing) {
    const { card, body, sub, foot } = open;
    const title = what.title(thing);
    Object.assign(open, { kind, id, row: kind === "note" ? allEntries.find((entry) => entry.id === id) : null });
    const head = card.querySelector(".sheet-title");
    head.textContent = head.title = title;
    card.closest(".sheet-overlay").setAttribute("aria-label", `${title}, beside the page`);
    body.setAttribute("aria-label", title);
    sub.textContent = [what.word, ...what.facts(thing)].filter(Boolean).join(" · ");
    window.panelId?.kit.panelAdopt(card); // its Minimise names what is in it
    body.replaceChildren();
    card.classList.remove("is-title-said");
    what.draw(thing, title, body);
    body.scrollTop = 0;
    foot.replaceChildren(smallButton(`${what.glyph} ${what.where}`, `Leave this page and ${what.where.toLowerCase().replace("notes", "Notes")}`, () => {
      open.close();
      what.go(id);
    }));
    announce(`Showing ${title} beside the page`);
  }

  //: Asked after every draw of the notes (`closeNotePageIfGone`): a note changed while it is read here is drawn again
  //: where it was scrolled to, and one that has left the notebook closes the panel.
  openBeside.sync = async () => {
    if (open?.kind !== "note") return;
    const { id, row, body } = open;
    const now = allEntries.find((entry) => entry.id === id);
    if (now === row) return;
    if (!now) return open.close();
    open.row = now;
    const at = body.scrollTop;
    const note = await fullEntry(id).catch(() => null);
    if (open?.id !== id || !note) return;
    show(KINDS.note, "note", id, note);
    body.scrollTop = at;
  };

  Object.assign(window, { openBeside });
})();
