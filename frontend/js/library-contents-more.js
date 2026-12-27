// library-contents-more.js: the Contents view: topic headings, rename, render and the shared note dialogs, out of library.js (L-world-class-914 size cap). And two pieces every Library tab draws with: `nounCount.noMatch` and `nounCount.keepChip`.
// Classic script, loaded right after library.js, so top-level order is unchanged.

//: **A topic is renamed in this list too** (the owner, 2026-10-10: "I cant
//: rename a topic??", "I still cant edit topics in the graph or anywhere
//: else"). Under By topic a heading is a topic: F2 or its right-click menu
//: renames it in place (the graph's route, kept by the topic's notes), and
//: the menu also shows it on the graph.
function contentsWireTopicHeading(heading, key) {
  if (contentsMode !== "topic" || key === CONTENTS_NO_TOPIC) return;
  const names = contentsTopicNames();
  const topic = (contentsTopics?.topics || []).find((t) => names.get(t.id) === key);
  if (!topic) return;
  heading.title = "Rename or show on the graph";
  heading.setAttribute("aria-description", "F2 or right-click to rename this topic or show it on the graph");
  heading.addEventListener("keydown", (event) => {
    if (event.key !== "F2") return;
    event.preventDefault();
    contentsRenameTopic(heading, topic);
  });
  heading.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    openMenuAtPoint([
      { label: "ph:pencil-simple Rename topic", run: () => contentsRenameTopic(heading, topic) },
      {
        label: "ph:graph Show on the graph",
        run: async () => {
          await switchTab("graph");
          showTopicInGraph(topic.ids[0]);
        },
      },
    ], "Topic", event.clientX, event.clientY);
  });
}

function contentsRenameTopic(heading, topic) {
  const field = document.createElement("input");
  field.type = "text";
  field.maxLength = 80;
  field.className = "graph-topic-rename";
  field.value = topic.name;
  field.setAttribute("aria-label", `Rename the topic ${topic.name}`);
  field.title = "Enter to save, Escape to keep name";
  field.setAttribute("aria-description", "Enter to save, Escape to keep the name; empty brings the found name back");
  //: Save and Cancel beside the field, as on the graph's topic card; their
  //: mousedown is kept off the field so its blur (which saves) does not fire
  //: before the press that means Cancel.
  const edit = document.createElement("div");
  edit.className = "contents-topic-rename";
  const saveBtn = smallButton("ph:check", "Save the name", () => finish(true));
  const cancelBtn = smallButton("ph:x", "Keep the old name", () => finish(false));
  for (const b of [saveBtn, cancelBtn]) {
    b.classList.add("icon-only");
    b.addEventListener("mousedown", (event) => event.preventDefault());
  }
  edit.append(field, saveBtn, cancelBtn);
  heading.hidden = true;
  heading.after(edit);
  let done = false;
  const finish = async (save) => {
    if (done) return;
    done = true;
    const wanted = field.value.trim();
    edit.remove();
    heading.hidden = false;
    if (!save || wanted === topic.name) {
      heading.focus();
      return;
    }
    const rename = () => apiJson("/graph/topics/name", { method: "PUT", body: JSON.stringify({ ids: topic.ids, name: wanted }) });
    const row = await rename()
      .catch((e) => { toast(`The topic was not renamed: ${e?.message || e}.`, true, { action: ["Try again", rename] }); return null; });
    if (!row) return;
    const repaint = () => {
      if (typeof noteTopicsCache !== "undefined") noteTopicsCache.clear();
      return renderContents();
    };
    pushRequestUndo(`Renamed the topic “${topic.name}”`, "/graph/topics/name", "PUT", { ids: topic.ids, name: topic.name }, { ids: topic.ids, name: wanted }, repaint);
    repaint();
  };
  field.addEventListener("keydown", (event) => {
    event.stopPropagation();
    if (event.key === "Enter") finish(true);
    else if (event.key === "Escape") finish(false);
  });
  field.addEventListener("blur", () => finish(true));
  field.focus();
  field.select();
}

