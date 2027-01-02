// blend-doc.js: a document, for the blended design (blend.js calls it the first time Documents is shown).
//
// **A document is a page.** Its name is the first thing on it, in the hand it is written in, and scrolls away with the
// words; over it one line says whether you are writing or reading and how much there is. The grey column at the side is
// the document's own parts, one press from every other document. All that is done to a page now and then is in one "…".
// Every control is the app's own, moved here or pressed from here.
(() => {
  const tab = $("tab-documents");
  const main = tab.querySelector(".doc-main");
  const dock = main.querySelector(".doc-dock");
  const side = $("doc-sidebar");
  const panes = $("doc-panes");
  const page = $("doc-preview");
  const title = $("doc-title");
  const seg = $("doc-view-seg");
  const back = $("doc-back");
  const status = $("doc-statusbar");
  const there = (node) => (node && getComputedStyle(node).display !== "none" && !node.hidden && !node.classList.contains("hidden") ? node : null);
  const writes = () => docFileType().previewable && !tab.classList.contains("doc-is-code");

  // --- the line over the page ----------------------------------------------------------------------------------------------
  //: Writing or reading, then what is true of the words: how many, and when they were kept. The rest of the old foot is here
  //: only while it has something to say.
  seg.querySelector('[data-doc-view="live"]').lastChild.textContent = " Write";
  const line = blend.el("div", "blend-doc-line");
  const counts = $("doc-counts");
  const stamp = $("doc-saved");
  const saved = stamp.parentElement;
  counts.after(saved);
  line.append(seg.closest(".doc-view-cluster"), status);
  main.prepend(line);
  //: A phone has no room for what is always so: there the line is only for what is not, a page still to be kept above all.
  const keep = () => saved.classList.toggle("is-kept", /^(saved)?$/i.test(stamp.textContent.trim()));
  blend.watch(stamp, { childList: true, characterData: true, subtree: true }, keep);
  keep();
  const parts = blend.button("caret-down", "", () => blend.menu(parts, outlined, "", "Parts of this page"), "ghost blend-doc-parts");
  parts.setAttribute("aria-haspopup", "menu");
  //: Without a column at the side, the parts are a menu.
  const outlined = (put) => {
    for (const { level, text, line: at } of docOutlineState.headings) put("", text, { click: () => jumpToDocLine(at), level });
  };

  // --- the name ------------------------------------------------------------------------------------------------------------
  //: The app's own field stays the one that is kept and read; this is the same words at the head of the page, as many lines as
  //: they need. Each writes the other.
  const name = Object.assign(document.createElement("textarea"), { className: "blend-doc-name", rows: 1, maxLength: title.maxLength, placeholder: "Untitled", ariaLabel: title.ariaLabel, spellcheck: false });
  name.dataset.autocorrect = "";
  const kept = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value");
  const fit = () => resizeNextFrame({ write: () => ((name.style.height = "auto"), (name.style.height = `${name.scrollHeight}px`)) });
  const named = side.appendChild(blend.button("file-text", "", () => top(), "ghost blend-doc-named"));
  const mirror = () => {
    const now = kept.get.call(title);
    if (name.value !== now) name.value = now;
    name.disabled = title.disabled;
    named.querySelector("span").textContent = now.trim() || "Untitled";
    fit();
    said();
  };
  Object.defineProperty(title, "value", {
    configurable: true,
    get: () => kept.get.call(title),
    set: (words) => (kept.set.call(title, words), mirror()),
  });
  title.focus = (how) => (head.classList.remove("is-said"), name.focus(how));
  title.select = () => name.select();
  title.addEventListener("input", mirror);
  for (const type of ["input", "change", "focus", "blur"]) name.addEventListener(type, () => {
    const words = name.value.replace(/\s*\n\s*/g, " ");
    if (kept.get.call(title) !== words) kept.set.call(title, words);
    title.dispatchEvent(new Event(type, { bubbles: type === "input" || type === "change" }));
    if (type === "blur") said();
  });
  name.addEventListener("keydown", (e) => {
    if (e.isComposing || !["Enter", "ArrowDown", "Escape"].includes(e.key)) return;
    if (e.key === "ArrowDown" && name.selectionEnd < name.value.length) return;
    title.setSelectionRange(name.selectionStart, name.selectionEnd);
    e.preventDefault();
    title.dispatchEvent(new KeyboardEvent("keydown", { key: e.key === "Escape" ? "Enter" : e.key, bubbles: true, cancelable: true }));
  });

  // --- the head, which goes with the words ----------------------------------------------------------------------------------
  const up = blend.el("div", "blend-doc-up", back);
  const column = matchMedia("(min-width: 1100px)");
  const more = blend.button("dots-three", "", () => blend.menu(more, rows, "", "This page"), "icon-only ghost blend-doc-more");
  more.ariaLabel = more.title = "More for this page";
  more.setAttribute("aria-haspopup", "menu");
  more.lastChild.remove();
  const head = blend.el("div", "blend-doc-head", name);
  //: What moves with the page is what scrolls it: the editor, or the finished page. Two panes side by side, a table and a
  //: drawing have no one scroller, so there it stands still above them.
  const rides = () => {
    if (!writes() || panes.classList.contains("split") || there(tab.querySelector(".doc-props")) || tab.classList.contains("doc-is-diagram")) return null;
    return docView === "rendered" ? page : docCmView?.scrollDOM?.isConnected ? docCmView.scrollDOM : null;
  };
  let on = null;
  //: A name takes as many lines as its width gives it, so it is measured again whenever the width is another.
  let across = 0;
  //: An empty page's own words were placed when the editor last measured itself, which this does not ask of it: they move along.
  const room = (host, h) => {
    host.style.paddingTop = `${h}px`;
    const words = host.querySelector(".cm-layer > .cm-placeholder");
    if (words) words.style.top = host.style.paddingTop;
  };
  const tall = { read: () => [head.offsetHeight, name.clientWidth], write: ([h, w]) => (on && room(on, h), w && w !== across && ((across = w), fit()), placed()) };
  const seat = () => {
    const host = rides();
    if (on && on !== host) on.style.paddingTop = "";
    on = host;
    head.classList.toggle("is-riding", Boolean(host));
    if (host ? head.parentElement !== host : head.parentElement !== main) host ? host.prepend(head) : panes.before(head);
    if (host) room(host, head.offsetHeight);
    const filed = main.querySelector(".doc-filed");
    if (filed && filed.parentElement !== head) head.append(filed);
    const run = $("doc-run-split");
    if (run && run.parentElement !== line) line.prepend(run);
    //: A file of code says where the caret is, what is wrong and how it is set out along its foot, as every editor does.
    const where = tab.classList.contains("doc-is-code") ? main : column.matches ? line : head;
    if (status.parentElement !== where) where === line ? parts.before(status) : where.append(status);
    fit();
    said();
    gone();
    placed();
  };
  //: The finished page is made afresh as it is read; the head stays at the top of it.
  const clear = page.replaceChildren.bind(page);
  page.replaceChildren = (...nodes) => (head.parentElement === page ? clear(head, ...nodes) : clear(...nodes));
  //: **The name is said once.** A page that opens with its own name as a heading is not given it twice.
  const said = () => {
    const first = /^(?:---\n[\s\S]*?\n---\n)?\s*#\s+(.+)/.exec(docText().slice(0, 4000))?.[1].replace(/[*_`]/g, "").trim();
    const twice = Boolean((on || panes.classList.contains("split")) && first && first === title.value.trim() && document.activeElement !== name);
    if (head.classList.contains("is-said") !== twice) head.classList.toggle("is-said", twice);
    const same = Boolean(first && first === title.value.trim());
    if (side.classList.contains("is-said") !== same) side.classList.toggle("is-said", same), count();
  };
  //: Once the name has gone under the line, its "…" stands on the line.
  const gone = () => {
    if (!blend.two.matches) return;
    const away = on && on.scrollTop > 48;
    const host = away ? line : head;
    if (more.parentElement === host) return;
    const held = document.activeElement === more;
    host.append(more);
    if (held) more.focus({ preventScroll: true });
  };
  main.addEventListener("scroll", (e) => e.target === on && (gone(), follow()), { capture: true, passive: true });
  const top = () => (on || docSurface()).scrollTo?.({ top: 0, behavior: document.documentElement.dataset.motion === "reduced" ? "auto" : "smooth" });

  // --- everything done now and then ------------------------------------------------------------------------------------------
  const menu = $("doc-dock-menu");
  const rowOf = (key) => $(key)?.closest("#doc-dock-menu, .submenu, .doc-actions, .doc-statusbar") ? $(key) : null;
  const words = (node) => (node.querySelector(".ph-text") || node).textContent.replace(/\s+/g, " ").trim();
  const glyph = (node) => /\bph-(?!lead|text\b)[\w-]+/.exec([...node.querySelectorAll("i")].map((i) => i.className).join(" "))?.[0] || "ph-dot-outline";
  //: One of the app's own rows, with its words, its picture and whether it is on. A row in a closed list has no box, so it is
  //: asked whether it is there at all.
  const app = (put, key, word, extra = {}) => {
    const at = $(key);
    const node = at?.closest("label") || at;
    if (!at || !there(node) || (at !== node && !there(node))) return;
    const box = node.querySelector("input");
    const pressed = node.getAttribute("aria-pressed") ?? node.getAttribute("aria-checked");
    used.add(node);
    put(`ph ph-${glyph(node).slice(3)}`, word || words(node), { click: () => (box || node).click(), on: box ? box.checked : pressed === null ? undefined : pressed === "true", disabled: node.disabled || box?.disabled, ...extra });
  };
  const used = new Set();
  const under = (put, icon, word, fill) => put(`ph ph-${icon}`, word, { more: true, click: () => setTimeout(() => blend.menu(more, fill, "", word)) });
  const looks = (put, rule) => {
    for (const key of ["doc-width-menu", "doc-page-view-menu", "doc-text-size", "doc-line-spacing", "doc-serif"]) app(put, key);
    rule();
    for (const key of ["doc-line-numbers", "doc-code-wrap", "doc-whitespace", "doc-minimap", "doc-format-toggle", "doc-toolbar-mode"]) app(put, key);
  };
  const habits = (put, rule) => {
    app(put, "doc-word-goal", "Word goal", { on: undefined });
    for (const key of ["doc-dim-others", "doc-typewriter", "doc-margin-reader"]) app(put, key);
    rule();
    for (const key of ["doc-autocorrect", "doc-autocorrect-here", "doc-complete", "doc-vim", "doc-paste-special"]) app(put, key);
  };
  const views = (put, rule) => {
    for (const row of document.querySelectorAll("#doc-view-menu [data-doc-view]")) put(`ph ${glyph(row)}`, words(row), { on: row.dataset.docView === docView, click: () => row.click() });
    const kinds = $("doc-type-slot").querySelector("select");
    if (!kinds) return;
    rule();
    under(put, "file", `Kind of file: ${kinds.selectedOptions[0]?.textContent.trim() || "text"}`, (each) => {
      for (const kind of kinds.options) each("", kind.textContent.trim(), { on: kind.selected, disabled: kind.disabled, click: () => ((kinds.value = kind.value), kinds.dispatchEvent(new Event("change", { bubbles: true }))) });
    });
  };
  const refer = (put, rule) => {
    let group = "";
    for (const row of docRefs.commands) {
      if (group && row.group !== group) rule();
      group = row.group;
      put(row.icon.replace(/^ph:(\S+).*/, "ph ph-$1"), row.label, { click: () => docRefs.run(row.id) });
    }
  };
  const takes = (put) => {
    for (const key of ["doc-export-pdf", "doc-export-word", "doc-export-md", "doc-export-txt", "doc-export-zip", "doc-export-slides"]) app(put, key);
    //: A drawing has more ways out than a page, and the app's own list of them is the whole one.
    const drawn = $("doc-diagram-export");
    if (drawn && !drawn.classList.contains("hidden")) for (const row of drawn.querySelectorAll(".menu-item")) put(`ph ${glyph(row)}`, words(row), { click: () => row.click() });
    else for (const key of ["doc-export-svg", "doc-export-picture", "doc-copy-picture"]) app(put, key);
  };
  const tools = (put, rule) => {
    for (const key of ["doc-styles-row", "doc-read-aloud", "doc-extract", "doc-map-headings", "doc-replace-everywhere"]) app(put, key);
    rule();
    app(put, "doc-ai-model");
    rest(put);
  };
  const files = (put, rule) => {
    app(put, "doc-filed-menu");
    app(put, "doc-connections");
    app(put, "doc-attach-bookmark");
    rule();
    for (const row of listed("Organise")) one(put, row);
  };
  //: The rows of one of the app's own folded lists, by its name.
  const listed = (word) => {
    const group = syncDocMenu().find((g) => words(g.firstElementChild).startsWith(word));
    return group ? [...group.querySelectorAll(".doc-dock-menu-item")].filter((row) => !["doc-filed-menu", "doc-connections"].includes(row.id)) : [];
  };
  const syncDocMenu = () => [...menu.querySelectorAll(".menu-group")];
  const one = (put, row) => there(row) && (used.add(row), put(`ph ${glyph(row)}`, words(row), { click: () => row.click(), disabled: row.disabled }));
  //: **Nothing is lost.** A row the app's own list gains later, which nothing here has named, still has its place.
  const rest = (put) => {
    for (const row of menu.querySelectorAll(".doc-dock-menu-item:not(.doc-phone-only, [data-click-proxy])")) if (!used.has(row) && !homes.has(row.id) && !row.closest(".menu-group")) one(put, row);
  };
  const homes = new Set(["doc-history", "doc-copy-link", "doc-delete", "doc-suggest-row", "doc-suggest-next", "doc-suggest-accept-all", "doc-suggest-reject-all"]);
  const changes = (put) => {
    const chip = $("doc-prose");
    if (there(chip)) put("ph ph-eyeglasses", "Writing check", { click: () => chip.click(), key: chip.textContent.match(/\d+/)?.[0] });
    const mode = $("doc-suggest-mode");
    if (there($("doc-suggest-row"))) put("ph ph-pencil-simple-line", "Suggest changes", { click: () => mode.click(), on: mode.checked });
    for (const key of ["doc-suggest-next", "doc-suggest-accept-all", "doc-suggest-reject-all"]) app(put, key);
  };
  const helps = (put) => {
    put("ph ph-question", "How this page works", { click: () => dock.querySelector(".graph-help-toggle").click() });
    put("ph ph-list-bullets", "What its parts and links show", { click: () => side.querySelector('[aria-controls="doc-outline-help"]').click() });
    put("ph ph-folder", "Where documents are kept", { click: () => $("doc-storage-toggle").click() });
  };
  //: Without a line to say them on, the words and when they were kept are the menu's first row; it opens the statistics.
  const facts = (put) => {
    put("ph ph-text-aa", counts.querySelector(".doc-count-words")?.textContent || words(counts), { click: () => counts.click(), key: [stamp.textContent.trim(), stamp.dataset.at].filter(Boolean).join(" ").toLowerCase() });
    if (!tab.classList.contains("doc-is-code")) return;
    for (const chip of status.querySelectorAll("button.doc-statusbar-item")) if (there(chip) && chip.id !== "doc-prose") put(glyph(chip) === "ph-dot-outline" ? "ph ph-text-indent" : `ph ${glyph(chip)}`, words(chip), { click: () => setTimeout(() => chip.click()) });
  };
  const rows = (put, rule) => {
    renderDocSuggestState();
    renderDocReadAloudState();
    const code = tab.classList.contains("doc-is-code");
    if (!blend.wide.matches) facts(put);
    if (!blend.two.matches) {
      const opener = document.querySelector('.phone-sidebar-opener[aria-controls="doc-sidebar"]');
      const open = (section) => ({ click: () => (showDocSidebarSection(section), opener.click()) });
      if (opener) put("ph ph-files", "Other documents", open("list")), put("ph ph-chat-text", "Comments and links", open("outline"));
      rule();
    }
    put("ph ph-magnifying-glass", "Find and replace", { click: () => $("doc-find-toggle").click(), key: matchMedia("(hover: hover)").matches ? chordLabel(shortcuts.find.keys) : "" });
    if (blend.wide.matches) put("ph ph-corners-out", "Focus", { click: () => $("doc-focus-toggle").click(), key: "F11" });
    under(put, "layout", "Page and text", looks);
    under(put, "pencil-simple", "While you write", habits);
    if (there(seg) || !code) under(put, "eye", "Editing view", views);
    rule();
    if (writes()) {
      if (window.docRefs?.commands) under(put, "books", "References", refer);
      app(put, "doc-ai", "Improve the page");
      const all = [];
      changes((...row) => all.push(row));
      all.length > 1 ? under(put, "pencil-simple-line", "Changes and checks", changes) : changes(put);
    }
    for (const key of ["doc-code-format", "doc-code-assist-open"]) app(put, key);
    app(put, "doc-csv-grid", "Show as a table");
    app(put, "doc-code-snippets-open", code ? "Snippets" : "Sections to add");
    under(put, "text-t", "Text tools", tools);
    rule();
    app(put, "doc-history", "Versions");
    app(put, "doc-copy-link", "Copy link");
    under(put, "folder-open", "Organise", files);
    under(put, "download-simple", "Print or export", takes);
    under(put, "question", "Help", helps);
    rule();
    app(put, "doc-delete", "Move to the bin", { danger: true });
  };

  // --- the column at the side ---------------------------------------------------------------------------------------------
  //: Two depths of one list: every document, and inside the open one its parts. The way out of each is at its head.
  const out = blend.button("caret-left", "", () => {
    if (blend.two.matches && side.dataset.at === "list") return $("doc-browse-all")?.click();
    if (back.dataset.from) return back.click();
    blend.two.matches ? showDocSidebarSection("list") : $("doc-browse-all").click();
  }, "ghost blend-doc-out");
  side.prepend(out, named);
  $("doc-sidebar-outline").after($("doc-tabs-row"));
  const deep = () => {
    side.dataset.at = there($("doc-sidebar-outline")) ? "outline" : "list";
    out.querySelector("span").textContent = blend.two.matches && side.dataset.at === "list" ? "Library" : back.querySelector(".doc-back-label").textContent || "Documents";
  };
  blend.watch($("doc-sidebar-outline"), { attributes: true, attributeFilter: ["class", "hidden"] }, deep);
  //: A document chosen from the list opens on its parts.
  $("doc-list").addEventListener("click", (e) => blend.two.matches && e.target.closest(".doc-item-button") && setTimeout(() => showDocSidebarSection("outline"), 200));
  //: The strip of open documents is a column here, so its arrows go down it as well as along.
  $("doc-tabs").addEventListener("keydown", (e) => {
    const key = { ArrowDown: "ArrowRight", ArrowUp: "ArrowLeft" }[e.key];
    if (key) e.preventDefault(), e.target.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
  });
  const count = () => {
    //: The parts stand in from the shallowest there is, not from a level nobody used; a page whose first heading is its name
    //: has had that row said already, unless it is folded over the rest.
    const rows = [...$("doc-outline").children];
    const named = side.classList.contains("is-said") && !rows[0]?.querySelector(".ph-caret-right");
    const deep = docOutlineState.headings.slice(named ? 1 : 0).map((h) => h.level);
    const least = Math.min(...deep);
    const n = deep.length;
    parts.hidden = !n || blend.two.matches;
    rows.forEach((row, i) => {
      const level = Number(/outline-h(\d)/.exec(row.className)?.[1] || least);
      row.classList.toggle("is-name", named && !i);
      row.style.marginLeft = level > least ? `${(level - least) * 0.875}rem` : "";
    });
    parts.querySelector("span").textContent = nounCount(n, "part").replace(/^\d+/, (d) => ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"][d] || d);
  };

  // --- beside the words ----------------------------------------------------------------------------------------------------
  //: Where the words stand: from the one edge they all start at, as wide as a line is kept.
  const measured = () => {
    const at = (docView === "rendered" ? page : docCmView?.contentDOM || page).getBoundingClientRect();
    if (docView !== "rendered") return { left: at.left, right: at.right, width: at.width, stands: true };
    const pad = getComputedStyle(page);
    const left = at.left + parseFloat(pad.paddingLeft);
    const right = at.left + page.clientWidth - parseFloat(pad.paddingRight);
    return { left, right, width: right - left, stands: true };
  };
  //: **A remark stands level with what it is about** wherever there is room for one beside the page; where there is none it is
  //: a list under the parts. The list is the app's own, moved.
  const remarks = $("doc-comments-wrap");
  const below = remarks.nextElementSibling;
  const aside = blend.el("div", "blend-doc-aside");
  const least = 208;
  const heights = (items) => {
    const base = panes.getBoundingClientRect().top;
    if (docView === "rendered") {
      const marks = [...page.querySelectorAll("mark")];
      const lines = [...page.querySelectorAll("[data-src-line]")];
      const text = docText();
      const lead = page.querySelector(".doc-preview-title") ? 1 : 0;
      return items.map((item) => {
        const about = item.querySelector(".doc-comment-context").textContent.trim();
        const i = marks.findIndex((mark) => mark.textContent.trim() === about);
        const row = text.slice(0, +item.dataset.at).split("\n").length + lead;
        const near = i >= 0 ? marks.splice(i, 1)[0] : lines.findLast((one) => +one.dataset.srcLine <= row) || page;
        return near.getBoundingClientRect().top - base + page.scrollTop;
      });
    }
    const view = docCmView;
    const from = view.documentTop - base + view.scrollDOM.scrollTop;
    return items.map((item) => {
      const at = Math.min(+item.dataset.at, view.state.doc.length);
      const seen = view.coordsAtPos(at);
      return seen ? seen.top - base + view.scrollDOM.scrollTop : from + view.lineBlockAt(at).top;
    });
  };
  const follow = () => on && aside.isConnected && (remarks.style.transform = `translateY(${-on.scrollTop}px)`);
  const place = () => {
    const room = on && !tab.classList.contains("doc-is-code") ? panes.getBoundingClientRect().right - measured().right - 72 : 0;
    const beside = column.matches && room >= least && !remarks.classList.contains("hidden");
    if (!beside) {
      if (aside.isConnected) below.before(remarks), aside.remove(), (remarks.style.transform = "");
      for (const item of remarks.querySelectorAll("li[data-at]")) item.style.top = "";
      return;
    }
    if (!aside.isConnected) aside.append(remarks), panes.append(aside);
    aside.style.left = `${Math.round(measured().right - panes.getBoundingClientRect().left + 56)}px`;
    aside.style.width = `${Math.round(Math.min(room, 304))}px`;
    const items = [...$("doc-comments").children];
    const wanted = heights(items);
    const tops = [];
    let free = 0;
    //: One under another where two are about the same line, each as near its own words as the one above it leaves.
    //: What an earlier note says (margin-reader.js) stands here too, and the remarks go round it.
    const note = panes.querySelector(".doc-margin.is-beside:not(.hidden)")?.getBoundingClientRect();
    const held = note && { top: note.top - panes.getBoundingClientRect().top + on.scrollTop, height: note.height };
    items.forEach((item, i) => {
      tops[i] = Math.max(free, wanted[i]);
      if (held && tops[i] < held.top + held.height + 8 && tops[i] + item.offsetHeight + 8 > held.top) tops[i] = held.top + held.height + 8;
      free = tops[i] + item.offsetHeight + 8;
    });
    items.forEach((item, i) => (item.style.top = `${Math.round(tops[i])}px`));
    const shelf = $("doc-comments-resolved-toggle");
    shelf.style.top = `${Math.round(free)}px`;
    $("doc-comments-resolved").style.top = `${Math.round(free + shelf.offsetHeight)}px`;
    follow();
  };
  const placed = () => afterFrames(place, 1);

  // --- each width, each page ------------------------------------------------------------------------------------------------
  const lay = () => {
    const two = blend.two.matches;
    head.prepend(up);
    //: Without the column, the way back and the "…" stand on the app's own head, and the words that choose the view go with the
    //: name. How much there is and when it was kept follow the name wherever the line has no room for them (`seat`).
    two ? main.prepend(line) : head.append(line);
    if (two) side.prepend(out);
    else document.querySelector(".blend-title").after(out, more);
    line.append(parts);
    blend.wide.matches ? counts.after(saved) : more.before(saved);
    if (two && !side.dataset.at) showDocSidebarSection("outline");
    deep();
    count();
    seat();
  };
  //: **The one box adds to the page you have open**, at its end, so a thought needs no scroll to the foot first.
  const offer = () => void (blend.one.here.documents = docIsCodeFile() ? null : ["Add to the end of this page", (text) => {
    if (docView === "rendered") setDocView("live", { persist: false });
    const surface = docSurface();
    const end = surface.value.trimEnd().length;
    docReplaceRange(surface, end, surface.value.length, `${end ? "\n\n" : ""}${text}\n`);
    markDocDirty();
    surface.setSelectionRange(surface.value.length - 1, surface.value.length - 1);
    surface.focus();
  }, "plus"]);
  //: Asked by the older files too, where the words stand on this page (doc-view.js, margin-reader.js).
  prefs.docPage = measured;
  blend.doc = {
    arrive() {
      if (!this.on) {
        this.on = true;
        blend.unfold(dock);
        for (const query of [blend.wide, blend.two, column]) query.addEventListener("change", () => afterFrames(lay, 2));
        blend.watch(panes, { attributes: true, attributeFilter: ["class"] }, seat);
        blend.watch(tab, { attributes: true, attributeFilter: ["class"] }, seat);
        blend.watch(page, { attributes: true, attributeFilter: ["class"] }, seat);
        blend.watch($("doc-outline"), { childList: true }, count);
        blend.watch($("doc-editor"), { childList: true }, seat);
        document.addEventListener("doc-shown", () => (mirror(), offer(), deep(), afterFrames(seat, 2)));
        for (const type of ["doc-saved", "doc-made"]) document.addEventListener(type, mirror);
        blend.watch(remarks, { childList: true, subtree: true, attributes: true, attributeFilter: ["class"] }, placed);
        observeSize(head, tall, true);
        document.addEventListener("doc-margin", placed);
        observeSize(panes, { write: placed });
        lay();
      }
      mirror();
      offer();
      seat();
    },
  };
})();
