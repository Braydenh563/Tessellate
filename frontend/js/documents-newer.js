// documents-newer.js: "Since you wrote this", the notes newer than a document that bear on it (ai/newer_notes.py).
// Loaded only when the server has one to show (`renderDocNewer`, documents-links-panels.js). Two places say it: a
// chip on the status line and a section in the Outline tab, beside Linked from, whose row recipe it uses.
(() => {
  // DOC-NEWER-BEGIN
  //: A heading line as the server names it: its words, without the marks around them.
  const headingWords = (line) =>
    line
      .replace(/^ {0,3}#{1,6}[ \t]+/, "")
      .replace(/[ \t#]+$/, "")
      .replace(/\[\[(?:[^[\]|]*\|)?([^[\]]*)\]\]/g, "$1")
      .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
      .replace(/[*_`~]/g, "")
      .replace(/\s+/g, " ")
      .trim()
      .toLowerCase();

  //: Where a quoted line goes: the end of the named heading's section (before the next heading as high or higher),
  //: or the end of the page. Returns the one edit, so the editor's own undo takes it back whole.
  function docNewerInsert(text, section, quote, link, nth = 0) {
    const line = `- ${quote}${link ? ` [[${link}]]` : ""}`;
    const lines = text.split("\n");
    const wanted = (section || "").trim().toLowerCase();
    let fenced = false;
    let level = 0;
    let passed = 0;
    let end = lines.length;
    for (let i = 0; i < lines.length; i++) {
      if (/^\s*(```|~~~)/.test(lines[i])) fenced = !fenced;
      const found = !fenced && /^ {0,3}(#{1,6})[ \t]+\S/.exec(lines[i]);
      if (!found) continue;
      if (level && found[1].length <= level) {
        end = i;
        break;
      }
      if (!level && wanted && headingWords(lines[i]) === wanted && passed++ === nth) level = found[1].length;
    }
    if (!level) end = lines.length;
    while (end > 0 && !lines[end - 1].trim()) end--;
    const before = lines.slice(0, end).join("\n");
    //: A list carries on; anything else gets a blank line first, so the new line is not read into a paragraph.
    const gap = !before ? "" : /^\s*(?:[-*+]|\d{1,3}[.)])[ \t]/.test(lines[end - 1] || "") ? "\n" : "\n\n";
    //: What followed keeps its distance; a heading right under the section needs one.
    const after = lines.slice(end).join("\n");
    const tail = after && !after.startsWith("\n") && after.trim() ? "\n" : "";
    return { at: before.length, insert: gap + line + tail, caret: before.length + gap.length + line.length };
  }

  //: Still offered, in the same words: asked again at the moment of adding.
  const docNewerStill = (note, fresh) => fresh.find((n) => n.id === note.id && n.quote === note.quote && n.link === note.link);
  // DOC-NEWER-END

  const SECTION = "doc-newer-wrap";

  function newerHost(create) {
    const anchor = $("doc-backlinks-wrap");
    if (!anchor?.parentElement) return null;
    let host = anchor.parentElement.querySelector(`.${SECTION}`);
    if (!host && create) {
      host = document.createElement("div");
      host.className = `doc-outline-wrap ${SECTION}`;
      const title = document.createElement("h3");
      title.className = "doc-outline-title";
      const count = document.createElement("span");
      count.className = "doc-outline-count doc-newer-count";
      title.append(document.createTextNode("Since you wrote this "), count);
      const help = document.createElement("p");
      help.className = "muted doc-outline-empty";
      help.textContent = "Newer notes that share this page's words.";
      const list = document.createElement("ul");
      list.className = "doc-outline doc-newer-list";
      list.setAttribute("data-holds-notebook", ""); // Lock empties it (the quotes are note text)
      //: Emptied from outside is the lock: the count goes with the rows.
      new MutationObserver(() => !list.childElementCount && shown.length && docNewerPaint([])).observe(list, { childList: true });
      //: A few at a time: the headings above keep their room, and the rest are one press away.
      const more = smallButton("Show more", "Show the other newer notes", () => {
        opened = true;
        paintList();
      });
      more.classList.add("doc-backlink-action", "doc-newer-more");
      const done = smallButton("ph:check Caught up", "Offer nothing written before now", () => newerSeen());
      done.classList.add("doc-backlink-action", "doc-newer-seen");
      const foot = document.createElement("div");
      foot.className = "doc-backlink-foot";
      foot.append(more, done);
      host.append(title, help, list, foot);
      anchor.insertAdjacentElement("beforebegin", host);
    }
    return host;
  }

  let shown = [];
  let shownFor = null;
  let opened = false;

  //: One row on a phone or a short window: a second would sit below the fold of its own list.
  const firstRows = () => (window.matchMedia("(max-width: 600px), (max-height: 860px)").matches ? 1 : 2);

  function paintList() {
    const host = newerHost(false);
    if (!host) return;
    const rows = opened ? shown : shown.slice(0, firstRows());
    host.querySelector(".doc-newer-list").replaceChildren(...rows.map(newerItem));
    const rest = shown.length - rows.length;
    const more = host.querySelector(".doc-newer-more");
    more.hidden = !rest;
    more.textContent = `Show ${rest} more`;
  }

  function paintCount() {
    const chip = $("doc-newer");
    const n = shown.length;
    if (chip) {
      chip.hidden = !n;
      $("doc-newer-label").textContent = `${n} newer ${n === 1 ? "note" : "notes"}`;
    }
    const host = newerHost(n > 0);
    if (!host) return;
    host.classList.toggle("hidden", !n);
    host.querySelector(".doc-newer-count").textContent = n ? String(n) : "";
  }

  //: Undo and redo read the list again, so the chip says what the server offers now.
  const markAgain = (id, body) =>
    apiJson(`/documents/${id}/newer`, { method: "POST", body: JSON.stringify(body) }).then(() => docNewer.render());

  async function newerSeen() {
    if (shownFor !== currentDoc?.id) return;
    const id = currentDoc?.id;
    if (id == null) return;
    let was;
    try {
      ({ was } = await apiJson(`/documents/${id}/newer`, { method: "POST", body: JSON.stringify({ seen: true }) }));
    } catch (error) {
      return toast(error.message, true);
    }
    if (currentDoc?.id === id) docNewerPaint([]);
    offerUndo("Caught up", "Caught up.", () => markAgain(id, { at: was }), () => markAgain(id, { seen: true }));
  }

  async function newerSkip(note) {
    if (shownFor !== currentDoc?.id) return;
    const id = currentDoc?.id;
    if (id == null) return;
    try {
      await apiJson(`/documents/${id}/newer`, { method: "POST", body: JSON.stringify({ skip: [note.id] }) });
    } catch (error) {
      return toast(error.message, true);
    }
    if (currentDoc?.id === id) docNewerPaint(shown.filter((n) => n.id !== note.id));
    offerUndo("Not about this", "Not offered again.", () => markAgain(id, { unskip: [note.id] }), () => markAgain(id, { skip: [note.id] }));
  }

  //: **The rows are what was offered then.** A note since made private, binned or rewritten must not reach the page.
  let adding = false;
  let addedTo = null;
  async function newerAdd(note) {
    if (shownFor !== currentDoc?.id) return;
    if (adding) return;
    const id = currentDoc?.id;
    if (id == null) return;
    adding = true;
    try {
      const { notes } = await apiJson(`/documents/${id}/newer`);
      if (currentDoc?.id !== id) return;
      const now = docNewerStill(note, notes);
      if (!now) {
        docNewerPaint(notes);
        return toast("That note has changed, so nothing was added.");
      }
      if (docView === "rendered") setDocView("live");
      const surface = docSurface();
      if (!surface) return;
      const edit = docNewerInsert(surface.text, now.section, now.quote, now.link, now.nth);
      docReplaceRange(surface, edit.at, edit.at, edit.insert);
      addedTo = id;
      markDocDirty();
      surface.focus();
      surface.setSelectionRange(edit.caret, edit.caret);
      toast(now.section ? `Added under ${now.section}` : "Added at the end");
      docNewerPaint(notes.filter((n) => n.id !== note.id));
    } catch (error) {
      toast(error.message, true);
    } finally {
      adding = false;
    }
  }

  function newerItem(note) {
    const item = document.createElement("li");
    item.className = "doc-backlink";
    const open = document.createElement("button");
    open.type = "button";
    open.className = "outline-link doc-backlink-title";
    setLabel(open, `ph:note ${note.title}`);
    open.title = "Show this note";
    open.addEventListener("click", () => {
      switchTab("notes");
      showNotesSection("browse"); // focusing inside a hidden section does nothing
      flashEntry(note.id);
    });
    const quote = document.createElement("p");
    quote.className = "doc-backlink-context";
    quote.textContent = note.quote;
    const why = document.createElement("p");
    why.className = "doc-backlink-context";
    why.textContent = [relativeTime(note.made), note.section && `under ${note.section}`].filter(Boolean).join(", ");
    why.title = `Shares ${note.shared.join(", ")}`;
    const foot = document.createElement("div");
    foot.className = "doc-backlink-foot";
    const add = smallButton("Add to page", note.section ? `Quote it under ${note.section}` : "Quote it at the end of the page", () => newerAdd(note));
    const skip = smallButton("Not about this", "Do not offer this note for this page again", () => newerSkip(note));
    add.classList.add("doc-backlink-action");
    skip.classList.add("doc-backlink-action");
    foot.append(add, skip);
    //: Each row's buttons say which note they act on; a one-line note is its title, so it is not said twice.
    for (const button of [add, skip]) button.setAttribute("aria-label", `${button.textContent}: ${note.title}`);
    const bare = (words) => words.replace(/[\s.…]+$/, "").toLowerCase();
    item.append(open, ...(bare(note.title).includes(bare(note.quote)) ? [] : [quote]), why, foot);
    return item;
  }

  function docNewerPaint(notes) {
    if (shownFor !== currentDoc?.id) opened = false;
    shownFor = currentDoc?.id;
    shown = notes;
    paintCount();
    paintList();
  }

  //: The chip's press: the Outline tab, with the sidebar opened if it is shut (as a comment's pin does).
  function docNewerShow() {
    showDocSidebarSection("outline");
    const aside = $("doc-sidebar");
    const shut = aside?.dataset.deskCollapsed === undefined ? aside?.classList.contains("sidebar-collapsed") : !aside.classList.contains("sidebar-sheet-open");
    if (shut) aside.querySelector(".sidebar-collapse-toggle")?.click();
    const host = newerHost(false);
    if (!host) return;
    //: The panel's own scrollTop, never `scrollIntoView` (the recipe index's rule for a list that says where you are).
    keepOutlineRowInView(host);
    host.querySelector(".doc-newer-list button")?.focus({ preventScroll: true });
  }

  //: The last page's rows go before the next page's answer arrives.
  function docNewerForget() {
    if (shown.length && shownFor !== currentDoc?.id) docNewerPaint([]);
  }

  //: An undo of Add to page is told by the next save; a note changed on another tab or window, on coming back.
  document.addEventListener("doc-saved", () => addedTo !== null && addedTo === currentDoc?.id && docNewer.render());
  document.addEventListener("visibilitychange", () => !document.hidden && shown.length && docNewer.render());
  let away = false;
  new IntersectionObserver(([entry]) => {
    if (entry.isIntersecting && away) docNewer.render();
    away = !entry.isIntersecting;
  }).observe($("tab-documents"));

  Object.assign(docNewer, { forget: docNewerForget, paint: docNewerPaint, show: docNewerShow });
})();