async function renderContents() {
  const outline = $("contents-outline");
  const empty = $("contents-empty");
  const noMatch = $("contents-no-match");
  const hint = $("contents-hint");
  if (!outline) return;
  showSkeletons(outline, 4);
  //: Right on every visit: a note just deleted, or one just added elsewhere, would be a wrong answer. The documents'
  //: headings come in the same breath (`GET /documents/outline`); if that one fails the notes still show.
  const [, docs, topics] = await Promise.all([
    renderContents.notes(),
    apiJson("/documents/outline", { silent: true }).catch(() => []),
    contentsMode === "topic" ? apiJson("/graph/structure?topics=1", { silent: true }).catch(() => null) : null,
  ]);
  contentsTopics = topics;
  clearSkeletons(outline);
  //: Come back to with nothing changed, the index stands as it is: the row under the pointer kept its look (0.2s of drawing saved at 2,200 notes).
  if (renderContents.same(outline, [allEntries, docs, topics, contentsMode, $("contents-filter")?.value, new Date().toDateString()])) return;
  renderContents.pack.clear(outline);

  const active = allEntries.filter((e) => !e.deleted_at && !e.archived_at);
  outline.replaceChildren();
  hint?.classList.add("hidden");
  if (!active.length && $("empty-message")?.classList.contains("is-failed")) {
    surfaceFailed(empty, "this document's contents", renderContents);
    return;
  }
  surfaceRecovered(empty);
  empty.classList.toggle("hidden", active.length + docs.length > 0);
  noMatch?.classList.add("hidden");
  if (active.length + docs.length === 0) return;

  const needle = ($("contents-filter")?.value || "").trim().toLowerCase();
  //: The filter reads the same text the row shows. Matching the raw markdown
  //: instead would hit a note on an image path or a link target the reader
  //: cannot see in this view, which reads as the filter being broken.
  const shown = needle
    ? active.filter((entry) => noteLabel(entry, 200).toLowerCase().includes(needle))
    : active;
  //: A document matches by its title or by any of its headings. When only a
  //: heading matched, just those headings are listed and the document opens
  //: itself, because the heading is what was found.
  const shownDocs = [];
  for (const doc of docs) {
    const hit = (text) => String(text || "").toLowerCase().includes(needle);
    const titleHit = !needle || hit(doc.title || "Untitled");
    const matched = needle ? doc.headings.filter((h) => hit(h.text)) : [];
    if (!titleHit && !matched.length) continue;
    shownDocs.push({
      doc,
      heads: titleHit ? doc.headings : matched,
      shallowest: Math.min(6, ...doc.headings.map((h) => h.level)),
      forceOpen: matched.length > 0,
    });
  }
  nounCount.dock("library-contents", shown.length + shownDocs.length, docs.length ? "item" : "note", undefined, active.length + docs.length);
  if (!shown.length && !shownDocs.length) {
    if (noMatch) {
      nounCount.noMatch(noMatch, `Nothing in the index matches “${needle}”`, "contents-filter");
      noMatch.classList.remove("hidden");
    }
    return;
  }

  const groups = contentsGroups(shown);

  renderContents.hint(hint, groups);

  //: **By month, documents sit in their month with the notes** (they used to
  //: trail as one "Documents" section, so a month never showed everything
  //: written in it). Every other grouping keeps that section, because a
  //: document has no category, tag or folder to group by.
  const monthDocs = new Map();
  if (contentsMode === "date") {
    for (const item of shownDocs) {
      const key = contentsMonthKey(item.doc.created_at || item.doc.updated_at);
      if (!monthDocs.has(key)) monthDocs.set(key, []);
      monthDocs.get(key).push(item);
    }
    for (const key of monthDocs.keys()) if (!groups.has(key)) groups.set(key, []);
  }
  const docRows = (items) => items.map(({ doc, heads, shallowest, forceOpen }) => () => contentsDocRow(doc, heads, shallowest, forceOpen));
  const plan = contentsOrderedKeys(groups).map((key) => ({
    key,
    label: contentsSectionLabel(key),
    rows: [...groups.get(key).map((entry) => () => contentsNoteRow(entry)), ...docRows(monthDocs.get(key) || [])],
  }));
  if (shownDocs.length && contentsMode !== "date") plan.push({ key: CONTENTS_DOCS_KEY, label: "Documents", rows: docRows(shownDocs) });
  //: What a filter found is all shown: it was asked for by name.
  const few = needle ? CONTENTS_GROUP_CAP : renderContents.pack.few(outline, plan.map((group) => group.rows.length));
  for (const group of plan) contentsBuildSection(outline, { ...group, few });
  renderContents.pack(outline);

  //: One door into the tab order: the first item. Roving from there.
  outline.querySelector('[role="treeitem"]')?.setAttribute("tabindex", "0");
}

