// library-bookmark-page.js: the page of one bookmark (owner, 2026-12-22: "a little barren"): its site drawn, what the page
// said, its facts, the notes, documents and chats that name it, and Open, Read here and Edit. Beside the list from 900px
// (`sidePane`), a sheet of its own below that; one builder for both, and the one form that changes a bookmark. A press on
// a row, or the keyboard on it, chooses it: a hover does not, since the pane holds work. Lazy (`LAZY_MODULES.bookmarkPage`).

(() => {
  const list = $("bookmark-list");
  const section = list?.closest(".beside");
  if (!section) return;
  const { act, part, line } = sidePane;
  //: The bookmark being changed, in the pane or the sheet: `{ id, dirty }`.
  let editing = null;
  let sheet = null;

  const day = (iso) => new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
  const openedWords = (bookmark) => (bookmark.opened_at ? `${relativeTime(bookmark.opened_at)}, ${day(bookmark.opened_at)}` : "Not from here yet");
  const nameOf = (bookmark) => bookmark.title || LinkShelf.siteOf(bookmark.url);

  function el(tag, className, ...children) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    node.append(...children);
    return node;
  }

  //: The site as a cover: the picture its page offered when one is kept, its own icon and its name, on the colour chosen for it.
  function coverOf(bookmark) {
    const mark = el("span", "bookmark-mark");
    LinkShelf.fillMark(mark, bookmark, bookmarkKind(bookmark.url).icon);
    const cover = el("div", "bookmark-cover", mark, el("span", "bookmark-cover-site", LinkShelf.siteOf(bookmark.url)));
    LinkShelf.withLook(cover, LinkShelf.siteLook(bookmark));
    cover.setAttribute("aria-hidden", "true"); // the address under it says the same
    if (bookmark.picture) {
      const picture = el("img", "bookmark-cover-picture");
      picture.src = bookmark.picture;
      picture.alt = "";
      picture.addEventListener("error", () => cover.remove());
      cover.prepend(picture);
    }
    return cover;
  }

  function headOf(bookmark, { titled, edit }) {
    const head = el("div", "file-pane-head");
    if (titled) head.append(el("h3", "", nameOf(bookmark)));
    const address = el("a", "bookmark-page-url", bookmark.url);
    address.href = safeHref(bookmark.url);
    address.target = "_blank";
    address.rel = "noopener noreferrer";
    address.addEventListener("click", () => LinkShelf.opened(bookmark));
    const acts = el("div", "file-pane-acts");
    const open = act("ph:arrow-square-out Open", "Open this link in a new tab", () => LinkShelf.visit(bookmark));
    if (!titled) open.classList.remove("ghost"); // beside the list, "Add bookmark" is the one filled
    acts.append(open);
    if (bookmark.has_text) acts.append(act("ph:book-open Read here", "Read the text kept from this page", (event) => readHere(bookmark, event.currentTarget)));
    acts.append(
      act("ph:pencil-simple Edit", "Change the title, address, folder, tags or note", edit),
      kebabMenu(LinkShelf.menuItems(bookmark, { page: true }), `More for ${nameOf(bookmark)}`),
    );
    head.append(address, acts);
    return head;
  }

  //: The kept text in the place of its first lines; pressed again, the first lines.
  async function readHere(bookmark, button) {
    const holder = button.closest(".bookmark-page").querySelector(".bookmark-page-says");
    const opening = !holder.classList.contains("is-whole");
    if (opening && !holder.querySelector(".bookmark-page-text")) {
      button.disabled = true;
      await LinkShelf.readText(bookmark, holder);
      button.disabled = false;
      if (!holder.querySelector(".bookmark-page-text")) return;
    }
    holder.classList.toggle("is-whole", opening);
    setLabel(button, opening ? "ph:book-open Show less" : "ph:book-open Read here");
    if (opening) holder.scrollIntoView({ block: "nearest" });
  }

  function saysOf(bookmark) {
    const says = part("What it says");
    says.classList.add("bookmark-page-says");
    if (bookmark.excerpt) says.append(line(bookmark.excerpt, "bookmark-page-excerpt"));
    else {
      says.append(
        line(bookmark.has_text ? "Its text is kept: Read here shows it." : "No text is kept from this page."),
        ...(bookmark.has_text ? [] : [act("ph:arrows-clockwise Fetch the page", "Fetch its icon, picture and text (needs the web switched on)", () => LinkShelf.refresh(bookmark, renderBookmarks))]),
      );
    }
    return says;
  }

  //: A folder or a tag narrows the list to it, as its chip above the list does.
  function narrow(label, title, scope) {
    const button = act(label, title, () => {
      Object.assign(bookmarkScope, { group: null, tag: null, dupes: false }, scope);
      sheet?.close();
      renderBookmarkGroupChips();
      filterBookmarks();
    });
    button.className = "linklike";
    return button;
  }

  function factsOf(bookmark) {
    const facts = el("dl", "file-pane-facts");
    const fact = (name, ...value) => {
      const dd = el("dd", "", ...value);
      facts.append(el("dt", "", name), dd);
      return dd;
    };
    const folder = bookmark.group_name;
    fact("Folder", folder ? narrow(folder.split("/").join(" / "), `Show only the bookmarks in ${folder}`, { group: folder }) : "None");
    const tags = (bookmark.tags || []).map((tag) => narrow(`#${tag}`, `Show only the bookmarks tagged ${tag}`, { tag: tag.toLowerCase() }));
    fact("Tags", ...(tags.length ? tags : ["None"]));
    fact("Kind", bookmarkKind(bookmark.url).label);
    fact("Saved", day(bookmark.created_at));
    fact("Last opened", openedWords(bookmark)).dataset.openedFor = bookmark.id;
    return part("Details", facts);
  }

  function namedOf(bookmark) {
    const named = part("In your notebook", line("Looking through your notes…"));
    //: After a rest, so walking a long list down asks for the last one only.
    setTimeout(async () => {
      if (!named.isConnected) return;
      const body = await apiJson(`/bookmarks/${bookmark.id}/named-in`, { silent: true }).catch(() => null);
      await ensureModule("things"); // `referencedBy.row`
      if (!named.isConnected) return;
      named.querySelector("p").remove();
      if (!body) return named.append(line("Your notes could not be looked through just now."));
      if (!body.items.length) return named.append(line("Nothing in your notebook names it."));
      named.append(...body.items.map((item) => referencedBy.row(item, () => sheet?.close())));
    }, 200);
    return named;
  }

  function pageOf(bookmark, { titled = true, edit }) {
    const said = bookmark.note ? line(bookmark.note, "file-pane-text") : null;
    if (said) drawMentions(said);
    const note = said ? [part("Your note", said)] : [];
    //: With no words of the page or yours, its facts lead: a column of its own said one sentence and stood empty under it.
    const words = note.length || bookmark.excerpt;
    const left = words ? [...note, saysOf(bookmark)] : [factsOf(bookmark)];
    const right = words ? [factsOf(bookmark), namedOf(bookmark)] : [namedOf(bookmark), saysOf(bookmark)];
    const body = el("div", "file-pane-body is-split", el("div", "file-pane-words", ...left), el("div", "file-pane-words", ...right));
    //: A cover is the page's picture: without one it was a band saying the address's site a second time.
    const covers = bookmark.picture ? [coverOf(bookmark)] : [];
    return el("div", "bookmark-page", ...covers, headOf(bookmark, { titled, edit }), body);
  }

  // ---- the form -----------------------------------------------------------------------------------------

  //: **One form, every field in sight.** It was two prompts, title then address, and "I still can't edit the link URLs"
  //: was reported five times: what interrupts between two prompts loses the second. It stood in the row until the row
  //: had a page beside it; it is that page's now.
  const FORM_NAMES = { title: "The title", url: "The address", group_name: "The folder", tags: "Tags", note: "The note" };

  function formOf(bookmark, done) {
    const form = el("form", "bookmark-edit-form");
    const base = structuredClone(Object.fromEntries(Object.keys(FORM_NAMES).map((key) => [key, bookmark[key]])));
    const field = (label, value, placeholder, tag = "input") => {
      const input = document.createElement(tag);
      if (tag === "input") input.type = "text";
      else input.rows = 3;
      input.value = value || "";
      input.placeholder = placeholder;
      form.append(el("label", "bookmark-edit-field", el("span", "muted text-xs", label), input));
      return input;
    };
    const title = field("Title", bookmark.title, "Title");
    const url = field("Address", bookmark.url, "https://example.com");
    //: Blank is an answer here: no folder.
    const folder = field("Folder", bookmark.group_name, "Such as Work/Reading");
    folder.setAttribute("list", "bookmark-group-options");
    const tags = field("Tags", (bookmark.tags || []).join(", "), "Separate with commas");
    const note = field("Note", bookmark.note, "Why you saved it", "textarea");
    const save = el("button", "small", "Save");
    save.type = "submit";
    const cancel = el("button", "ghost small", "Cancel");
    cancel.type = "button";
    cancel.addEventListener("click", () => done(false));
    form.append(el("div", "row bookmark-edit-actions", save, cancel));
    form.addEventListener("input", () => (editing.dirty = true));
    form.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || sheet) return;
      event.preventDefault();
      event.stopPropagation();
      leave().then((yes) => yes && done(false));
    });
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const address = url.value.trim();
      if (!address) {
        toast("A bookmark needs an address.", "info");
        url.focus();
        return;
      }
      save.disabled = true;
      const said = tags.value.split(",").map((tag) => tag.trim()).filter(Boolean);
      const mine = { title: title.value.trim(), url: address, group_name: folder.value.trim(), tags: said, note: note.value.trim() };
      let saved;
      try {
        //: Only what this form changed is sent (edit-merge.js): the page's own title may have arrived while it stood open.
        saved = await editMerge.save(`/bookmarks/${bookmark.id}`, "PUT", base, mine, FORM_NAMES, { fetch: true });
        if (!saved) {
          save.disabled = false;
          return;
        }
        const { made, before, after } = saved;
        Object.assign(bookmark, made);
        const turn = (from, to) => () => editMerge.turn(`/bookmarks/${bookmark.id}`, "PUT", from, to).then(renderBookmarks);
        if (Object.keys(after).length) pushUndo("Edited a bookmark", turn(after, before), turn(before, after));
      } catch (error) {
        save.disabled = false;
        toast(error.message || voiceLine("failed", "save that bookmark"), true);
        return;
      }
      done(true);
      renderBookmarks();
      if (saved.after.url) LinkShelf.afterSave();
    });
    setTimeout(() => title.focus(), 0);
    return form;
  }

  //: Typed words are asked about before anything takes their place.
  async function leave() {
    if (!editing?.dirty) return true;
    return confirmDialog("Discard your changes to this bookmark?", { confirmLabel: "Discard", cancelLabel: "Keep editing" });
  }

  // ---- where it is shown --------------------------------------------------------------------------------

  const pane = sidePane({
    after: list.parentElement,
    rows: list,
    id: "bookmark-pane",
    label: "The chosen bookmark",
    wide: "(min-width: 820px)",
    refOf: (bookmark) => String(bookmark.id),
    refAt: (node) => node.closest(".bookmark-row")?.dataset.bookmarkId,
    rowOf: (ref) => list.querySelector(`.bookmark-row[data-bookmark-id="${ref}"]`),
    sig: (b) => [b.title, b.url, b.note, b.group_name, b.tags, b.icon, b.color, b.favicon, b.picture, b.excerpt, b.has_text, b.pinned, b.is_read],
    draw: (bookmark) => [pageOf(bookmark, { edit: () => editInPane(bookmark) })],
    hold: () => editing !== null && !sheet,
  });

  function editInPane(bookmark) {
    pane.show(bookmark);
    editing = { id: bookmark.id, dirty: false };
    const form = formOf(bookmark, () => {
      editing = null;
      pane.show(bookmark, true);
      pane.root.querySelector(".file-pane-acts button")?.focus();
    });
    pane.root.replaceChildren(el("h3", "file-pane-title", "Edit this bookmark"), form);
    pane.root.scrollTop = 0;
  }

  //: Below the width a pane needs, the same page is a sheet.
  function openInSheet(bookmark, edit) {
    sheet?.close();
    openSheet({
      label: nameOf(bookmark),
      name: "bookmark",
      hasWork: () => Boolean(editing?.dirty),
      onClose: () => {
        sheet = null;
        editing = null;
      },
      build: (card, close) => {
        card.classList.add("bookmark-sheet");
        const body = el("div", "bookmark-sheet-body stack");
        body.setAttribute("data-holds-notebook", "");
        const show = (changing) => {
          editing = changing ? { id: bookmark.id, dirty: false } : null;
          body.replaceChildren(changing ? formOf(bookmark, () => show(false)) : pageOf(bookmark, { titled: false, edit: () => show(true) }));
          card.querySelector(".sheet-title").textContent = nameOf(bookmark);
        };
        sheet = { id: bookmark.id, close, again: (fresh) => ((bookmark = fresh), editing || show(false)) };
        show(edit);
        card.append(body);
      },
    });
  }

  async function open(bookmark, { edit = false, focus = false } = {}) {
    if (!pane.isOpen()) return openInSheet(bookmark, edit);
    if (editing) {
      if (!(await leave())) return;
      editing = null;
    }
    pane.show(bookmark, true);
    if (edit) editInPane(bookmark);
    else if (focus) pane.root.querySelector(".file-pane-acts button")?.focus();
  }

  const bookmarkAt = (target) => {
    const row = target.closest?.(".bookmark-row");
    return row && bookmarksCache.find((one) => one.id === Number(row.dataset.bookmarkId));
  };
  //: Where there is no pane (a phone), a tap on the title is the bookmark's page, not the site: the page has Open, and
  //: the row had no other way to its note and facts. Capture, so the link's "opened" is not counted for a tap that did not.
  list.addEventListener("click", (event) => {
    const link = event.target.closest("a.bookmark-title");
    const bookmark = link && !pane.isOpen() && !(event.ctrlKey || event.metaKey || event.shiftKey) && bookmarkAt(link);
    if (!bookmark) return;
    event.preventDefault();
    event.stopPropagation();
    open(bookmark);
  }, true);
  list.addEventListener("click", (event) => {
    if (event.target.closest("a, button, input, .menu-wrap")) return;
    const bookmark = bookmarkAt(event.target);
    if (bookmark) open(bookmark);
  });

  // ---- what could be saved next -------------------------------------------------------------------------

  const OFFERS = {
    base: "/bookmarks",
    heading: "In your notes, not saved here",
    say: ({ url, notes, note }) => ({
      name: url.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, ""),
      title: url,
      where: notes > 1 ? `in “${note.title}” and ${notes - 1} more` : `in “${note.title}”`,
      openTitle: "Open this note",
      open: () => openThing("note", note.id),
      addTitle: `Save ${url} as a bookmark`,
    }),
    async add({ url, title }) {
      const body = { url, title: title || "", group_name: "", tags: [], note: "" };
      //: Add is a Save: its icon, picture and text come with it when the web is switched on.
      const created = await apiJson("/bookmarks", { method: "POST", body: JSON.stringify({ ...body, fetch: true }) });
      LinkShelf.pushAddedUndo(created);
      toast(voiceLine("done", "Bookmark saved"));
      await renderBookmarks();
      LinkShelf.afterSave();
    },
  };

  let offeredFor = null;
  function listed(ordered) {
    pane.drawn(ordered);
    if (sheet) {
      const fresh = bookmarksCache.find((one) => one.id === sheet.id);
      if (fresh) sheet.again(fresh);
      else sheet.close();
    }
    if (offeredFor === bookmarksCache) return;
    offeredFor = bookmarksCache;
    sidePane.offers.draw(section, bookmarksCache.length, OFFERS);
  }

  LinkShelf.page = {
    open,
    listed,
    wasOpened(bookmark) {
      for (const said of document.querySelectorAll(`[data-opened-for="${bookmark.id}"]`)) said.textContent = openedWords(bookmark);
    },
  };
  if (filterBookmarks.listed) listed(filterBookmarks.listed);
})();
