// blend-library.js: the Library's shelves, for the blended design (blend.js calls it; loaded with it).
//
// **What has a face shows it, on its subject's colour**: a page as its first words, a map as its branches, a board as its
// layout, a picture as itself. Cards stand on a shelf a kind, as many as fit, and a shelf's name is the way to the rest.
// A search, a filter, one kind, or List puts the shelves away and the app's own list is there, with its ticks and pages.
(() => {
  const face = (cls, ...inside) => blend.el("span", `blend-face-ground ${cls}`, ...inside);
  //: The page itself, never its name: that stands under it.
  const words = (item, name) => {
    const said = item.preview?.startsWith(`${name} · `) ? item.preview.slice(name.length + 3) : item.preview;
    return said === name ? "" : said;
  };
  const page = (item, name) => {
    const code = !["md", "txt", null, undefined].includes(item.file_type);
    const said = words(item, name).trim().replace(/\n\s*\n/g, "\n");
    return face("", blend.el("span", `blend-leaf${code ? " is-code" : ""}`, blend.el("span", "", said || (item.preview ? name : "Nothing written yet"))));
  };
  const signed = (icon) => (item, name) => face("", blend.el("span", "blend-leaf is-signed", blend.el("i", `ph ph-${icon}`), blend.el("span", "", words(item, name) || item.detail || "")));
  //: A chat is named by what was asked, so its tile holds what was answered.
  const asked = (item, name) => face("", blend.el("span", "blend-leaf is-asked", blend.el("span", "", item.answer || words(item, name) || name)));
  //: What was thrown away is grey, and only the sign of what it was.
  const binned = (item) => signed({ reminder: "alarm", document: "file-text", board: "chalkboard", chat: "chat-circle", image: "image", file: "paperclip" }[item.subtype] || "note")({ detail: " " }, "");
  const picture = (item) => {
    const src = mediaSrc(item.thumb_attachment_id ? `/files/${item.thumb_attachment_id}` : item.thumb_url);
    return src ? face("is-picture", Object.assign(blend.el("img"), { src, alt: "", loading: "lazy", decoding: "async" })) : signed("image")(item, "");
  };
  const at = (node, x, y) => (Object.assign(node.style, { left: `${x * 100}%`, top: `${y * 100}%` }), node);
  //: A map as its middle and the four branches nearest the corners, by name: the whole of it is too small to read.
  const branches = (board) => {
    const [root, ...rest] = board.preview_items;
    const middle = (i) => [i.x + i.w / 2, i.y + i.h / 2];
    const near = (a, b) => Math.abs(a[0] - b[0]) < 0.01 && Math.abs(a[1] - b[1]) < 0.02;
    const joined = board.preview_edges.filter((e) => near([e.x1, e.y1], middle(root))).map((e) => rest.find((i) => near(middle(i), [e.x2, e.y2]))).filter((i) => i?.label);
    const sides = [joined.filter((i) => i.x < root.x), joined.filter((i) => i.x >= root.x)];
    if (Math.min(...sides.map((s) => s.length)) < 2) sides.splice(0, 2, joined.filter((_, n) => n % 2), joined.filter((_, n) => !(n % 2)));
    const lines = blend.svg("svg", { viewBox: "0 0 100 100", preserveAspectRatio: "none", "aria-hidden": "true" });
    const names = sides.flatMap((side, right) => side.slice(0, 2).map((i, low) => {
      const [x, y] = [right ? 77 : 23, low ? 78 : 22];
      lines.append(blend.svg("path", { d: `M50 50C${x} 50 ${right ? 62 : 38} ${y} ${x} ${y}` }));
      return at(blend.el("span", "", i.label), x / 100, y / 100);
    }));
    return names.length ? face("is-map", lines, ...names, at(blend.el("b", "", root.label), 0.5, 0.5)) : null;
  };
  //: A board as where things stand on it, each in its own colour or on paper.
  const layout = (board) => {
    const parts = board.preview_items.filter((i) => !/^line/.test(i.shape || "") && i.w > 0.02).slice(0, 40);
    if (!parts.length) return null;
    const table = blend.el("span", "blend-layout", ...parts.map((i) => {
      const part = at(blend.el("i", i.kind === "frame" ? "is-frame" : i.color && i.kind === "text" ? "is-note" : ""), i.x, i.y);
      Object.assign(part.style, { width: `${i.w * 100}%`, height: `${i.h * 100}%` });
      return part;
    }));
    table.style.aspectRatio = board.preview_aspect;
    return face("is-board", table);
  };
  const board = (item, name, boards) => {
    const kept = boards?.find((b) => b.id === item.id);
    return (kept?.preview_items.length && (item.kind === "map" ? branches(kept) : layout(kept))) || signed(item.kind === "map" ? "tree-structure" : "chalkboard")(item, name);
  };
  //: Each shelf: the kinds on it, its face, and what a press on its name opens.
  const SHELVES = [
    [["document", "diagram"], page, "docs"],
    [["board", "map"], board, "boards"],
    [["image"], picture, "images"],
    [["recording"], signed("microphone"), "recordings"],
    [["file"], signed("paperclip"), "files"],
    [["note"], page, "", "note"],
    [["chat"], asked, "", "chat"],
    [["quiz", "deck"], signed("exam"), "", "quiz"],
    [["link"], signed("bookmark-simple"), "links"],
  ];
  //: A dock's count (library-doc-types.js): on this design's line there is room for how many, and its title holds the whole.
  blend.counted = (title, n, of, whole) => {
    title.classList.toggle("is-some", n < of);
    title.title = n < of ? `${n.toLocaleString()} of ${whole}` : "";
    if (n < of && title.parentElement.dataset.of) queueMicrotask(() => (title.textContent = `${n.toLocaleString()} found`));
  };
  const boardsKept = () => apiJson("/whiteboard/boards", { cacheMs: 60_000, silent: true }).catch(() => null); // unread: a board keeps its name, without its picture
  const drawnBy = (kind) => (kind === "archived" && binned) || SHELVES.find(([kinds]) => kinds.includes(kind))?.[1] || page;
  const coloured = (node, subject) => {
    node.classList.toggle("has-subject", Boolean(subject));
    node.classList.toggle("blend-subject", Boolean(subject));
    if (subject) node.style.setProperty("--subject", categoryDotColour(subject));
  };
  //: **The app's own cards wear the same faces**, on every page that lists things: its ticks, menus and pages stay its own.
  const kindOf = (card) => {
    if (card.wbBoard) return { ...card.wbBoard, kind: card.wbBoard.type === "map" ? "map" : "board" };
    const kept = libraryCard.records.get(card)?.item;
    if (kept) return kept;
    const [kind, id] = (card.dataset.obj || "").split(":");
    const preview = card.querySelector(".doc-list-preview, .doc-list-page-lines");
    return libraryItems.find((i) => i.kind === kind && String(i.id) === id) || { kind, id, title: card.dataset.objTitle, preview: preview?.textContent, file_type: preview?.className.includes("-code") ? "code" : "md" };
  };
  const groundOf = (card) => card.querySelector(":scope > .blend-face-ground");
  const dress = async (list) => {
    const cards = [...list.querySelectorAll(":is(.library-card, .doc-list-item):not(.blend-faced)")];
    if (!cards.length) return;
    const items = cards.map(kindOf);
    for (const [n, card] of cards.entries()) {
      card.classList.add("blend-faced");
      if (["activity", "tag"].includes(items[n].kind)) card.classList.add("is-plain");
      //: The picture's place is held from the first frame: what fills it is asked for, and the card grew 148px when it came.
      else if (!groundOf(card)) card.prepend(face("is-held"));
    }
    const [{ notes }, boards] = await Promise.all([blend.read(), items.some((i) => ["board", "map"].includes(i.kind)) ? boardsKept() : []]);
    const of = blend.room.where(notes);
    for (const [n, card] of cards.entries()) {
      const held = groundOf(card);
      if (!held?.classList.contains("is-held")) continue;
      for (const said of items[n].kind === "archived" ? card.querySelectorAll(".library-card-meta > *") : []) if (/^(a \w+, )?in the bin$/.test(said.textContent)) said.textContent = said.textContent.replace(/^a |,? ?in the bin/g, "");
      coloured(card, items[n].kind !== "archived" && of(items[n]));
      held.replaceWith(drawnBy(items[n].kind)(items[n], items[n].title || "", boards));
    }
  };
  const thing = (item, draw, boards, subject) => {
    const name = libraryCard.called(item);
    const tile = blend.el("button", "blend-face");
    tile.type = "button";
    tile.setAttribute("aria-label", `Open ${name}${subject ? `, in ${subject}` : ""}`);
    coloured(tile, subject);
    if (item.kind !== "image") Object.assign(tile.dataset, { obj: `${item.kind}:${item.id}`, objTitle: name });
    tile.addEventListener("click", () => openLibraryItem(item));
    tile.append(draw(item, name, boards), blend.el("b", "", name), blend.el("span", "", [subject, libraryCard.age(item)].filter(Boolean).join(", ")));
    return tile;
  };
  const shelf = ([kinds, draw, part, chip], items, half, boards, of) => {
    const real = $(`library-subtab-${part}`) || $("library-filters").querySelector(`[data-kind="${chip}"]`);
    const head = blend.button("caret-right", (real.querySelector(":scope > span:nth-child(2)") || real).textContent.trim(), () => real.click(), "blend-shelf-name");
    head.title = `All ${nounCount(items.length, "item")}`;
    const row = blend.slides(blend.el("div", "blend-shelf-row", ...items.slice(0, 6).map((item) => thing(item, draw, boards, of(item)))));
    const all = blend.el("section", `blend-shelf${half ? " is-half" : ""}`, blend.el("h2", "", head), row);
    return Object.assign(all, { ariaLabel: head.textContent });
  };
  //: Two short shelves share a line, and one left alone takes the next beside it, cut to the two that fit.
  const halved = (rows) => rows.reduce((half, items, n) => [...half, half.filter(Boolean).length % 2 === 1 || (items.length < 3 && n < rows.length - 1)], []);
  blend.shelves = async () => {
    const grid = $("library-grid");
    let all = $("blend-shelves");
    if (!all) grid.before((all = Object.assign(blend.el("div"), { id: "blend-shelves", hidden: true })));
    const looking = $("library-search").value.trim() || $("library-filter-menu").querySelector("summary.is-on") || document.body.classList.contains("blend-picking");
    const rows = SHELVES.map(([kinds]) => librarySorted(libraryItems.filter((i) => kinds.includes(i.kind))));
    const on = libraryKind === "all" && !looking && !grid.classList.contains("library-list") && rows.some((of) => of.length);
    all.hidden = !on;
    $("library-view-documents").classList.toggle("shows-shelves", on);
    const drawn = JSON.stringify([rows.map((of) => of.slice(0, 6).map((i) => [i.id, i.updated_at, i.title]))]);
    if (!on || all.dataset.drawn === drawn) return;
    all.dataset.drawn = drawn;
    const [{ notes }, boards] = await Promise.all([blend.read(), rows[1].length ? boardsKept() : []]);
    if (all.dataset.drawn !== drawn) return;
    const of = blend.room.where(notes);
    const has = SHELVES.map((kind, n) => [kind, rows[n]]).filter(([, items]) => items.length);
    const half = halved(has.map(([, items]) => items));
    all.replaceChildren(...has.map(([kind, items], n) => shelf(kind, items, half[n], boards, of)));
  };
  //: A note's row in the list is its name, then its words: the app draws both as one.
  const named = (name) => {
    const card = name.closest(".library-card");
    card.dataset.named = "";
    const said = name.lastElementChild || name;
    const [first, ...rest] = said.textContent.split(" · ");
    if (!rest.length || first.length < 3) return;
    let more = card.querySelector(":scope > .library-card-preview");
    if (!more) {
      more = blend.el("p", "library-card-preview");
      card.querySelector(":scope > .library-card-top").after(more);
      card.classList.remove("library-card-bare", "library-card-whole");
    }
    more.prepend(rest.join(" · ").replace(/…$/, "") + " ");
    said.textContent = first;
  };
  //: How many there are of each kind stands beside its name, as in every other list of the app.
  const counted = () => {
    $("library-filters").closest(".blend-side")?.classList.toggle("has-kind", libraryKind !== "all" && $("library-subtab-all").classList.contains("active"));
    //: A kind chosen from another page (Chat's All in Library) is named as one pressed here is.
    if (counted.kind !== libraryKind) (counted.kind = libraryKind), blend.shell.place?.();
    const chips = $("library-filters");
    const many = (kind) => Number(chips.querySelector(`[data-kind="${kind}"] > .library-chip-count`)?.textContent.replace(/\D/g, "") || 0);
    for (const [kinds, , part] of SHELVES) if (part) $(`library-subtab-${part}`).dataset.count = kinds.reduce((n, kind) => n + many(kind), 0) || "";
    apiJson("/skills", { cacheMs: 60_000, silent: true }).then((all) => ($("library-subtab-skills").dataset.count = all.skills?.length || ""), () => {});
    apiJson("/contacts", { cacheMs: 60_000, silent: true }).then((all) => ($("library-subtab-contacts").dataset.count = (all.contacts || all).length || ""), () => {});
    $("library-subtab-all").dataset.count = many("all") || "";
  };
  blend.library = () => {
    counted();
    blend.shelves();
    for (const id of ["library-grid", "library-docs-list", "library-boards-grid"]) dress($(id));
    $("library-grid").querySelectorAll(".library-note:not([data-named]) > .library-card-top > .library-card-title").forEach(named);
  };
  Object.assign(blend.library, { counted });
  //: **A page beside its words: each side holds its own tools.** What is done to the picture stands at its foot, what is done
  //: to the words over them, and the files' button before the name. Narrower than two columns, the app's own one row is right.
  blend.reader = () => {
    const dock = $("ocr-dock");
    if (!dock) return;
    const two = blend.reader.two.matches;
    const card = dock.closest(".ocr-card");
    if (card.classList.contains("is-two") === two) return;
    card.classList.toggle("is-two", two);
    const view = card.querySelector(".ocr-view-group");
    const top = card.querySelector(".ocr-head-top");
    for (const el of view.children) el.classList.remove("is-folded");
    delete dock.dataset.fitKey;
    if (two) {
      top.prepend($("ocr-files"));
      view.append($("ocr-pager"));
      $("ocr-page-pane").after(view);
      card.querySelector(".ocr-text").prepend(dock);
    } else {
      view.prepend($("ocr-files"));
      top.querySelector(".ocr-headline").after($("ocr-pager"));
      dock.prepend(view);
      $("ocr-help").after(dock);
    }
  };
  blend.reader.two = window.matchMedia("(min-width: 1100px)");
  blend.reader.two.addEventListener("change", () => blend.reader());
})();