//: **A long section is its first few rows and a door to the rest** ("7 more", opened in place). `rows` are the rows'
//: builders, so what is not shown is not built. The door is a tree item like the rows (the arrow keys walk to it), opens
//: `CONTENTS_GROUP_CAP` at a time, and says "Show fewer" once everything is there. One or two rows are never behind it.
contentsBuildSection.fill = (list, key, label, rows, few) => {
  const kept = (contentsBuildSection.kept ||= new Set());
  const mine = `${contentsMode}/${key}`;
  const first = Math.min(rows.length, CONTENTS_GROUP_CAP, rows.length <= few + 2 ? rows.length : few);
  const door = document.createElement("li");
  door.className = "contents-more";
  door.setAttribute("role", "none");
  const press = contentsTreeItem(document.createElement("button"), 2);
  press.type = "button";
  press.className = "link-button contents-label";
  door.appendChild(press);
  list.appendChild(door);
  door.hidden = first === rows.length;
  const show = (count) => {
    while (list.children.length - 1 > count) door.previousElementSibling.remove();
    while (list.children.length - 1 < count) door.before(rows[list.children.length - 1]());
    const left = rows.length - count;
    press.textContent = left ? `${left} more` : "Show fewer";
    press.setAttribute("aria-label", left ? `${left} more in ${label}` : `Show fewer in ${label}`);
    press.setAttribute("aria-expanded", left ? "false" : "true");
  };
  press.contentsSet = (open) => {
    if (open) kept.add(mine);
    else kept.delete(mine);
    show(open ? Math.min(rows.length, list.children.length - 1 + CONTENTS_GROUP_CAP) : first);
  };
  press.addEventListener("click", (event) => {
    const had = list.children.length - 1;
    const opening = press.getAttribute("aria-expanded") === "false";
    press.contentsSet(opening);
    //: The keyboard lands on the first row it opened; a pointer stays where it is.
    if (opening && event.detail === 0) list.children[had]?.querySelector('[role="treeitem"]')?.focus();
    if (!opening) nearestScrollParent.reveal(press);
  });
  show(kept.has(mine) ? Math.min(rows.length, first + CONTENTS_GROUP_CAP) : first);
};

//: **The index packs** (the owner, 2026-12-22: "a little barren in some categories"). A grid of whole sections left the
//: height of the tallest bare beside every short one. The sections go into columns that each fill from the top, in
//: reading order down the first and then the next, so the page order is the order the arrow keys and a screen reader
//: take. Which column a section is in changes only when the window's width does: opening "7 more" pushes down what is
//: under it and moves nothing else. The rail beside it jumps to a section and marks the ones in sight.
renderContents.pack = (() => {
  const REM = prefs.rootPx;
  const COLUMN = 26, GAP = 1.25, MOST = 3; // rem: a two-line name's room, `--space-5`, and past three the eye loses the order
  const NAMES = 12, LETTERS = 3; // rem: the rail's two widths, with its gap
  let seen = null;

  //: Each section's column: the lowest tallest column that keeps the order (a search over the height, filled greedily).
  function split(heights, columns) {
    const fill = (limit) => {
      let column = 0, used = 0;
      return heights.map((height) => {
        if (used && used + height > limit) { column += 1; used = 0; }
        used += height;
        return column;
      });
    };
    let low = Math.max(...heights), high = heights.reduce((sum, height) => sum + height, 0);
    while (high - low > 1) {
      const middle = (low + high) / 2;
      if (fill(middle).at(-1) < columns) high = middle;
      else low = middle;
    }
    return fill(fill(low).at(-1) < columns ? low : high);
  }

  //: How many rows a long section starts with: as many as the window has room for (`room`, in rows), six at least.
  function firstFew(totals, room) {
    let few = Math.max(6, ...totals);
    while (few > 6 && totals.reduce((sum, total) => sum + Math.min(total, few) + 2, 0) > room) few -= 1;
    return few;
  }

  const columnsIn = (rem) => Math.max(1, Math.min(MOST, Math.floor((rem + GAP) / (COLUMN + GAP))));
  //: The height left for the index in its window, whatever the page is scrolled to.
  function roomFor(outline) {
    const box = nearestScrollParent(outline) || document.documentElement;
    const top = outline.getBoundingClientRect().top - Math.max(0, box.getBoundingClientRect().top) + (box === document.documentElement ? 0 : box.scrollTop);
    return Math.max(200, box.clientHeight - top);
  }

  function rail(outline, sections, wide) {
    const nav = $("contents-rail");
    seen?.disconnect();
    seen = null;
    nav.replaceChildren();
    const tall = Math.max(...[...outline.children].map((column) => column.offsetHeight)) > roomFor(outline);
    //: Topics run largest first, so their first letters say nothing: named, or not there.
    const show = tall && sections.length > 4 && (wide || contentsMode !== "topic");
    nav.classList.toggle("hidden", !show);
    nav.classList.toggle("is-letters", !wide);
    if (!show) return;
    const buttons = new Map();
    let last = null;
    for (const section of sections) {
      const name = section.querySelector(".contents-heading-name").textContent;
      const short = contentsMode === "date" ? name.slice(0, 3) : (/[\p{L}\p{N}]/u.exec(name)?.[0] || "#").toUpperCase();
      if (!wide && last?.dataset.short === short) { buttons.set(section, last); continue; }
      last = document.createElement("button");
      last.type = "button";
      last.className = "contents-rail-jump";
      last.dataset.short = short;
      last.textContent = wide ? name : short;
      if (!wide) last.setAttribute("aria-label", `${short}: ${name}`);
      last.title = name;
      last.addEventListener("click", () => { jump(section); mark(); });
      buttons.set(section, last);
      nav.appendChild(last);
    }
    const box = nearestScrollParent(outline);
    const inSight = new Set();
    //: Every section in sight is marked; the current one is where the focus is, else the first of them.
    const mark = () => {
      const here = new Set([...inSight].map((section) => buttons.get(section)));
      for (const button of nav.children) button.classList.toggle("is-here", here.has(button));
      const now = buttons.get(sections.find((section) => inSight.has(section) && section.contains(document.activeElement)) || sections.find((section) => inSight.has(section)));
      nav.querySelector("[aria-current]")?.removeAttribute("aria-current");
      now?.setAttribute("aria-current", "true");
      if (now && nav.scrollHeight > nav.clientHeight) nearestScrollParent.reveal(now, nav);
    };
    seen = new IntersectionObserver((changes) => {
      for (const { target, isIntersecting } of changes) inSight[isIntersecting ? "add" : "delete"](target);
      mark();
    }, { root: box === document.documentElement ? null : box, rootMargin: "-56px 0px -24px 0px" });
    for (const section of sections) seen.observe(section);
  }

  function jump(section) {
    section.scrollIntoView({ block: "start", behavior: reducedMotionWanted() ? "auto" : "smooth" });
    section.querySelector(".contents-heading").focus({ preventScroll: true });
  }

  //: `width` is the body's (the index and its rail), so the rail coming or going changes no count.
  function place(outline, width) {
    const sections = [...outline.querySelectorAll(".contents-section")];
    if (!sections.length) return;
    const held = document.activeElement?.closest?.("#contents-outline [role='treeitem']");
    const wide = width >= 60 && columnsIn(width - NAMES) === columnsIn(width - LETTERS);
    const columns = Math.min(columnsIn(width - (wide ? NAMES : LETTERS)), sections.length);
    const boxes = Array.from({ length: columns }, () => document.createElement("div"));
    for (const box of boxes) { box.className = "contents-column"; box.setAttribute("role", "none"); }
    boxes[0].append(...sections);
    outline.replaceChildren(...boxes);
    //: Measured at the width they will have; the gap between two sections counts with them.
    const heights = columns > 1 ? sections.map((section) => section.offsetHeight + REM()) : sections.map(() => 1);
    split(heights, columns).forEach((column, index) => boxes[column].append(sections[index]));
    rail(outline, sections, wide);
    if (held && document.activeElement !== held) held.focus({ preventScroll: true });
  }

  //: The page's one shared observer says when the panel's width changed (`observeSize`); a repack only when the count of columns does.
  const counts = (width) => [columnsIn(width / REM() - LETTERS), columnsIn(width / REM() - NAMES)].join();
  const sized = {
    last: 0,
    outline: null,
    read: () => (sized.outline ? Math.round(sized.outline.parentElement.clientWidth) : 0),
    write(now) {
      if (!now || now === sized.last) return;
      const changed = counts(sized.last) !== counts(now);
      sized.last = now;
      if (changed) place(sized.outline, now / REM());
    },
  };

  function pack(outline) {
    sized.outline = outline;
    sized.last = sized.read();
    place(outline, sized.last / REM());
    observeSize(outline.parentElement, sized, true);
  }
  pack.few = (outline, totals) => {
    const columns = columnsIn(outline.parentElement.clientWidth / REM() - LETTERS);
    return firstFew(totals, (columns * roomFor(outline)) / (2.75 * REM()));
  };
  pack.clear = () => {
    sized.outline = null;
    seen?.disconnect();
    $("contents-rail").classList.add("hidden");
  };
  return pack;
})();

renderContents.hint = (hint, groups) => {
  if (!hint) return;
  //: **A mode that groups everything under one heading has to say why.**
  //: Reported: *"idk what (written here) is. are there even folders?? how do I
  //: make them??"* Folders here are not something you create, they are the
  //: directories of an imported Obsidian vault, and a note typed into this app
  //: has no path at all. Until something is imported, By folder therefore has
  //: exactly one group, which reads as a broken mode rather than an empty one.
  //: Shown only in that case: once a vault is imported there are real folders
  //: and the note would be clutter. It sits above the tree, not in it: a tree
  //: holds tree items and nothing else.
  if (contentsMode === "folder" && groups.size === 1 && groups.has(CONTENTS_NO_FOLDER)) {
    hint.textContent =
      "Folders come from an imported Obsidian vault, they are not created in "
      + "Tessellate. Nothing has been imported yet, so every note is grouped "
      + "here. Import a vault from Settings, Import & export to see its folder tree.";
    hint.classList.remove("hidden");
  }
  if (contentsMode === "topic") {
    hint.textContent = contentsTopics
      ? "Topics are found from how your notes link, and named by what they share. Rename one from its card in the graph (Colour: Topic)."
      : "The topics could not be found just now.";
    hint.classList.remove("hidden");
  }
};

//: The notes are in memory and kept up to date (notes-sync.js), so a visit asks what moved since the last answer. It read
//: the whole notebook again, a page at a time, on every visit and every pause in the filter box (L-general-4806).
renderContents.notes = async () => {
  if (entriesComplete && typeof noteChanges === "object" && noteChanges.since && !noteChanges.busy) await followNoteChanges();
  else await loadEntries();
  if (!entriesComplete) await loadEntries(); // too much had moved for a patch: a whole read has begun
};

renderContents.same = (outline, from) => {
  //: A row shows a note's first line, so long texts are cut here: 2,200 whole notes would be megabytes kept to compare.
  const text = JSON.stringify(from, (_, v) => (typeof v === "string" ? v.slice(0, 400) : v)), same = outline.childElementCount > 0 && renderContents.drawn === text;
  renderContents.drawn = text;
  return same;
};

//: Expand or collapse everything the index has: every section heading and
//: every document with headings. Reads the items themselves (`contentsSet`)
//: rather than a flag, so it is right whatever was folded by hand before.
function contentsSetAll(open) {
  const outline = $("contents-outline");
  if (!outline) return;
  for (const item of outline.querySelectorAll('[role="treeitem"]')) {
    if (item.contentsSet && (item.getAttribute("aria-expanded") === "true") !== open) item.contentsSet(open);
  }
}

//: **The keys of the tree** (WAI-ARIA Authoring Practices, tree view).
//: Up and Down walk the visible items in the order they are drawn; Right opens
//: a closed one and steps into an open one; Left closes an open one and
//: otherwise steps out to its parent; Home and End go to the ends; `*` opens
//: every sibling; a letter jumps to the next item starting with it. Enter and
//: Space already press the heading (a button) and open the note or document (a
//: link), so they are not handled here.
function contentsTreeKeys(event) {
  const tree = event.currentTarget;
  const current = event.target.closest?.('[role="treeitem"]');
  if (!current || event.altKey || event.ctrlKey || event.metaKey) return;
  const visible = () => [...tree.querySelectorAll('[role="treeitem"]')].filter((el) => el.offsetParent !== null);
  const level = (el) => Number(el.getAttribute("aria-level"));
  const items = visible();
  const index = items.indexOf(current);
  const go = (target) => {
    if (!target) return;
    event.preventDefault();
    target.focus();
    nearestScrollParent.reveal(target);
  };
  const expanded = current.getAttribute("aria-expanded");
  switch (event.key) {
    case "ArrowDown": go(items[index + 1]); break;
    case "ArrowUp": go(items[index - 1]); break;
    case "Home": go(items[0]); break;
    case "End": go(items[items.length - 1]); break;
    case "ArrowRight":
      if (expanded === "false") { event.preventDefault(); current.contentsSet?.(true); }
      else if (expanded === "true") go(items[index + 1] && level(items[index + 1]) > level(current) ? items[index + 1] : null);
      break;
    case "ArrowLeft":
      if (expanded === "true") { event.preventDefault(); current.contentsSet?.(false); }
      else {
        let parent = null;
        for (let i = index - 1; i >= 0; i -= 1) {
          if (level(items[i]) < level(current)) { parent = items[i]; break; }
        }
        go(parent);
      }
      break;
    case "*":
      event.preventDefault();
      for (const sibling of items) {
        if (level(sibling) === level(current) && sibling.contentsSet && sibling.getAttribute("aria-expanded") === "false") {
          sibling.contentsSet(true);
        }
      }
      break;
    default:
      if (event.key.length === 1 && /\S/.test(event.key) && !event.shiftKey) {
        const ch = event.key.toLowerCase();
        const label = (el) => (el.querySelector(".contents-label, .contents-heading-name")?.textContent || "").trim().toLowerCase();
        const ring = [...items.slice(index + 1), ...items.slice(0, index)];
        go(ring.find((el) => label(el).startsWith(ch)));
      }
  }
}

onDomReady(() => onSurface("library", () => {
  const tree = $("contents-outline");
  if (!tree) return;
  tree.addEventListener("keydown", contentsTreeKeys);
  //: Roving tabindex: whichever item has the focus is the one in the tab
  //: order, so Tab leaves the tree from where you were and returns to it.
  tree.addEventListener("focusin", (event) => {
    const item = event.target.closest?.('[role="treeitem"]');
    if (!item) return;
    for (const other of tree.querySelectorAll('[role="treeitem"][tabindex="0"]')) {
      if (other !== item) other.tabIndex = -1;
    }
    item.tabIndex = 0;
  });
  $("contents-expand")?.addEventListener("click", () => contentsSetAll(true));
  $("contents-collapse")?.addEventListener("click", () => contentsSetAll(false));
}));

// Moved from app.js (its gzip cap): the Library's Activity cards are its one caller.
// `confirmDialog`'s other missing sibling: show a whole piece of text with
// no decision to make, just a way to close it. Asked for directly: "longer
// logs get truncated with no way to expand or collapse and view the whole
// log", the Library's Activity cards show a clipped preview (server-side,
// `ACTIVITY_DETAIL_CHARS`) so the grid stays scannable, and this is what a
// click on one opens instead of doing nothing.
function showDetailDialog(title, text) {
  return new Promise((resolve) => {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay confirm-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", title);

    const card = document.createElement("div");
    card.className = "card modal-card confirm-card detail-dialog-card";
    const heading = document.createElement("h3");
    heading.textContent = title;
    const body = document.createElement("p");
    body.className = "confirm-text detail-dialog-text";
    body.textContent = text;
    const row = document.createElement("div");
    row.className = "row confirm-actions";

    const { close, open } = dialogLife(overlay, () => resolve(), {
      keys: (event) => {
        if (event.key !== "Enter") return false;
        event.stopPropagation();
        close();
        return true;
      },
    });

    const ok = smallButton("Close", "Close", close, false);
    row.append(ok);
    card.append(heading, body, row);
    overlay.appendChild(card);
    open();
    ok.focus();
  });
}

//: **Remind me, from any object's menu** (WORLD_CLASS_PLAN 1.3, row 15): a
//: note in the Library, a document, a board or a map. The text and one of
//: the presets the Reminders form has; the exact time is the tab's own form.
//: `text` is the reminder's words as they are (a board's stickies); else "Follow up: <title>".
async function remindAbout({ title, text: words = null, entryId = null, documentId = null }) {
  const answer = await promptDialog("Remind me", words ?? `Follow up: ${String(title || "").trim()}`.slice(0, 200), {
    confirmLabel: "Set reminder",
    segment: {
      label: "When",
      value: "tomorrow",
      options: [
        { value: "1h", label: "In an hour" },
        { value: "tonight", label: "Tonight" },
        { value: "tomorrow", label: "Tomorrow" },
        { value: "nextweek", label: "Next week" },
      ],
    },
  });
  const text = answer && typeof answer.text === "string" ? answer.text.trim() : "";
  if (!text) return false;
  //: Loaded here, not in the list's pack: the one library caller (boards carry the pack too).
  await lazyScript("/js/shell-reminders-late.js");
  return addReminder(text, presetDate(answer.choice || "tomorrow"), entryId, { documentId }).catch((error) => {
    toast(error.message, true);
    return false;
  });
}

//: **The first image a note actually shows** (moved here from shell-reminders.js
//: with its only caller, `noteAnyImage`, to leave boot room; libr-1011), for surfaces that want to put a
//: face on a row rather than a filename. Reported against the Contents tab,
//: which rendered every note as `noteLabel` text: so a note that *is* a photo
//: appeared as "20251018_OHR.SilburyHill….jpg", or as the bare word "image"
//: when the alt text was empty.
//:
//: Reads the markdown rather than any stored field, because that is where a
//: note's images live: pasted, dropped and AI-attached pictures all end up as
//: `![alt](/media/…)` in the body, and there is no column that mirrors them.
//:
//: Only this app's own stored files (`ownFileLinks` in att-chip.js keeps the rule).

function noteFirstImage(content) {
  const m = ownFileLinks(content).find((link) => link[1]);
  return m ? { alt: m[2], url: m[3] } : null;
}

//: A note's picture, wherever it lives, the markdown, or the attachments
//: table. See `noteRowImage` in dashboard.js for the report behind this: an
//: *attached* image appears nowhere in the note's text, so every surface that
//: looked for `![](…)` alone showed nothing for a note whose only picture was
//: attached rather than pasted.
function noteAnyImage(entry) {
  const embedded = noteFirstImage(entry?.content);
  if (embedded) return embedded;
  const attached = (entry?.attachments || []).find((file) => file.is_image);
  return attached ? { alt: attached.filename || "", url: `/files/${attached.id}` } : null;
}

//: **The first document open's bytes come before the open** (L-world-class-40). This file is the Library's first
//: arrival, so it asks for the rest of the bundle and the editor now, at low priority and in idle, into the HTTP
//: cache, running nothing: at 2,000 notes a document clicked from the Library right after boot waited on 26 scripts and
//: the 850 KB editor (response end 630 ms, now 270). The scripts carry the stamp `lazyScript` gives them (the cache
//: key); `loadCodeMirror` loads the editor unstamped (documents.js `DOC_CM_BUNDLE`), so it is fetched unstamped.
//: The paced warm's gate: four cores or more, no data saving.
//: **On intent only** (L-general-154, hub decision 2026-12-06): this bundle also arrives for a note box's slash menu, and the editor's
//: 291 KB followed it into sessions that never open a document. It starts when the Library is shown or the pointer or focus reaches it.
function libraryWarmDocEngine() {
    if (libraryWarmDocEngine.done) return;
    libraryWarmDocEngine.done = true;
    const libraryWarmQuiet = libraryWarmDocEngine.quiet;
    //: One bundle url, the one `ensureModule` asks for (L-general-143), so the first open is a cache hit and no file is asked twice.
    const bytes = [...lazyBundleRuns(LAZY_MODULES.library).map((run) => run.url), "/vendor/codemirror/codemirror.min.js"];
    //: Then, once every file has settled, the evaluation in a later idle slot: the editor's 80 ms and the documents file's 130 ms
    //: stop landing on the first open (documents.js `warmDocumentEngine` keeps its own phone and data-saving guard).
    //: The file-type table last: `loadDocuments` awaits it before the list, so a cold one was a serial fetch in the click.
    //: One idle slot per step (L-documents-239): the four steps ran as one 222ms slice at 4x, and a press after the Library tab queued behind it.
    //: **A step waits for the hands to be still** (L-mindmap-48): no button held and no press, wheel or key for
    //: `libraryWarmQuiet.quietMs`. An idle slot is only the frame's spare time; ensureDocEditor's 180 ms at 4x in one landed in
    //: the first step of a map pan opened from the Library, and holding it only while a pan ran moved it into the drag.
    const later = window.requestIdleCallback || setTimeout;
    const idle = (run) => new Promise((go) => {
      const tryRun = () => {
        const since = performance.now() - libraryWarmQuiet.at;
        //: A press whose release never came (it left the window) stops holding after five seconds.
        const wait = libraryWarmQuiet.down && since < 5000 ? libraryWarmQuiet.quietMs : libraryWarmQuiet.quietMs - since;
        if (wait > 0) setTimeout(() => later(tryRun), wait);
        else pageArrives.after(() => go(run())); //: and never while a page is on its way
      };
      later(tryRun);
    });
    libraryWarmQuiet.listen(true);
    //: `settled` resolves when the last step has run, so a sweep that counts listeners can tell this one-time warm (about 600 listeners) from growth (leaks.js).
    libraryWarmDocEngine.settled = Promise.all(bytes.map(lazyFiles.fetchWarm)).then(
      () => new Promise((done) => setTimeout(async () => {
        if (!(await idle(() => ensureModule("library")))) return done();
        if (!(await idle(() => window.warmDocumentEngine()))) return done();
        if (await idle(() => window.loadCodeMirror())) {
          await idle(() => ensureDocEditor());
          await idle(() => loadDocTypeTable());
          //: The surface laid out before the press (L-documents-302): `display: none` keeps no styles, so the first show styled the whole
          //: Documents tab (30 to 60 ms of the click). Shown out of flow and invisible for one synchronous read, then hidden again: no frame sees it.
          await idle(() => {
            const tab = $("tab-documents");
            if (!tab?.classList.contains("hidden") || libraryWarmDocEngine.laidOut) return;
            libraryWarmDocEngine.laidOut = true;
            tab.classList.replace("hidden", "doc-layout-warm");
            tab.getBoundingClientRect();
            tab.classList.replace("doc-layout-warm", "hidden");
          });
        }
        done();
      }, 1000))
    ).catch(() => {}).finally(() => libraryWarmQuiet.listen(false));
}
//: The hands the warm waits on: presses held (`down`) and the last press, release, wheel or key (`at`).
libraryWarmDocEngine.quiet = {
  quietMs: 800,
  down: 0,
  at: 0,
  kinds: ["pointerdown", "pointerup", "pointercancel", "wheel", "keydown"],
  mark(e) {
    libraryWarmDocEngine.quiet.at = performance.now();
    if (e.type === "pointerdown") libraryWarmDocEngine.quiet.down++;
    else if (e.type === "pointerup" || e.type === "pointercancel") libraryWarmDocEngine.quiet.down = Math.max(0, libraryWarmDocEngine.quiet.down - 1);
  },
  listen(on) {
    for (const type of libraryWarmDocEngine.quiet.kinds) document[on ? "addEventListener" : "removeEventListener"](type, libraryWarmDocEngine.quiet.mark, { capture: true, passive: true });
  },
};
if (!navigator.connection?.saveData && (navigator.hardwareConcurrency || 2) >= 4) {
  if ($("tab-library")?.classList.contains("hidden") === false) pageArrives.after(libraryWarmDocEngine); // 9 bundles beside the Library's own read made its first visit 500 ms later
  else for (const type of ["pointerover", "focusin"]) warmOnFirst(type, "#tab-btn-library, #tab-library", libraryWarmDocEngine);
}

//: **One "nothing matched" for every Library list**: the empty state recipe with
//: the one way out in it. It was a grey line on four tabs, a block with no way
//: out on two and the whole recipe on two (design pass 1222).
//: `field` is the search box to clear; `reset` undoes any other narrowing.
nounCount.noMatch = function (host, title, field, { line = "Try fewer words, or clear the search.", action = "Clear the search", reset } = {}) {
  host.classList.add("empty-state");
  const icon = document.createElement("span");
  icon.className = "empty-icon";
  icon.setAttribute("aria-hidden", "true");
  setLabel(icon, "ph:magnifying-glass");
  const head = document.createElement("p");
  head.className = "empty-title";
  head.textContent = title;
  const says = document.createElement("p");
  says.textContent = line;
  const clear = document.createElement("button");
  clear.type = "button";
  clear.className = "ghost small";
  setLabel(clear, `ph:x ${action}`);
  clear.addEventListener("click", () => {
    const box = $(field);
    reset?.();
    box.value = "";
    box.dispatchEvent(new Event("input", { bubbles: true }));
    box.focus();
  });
  host.replaceChildren(icon, head, says, clear);
  return host;
};

//: A chip row is rebuilt when one is chosen, and the button that had the
//: keyboard went with the old row. Call it before the rebuild; the function it
//: returns puts the focus on the same chip (`data-chip`) of the new one.
nounCount.keepChip = function (box) {
  const was = box.contains(document.activeElement) ? document.activeElement.dataset.chip : undefined;
  return () => {
    if (was === undefined) return;
    const chips = [...box.querySelectorAll("[data-chip]")];
    (chips.find((c) => c.dataset.chip === was) || chips[0])?.focus({ preventScroll: true });
  };
};
