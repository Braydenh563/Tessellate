// search-kinds.js: the Find anything helpers for the kinds beyond notes (L-general-177 to 179): a picture's
// thumbnail, the kind chip's word, and the chat opener, read through `finderState.kinds`. Split out of search.js (the 800-line bar, LEDGER L624);
// the `search` bundle loads it after search.js, which calls these at run time.

(() => {
  //: A picture shows itself (L-general-178): the route sends `thumb` for images only.
  function thumb(hit) {
    const thumb = document.createElement("img");
    thumb.className = "finder-row-thumb";
    thumb.src = mediaSrc(hit.thumb);
    thumb.alt = "";
    thumb.loading = "lazy";
    thumb.addEventListener("error", async () => (await keptAsLockedPicture(thumb)) || thumb.remove());
    return thumb;
  }

  //: The kind chip's word: the row's own ("Spreadsheet", "PDF", "Python") when the route sent one,
  //: else the kind's, capitalised; "" for a kind the box does not know.
  function kindWord(hit, names) {
    const kind = names[hit.kind];
    if (!kind) return "";
    return hit.type || kind.one.charAt(0).toUpperCase() + kind.one.slice(1);
  }

  //: The chat opener: an Ask turn where a live answer renders, the Ask section of Notes (`viewAskHistoryTurn`,
  //: ask-history.js); a chat in Chat.
  function openChat(hit) {
    if (hit.source === "ask_turns") {
      switchTab("notes");
      showNotesSection("ask");
      viewAskHistoryTurn(hit.id);
    } else {
      //: L562: the index holds one row per chat, so the hit cannot say which turn matched. The chat opens, then
      //: the first bubble holding a typed word is rung and scrolled to (`flashRevealed`), as a note hit marks its words.
      switchTab("chat");
      openConversation(hit.id).then(() => {
        const terms = finderState.terms().map((term) => term.toLowerCase());
        const bubbles = [...(document.getElementById("chat-messages")?.children || [])];
        const turn = terms.length && bubbles.find((bubble) => terms.some((term) => (bubble.textContent || "").toLowerCase().includes(term)));
        if (!turn) return;
        openConversation.earlier.show(turn);
        flashRevealed(turn);
      });
    }
  }
  //: A saved snippet opens on the snippet (L-general-184): its name, language and code in a dialog, read from the
  //: snippets list by id, not only the Library tab. A snippet binned since falls back to the Library.
  async function openSnippet(hit) {
    let item = null;
    try {
      item = (await apiJson("/code-snippets?limit=2000", { silent: true })).items.find((row) => row.id === hit.id);
    } catch { /* the Library is the fallback */ }
    if (!item) return switchTab("library");
    await ensureModule("libraryList");
    return showDetailDialog(`${item.name} (${item.payload?.language || "txt"})`, item.payload?.code || "");
  }

  //: A saved search runs in Find anything again; a saved filter narrows the Notes list, as its chip there does (L-general-183).
  function openView(hit) {
    if (hit.source === "saved_finds") return openFinder(hit.snippet, { kind: "" });
    switchTab("notes");
    showNotesSection("browse");
    $("note-search").value = hit.snippet;
    noteSearch = hit.snippet;
    renderEntries();
    return refreshNoteSearchWhy();
  }

  //: The empty-results offer to drop the kind chip and search every kind.
  function kindOffer() {
    if (!finderKind) return null;
    return {
      label: "ph:funnel-simple Search every kind",
      run: () => {
        finderKind = "";
        finderSearch();
      },
    };
  }

  //: **What a row drags as** (the owner 2026-12-13, "why can I drag files in the find anything but nothing else"): the
  //: `kind:id` a drop target knows (`OBJ_KINDS`, obj-ref.js), so every kind the app can take a drop of carries the one
  //: handle the Library's cards do. A code file, a study set and a meeting are a document and a note; a snippet, a chat,
  //: an action, a saved search and the rest have no drop, so they carry nothing.
  const DRAG_AS = { note: "note", document: "document", diagram: "diagram", board: "board", map: "map", image: "image", file: "file", code: "document", study: "document", meeting: "note" };
  //: A picture or a file drags as the table its id is in (L-general-552), as it opens (L-general-551): an attachment and an
  //: upload can share id 1, and one that is no picture is an `upload` (obj-ref.js).
  const DRAG_SOURCE = { attachments: "file", attachment_images: "file", media_images: "image", media: "upload" };
  function dragKey(hit) {
    let kind = hit.source === "snippets" ? null : DRAG_AS[hit.kind];
    if ((kind === "image" || kind === "file") && Object.hasOwn(DRAG_SOURCE, hit.source)) kind = DRAG_SOURCE[hit.source];
    return kind && hit.id != null ? `${kind}:${hit.id}` : null;
  }

  //: The row's two-line preview, or null when it has nothing beyond the title. Opens without the row's own title,
  //: printed twice otherwise (L-chat-959). Moved here whole from `finderRender` (search.js), which calls it.
  function snippetLine(hit) {
    //: A first line written as a heading ("# Harbor launch plan") is the title too, so its marks go before the two are compared.
    let own = (hit.snippet || "").replace(/^#{1,6}\s+/, "");
    //: A long title cut inside a word leaves its last letters ("r)."), which quote nothing; "He purrs." is a line.
    const cut = hit.title && own.startsWith(hit.title) && /^[\s.:]*[a-z\W][^\n]{0,10}$/.test(own.slice(hit.title.length)) && !own.includes("\n");
    //: A one-line note is its own title: nothing is quoted again.
    while (hit.title && own.startsWith(hit.title)) own = own.slice(hit.title.length).replace(/^[\s.:\-\u2013\u2014]+/, "");
    //: A note with no words of its own says what it holds (`holds`, on the list's row).
    const held = ["note", "meeting"].includes(hit.kind) && !noteSays(own, hit.title || "") && allEntries.find((e) => e.id === hit.id)?.holds;
    if (held) own = held;
    else if (!own || hit.snippet === hit.title || cut) return null;
    //: A table is on one line by now, which `previewBlocks` reads by the row: its cells, as every other preview has them.
    if (/\|\s*:?-{2,}:?\s*\|/.test(own)) own = own.replace(/\|\s*:?-{2,}:?\s*(?=\|)/g, "").split("|").map((cell) => cell.trim()).filter(Boolean).join(" · ");
    const snippet = document.createElement("span");
    snippet.className = "finder-row-snippet muted";
    //: **Rendered, not printed** (reported: "in the universal search, inline md isnt rendered or handled"): `textContent`
    //: on a note's text prints its asterisks. `compact`, as this is a two-line preview; wiki links are unwrapped first
    //: because `renderInlineMarkdown` is inline-only. Block markers go too (a heading's `##` lands mid-line in a snippet).
    renderInlineMarkdown(
      snippet,
      own
        .slice(0, 200)
        .replace(wikiLinks.shown, "$1")
        .replace(/(^|\s)#{1,6}\s+/g, "$1")
        .replace(/(^|\s)>\s+/g, "$1"),
      hit.matched || null,
      true
    );
    return snippet;
  }

  //: Nothing matched: the words typed can be the thing itself, as the [[ list offers. Not for a filter (`tag:x`, `>`).
  function makeOffer(box, query) {
    const wanted = query.replace(/["\u201c\u201d]/g, "").trim();
    if (!wanted || wanted.length > 120 || /^[#>]|\b[a-z]+:/i.test(wanted)) return;
    const make = smallButton("ph:plus Create note", `Start a note called \u201c${wanted}\u201d`, async () => {
      const made = await offerToCreateWikiTarget.make("note", wanted);
      if (!made) return;
      closeFinder();
      flashEntry(made.id);
    });
    make.classList.add("finder-nothing-make");
    box.append(make);
  }

  finderState.kinds = { snippetLine, thumb, kindWord, openChat, openSnippet, openView, kindOffer, dragKey, makeOffer };
})();

(() => {
  //: **A chip counts what this search found, not what the index holds.** `body.counts` is the index's size per kind (the
  //: route says so), and beside "3 results" a chip reading "Notes 46" was read as 46 matches. Counted from an unfiltered
  //: page of hits. A kind the index holds none of stays a zero either way.
  let counted = {};
  function tally(query, body) {
    if (!body) return;
    const hits = body.hits || [];
    //: Past the first page the route counts every kind the search reaches (`found`), so a kind's chip is not capped at one page (L-chat-1605).
    const found = hits.length && !body.more ? {} : { ...(body.found || {}) };
    if (!body.more) for (const hit of hits) found[hit.kind] = (found[hit.kind] || 0) + 1;
    for (const [kind, total] of Object.entries(body.counts || {})) {
      if (!total) found[kind] = 0;
    }
    finderCounts = found;
    counted = { query, found };
  }

  //: Words typed while a kind is chosen are counted over every kind too: the chips kept the last unfiltered search's
  //: numbers, so ten notes were listed under "Notes 0" and More greyed kinds that matched.
  function wholeFor(query, kindParam, url) {
    return kindParam && !(counted.query === query && counted.found === finderCounts) ? apiJson(url, { silent: true }).catch(() => null) : null;
  }

  //: A kind another page asked for (the editor's Ctrl+Shift+F, "find ..." in the palette) is that opening's own: the next
  //: plain one searches everything again. A chip the person pressed stays pressed.
  let lent = false;
  function openKind(asked) {
    const was = lent;
    lent = Boolean(asked);
    return asked ?? (was ? "" : finderKind);
  }

  Object.assign(finderState.kinds, { tally, wholeFor, openKind, picked: () => { lent = false; } });
})();
// search-filters.js: Find anything's kind row (L-chat-724), out of search.js (the 800-line bar, LEDGER L624).
// One row that never wraps and never scrolls: Everything, then the kinds this query found, most first with the count on
// each, as many as fit; the rest are in a "More" menu (counts shown, kinds with no match greyed at its end). With no
// query the row holds the kinds used most. The `search` bundle loads it after search.js, which calls `finderState.filters`.

(() => {
  const USE_KEY = "finder-kind-use";
  //: With no query there is nothing to rank by, so the row shows the five kinds this person reaches for most.
  const EMPTY_SHOWN = 5;
  let moreWrap = null;
  let moreSig = "";
  //: A count from a ranking that filled its pool is a floor (L-search-10650).
  const atLeast = (count) => (finderState.capped && count ? `${count}+` : count);

  function kindUse() {
    return prefs.json(USE_KEY, {});
  }
  //: What a press on a kind teaches the empty row: counted when a kind is chosen, never when it is cleared.
  function noteUse(key) {
    const use = kindUse();
    use[key] = (use[key] || 0) + 1;
    prefs.setJSON(USE_KEY, use);
  }

  function pick(key) {
    finderKind = finderKind === key ? "" : key;
    finderState.kinds.picked();
    if (finderKind) noteUse(finderKind);
    finderSearch();
  }

  //: The kinds in the order the row reads them: with a query, those with matches by count (ties keep the kinds' own
  //: order), then those without; with none, by how often each was chosen.
  function ranked(query) {
    const spot = (kind) => FINDER_KINDS.indexOf(kind);
    const kinds = FINDER_KINDS.filter((kind) => kind.key !== "action");
    if (!query) {
      const use = kindUse();
      return { matched: kinds.sort((a, b) => (use[b.key] || 0) - (use[a.key] || 0) || spot(a) - spot(b)), none: [] };
    }
    const count = (kind) => finderCounts[kind.key] ?? 0;
    const matched = kinds.filter((kind) => count(kind) > 0).sort((a, b) => count(b) - count(a) || spot(a) - spot(b));
    return { matched, none: kinds.filter((kind) => count(kind) === 0) };
  }

  function chipFor(bar, key) {
    let chip = bar.querySelector(`:scope > [data-kind="${key}"]`);
    if (chip) return chip;
    chip = document.createElement("button");
    chip.type = "button";
    //: `.library-chip`, the app's own interactive filter chip (not `.chip`, a display badge: UI_MODERNISATION_PLAN Phase 2).
    chip.className = "library-chip finder-chip";
    chip.dataset.kind = key;
    chip.addEventListener("click", () => pick(key));
    bar.appendChild(chip);
    return chip;
  }

  //: A chip's words: the kind and, once there is a query, how many it found. Kept quiet at zero (a fact, not a filter).
  function paintChip(chip, kind, query) {
    const label = kind ? kind.many.charAt(0).toUpperCase() + kind.many.slice(1) : "All";
    const count = kind ? finderCounts[kind.key] ?? 0 : null;
    chip.textContent = kind && query && kind.key !== "action" ? `${label} ${atLeast(count)}` : label;
    const key = kind ? kind.key : "";
    chip.classList.toggle("is-zero", Boolean(kind && kind.key !== "action" && query && count === 0 && finderKind !== key));
    //: `aria-pressed` for a screen reader; `.active` paints from the same fact.
    chip.setAttribute("aria-pressed", String(finderKind === key));
    chip.classList.toggle("active", finderKind === key);
    return label;
  }

  //: How many of `fits` (widths in row order) the row holds beside Everything and a More button, the chosen kind
  //: always among them, in the last slot when it was not already inside.
  function visibleKeys(order, widths, room, chosen) {
    const { gap, everything, more, avail } = room;
    const total = order.reduce((sum, key) => sum + gap + widths.get(key), everything);
    if (total <= avail && order.length === room.all) return order;
    let used = everything + gap + more;
    const keep = [];
    for (const key of order) {
      if (used + gap + widths.get(key) > avail) break;
      used += gap + widths.get(key);
      keep.push(key);
    }
    if (!chosen || keep.includes(chosen) || !order.includes(chosen)) return keep;
    //: Chosen from More: it takes the last visible slot, the others give way for it.
    const others = order.filter((key) => key !== chosen);
    let left = everything + gap + more + gap + widths.get(chosen);
    const fit = [];
    for (const key of others) {
      if (left + gap + widths.get(key) > avail) break;
      left += gap + widths.get(key);
      fit.push(key);
    }
    return [...fit, chosen];
  }

  function moreItems(hidden, query) {
    const byKey = Object.fromEntries(FINDER_KINDS.map((kind) => [kind.key, kind]));
    return hidden.map((key, index) => {
      const kind = byKey[key];
      const count = finderCounts[key] ?? 0;
      const none = Boolean(query && count === 0);
      const word = kind.many.charAt(0).toUpperCase() + kind.many.slice(1);
      return {
        label: `${kind.icon} ${query ? `${word} ${atLeast(count)}` : word}`,
        title: query ? `${finderState.capped ? "At least " : ""}${nounCount(count, kind.one)} for this search` : `Only ${kind.many}`,
        run: () => pick(key),
        //: Kinds with nothing found sit after the others, set off by a hairline, and are muted (`run` still answers "No x hold ...").
        group: none ? "none" : "found",
        disabled: none,
        radio: true,
        current: finderKind === key,
        index,
      };
    });
  }

  function paintMore(bar, hidden, query) {
    const sig = hidden.map((key) => `${key}:${query ? finderCounts[key] ?? 0 : ""}`).join(",") + `|${finderKind}`;
    if (sig === moreSig && moreWrap?.isConnected) return;
    moreSig = sig;
    const fresh = labelledMenu("More", moreItems(hidden, query), "More kinds", "library-chip finder-chip finder-more");
    if (moreWrap?.isConnected) moreWrap.replaceWith(fresh);
    else bar.appendChild(fresh);
    moreWrap = fresh;
  }

  //: Built once, updated in place: the chip just pressed is the same node afterwards (a rebuilt row reported itself
  //: unpressed and dropped a keyboard user's focus on <body>), so a reorder puts focus back on the kind that had it.
  function render() {
    const bar = document.getElementById("finder-filters");
    if (!bar) return;
    const query = Boolean(finderQuery.trim());
    const { matched, none } = ranked(query);
    const everything = chipFor(bar, "");
    paintChip(everything, null, query);
    const chips = new Map();
    for (const kind of FINDER_KINDS.filter((k) => k.key !== "action")) {
      const chip = chipFor(bar, kind.key);
      paintChip(chip, kind, query);
      chips.set(kind.key, chip);
    }
    const order = [...matched, ...none].map((kind) => kind.key);
    //: Commands stands last, after More, whatever was found.
    const commands = chipFor(bar, "action");
    paintChip(commands, FINDER_KINDS.at(-1), query);
    fit(bar, everything, order, matched.length, chips, query);
    if (!bar.dataset.watched) {
      bar.dataset.watched = "1";
      //: The row's own width is what decides how many fit (the dialog's, less Sort), so a resize re-fits it.
      observeSize(bar, { write: render }, true);
    }
  }

  function fit(bar, everything, order, foundCount, chips, query) {
    //: The candidates: kinds with matches (with no query, the five used most).
    const wantShown = query ? order.slice(0, foundCount) : order.slice(0, EMPTY_SHOWN);
    const chosen = finderKind && order.includes(finderKind) ? finderKind : "";
    //: Shown to be measured: a hidden chip has no width. The More button is made first so its width is the real one.
    for (const key of order) chips.get(key).classList.toggle("hidden", !wantShown.includes(key) && key !== chosen);
    if (!moreWrap?.isConnected) paintMore(bar, order, query);
    moreWrap.classList.remove("hidden");
    const pad = getComputedStyle(bar);
    //: Less its ring room: chips that filled the padding too stood 1px from Sort.
    const avail = bar.clientWidth - parseFloat(pad.paddingLeft) - parseFloat(pad.paddingRight);
    let shown = [...wantShown];
    if (chosen && !shown.includes(chosen)) shown = [...shown, chosen];
    if (avail) {
      const widths = new Map(shown.map((key) => [key, chips.get(key).offsetWidth]));
      const room = {
        gap: parseFloat(pad.columnGap) || 0,
        avail,
        everything: everything.offsetWidth + (parseFloat(pad.columnGap) || 0) + bar.querySelector(':scope > [data-kind="action"]').offsetWidth,
        more: moreWrap.offsetWidth,
        all: order.length,
      };
      shown = visibleKeys(shown, widths, room, chosen);
    }
    const hidden = order.filter((key) => !shown.includes(key));
    for (const key of order) chips.get(key).classList.toggle("hidden", !shown.includes(key));
    //: Row order: Everything, the visible kinds as ranked (a kind chosen from More last), then More.
    const sequence = [everything, ...shown.map((key) => chips.get(key)), ...hidden.map((key) => chips.get(key))];
    const had = document.activeElement?.closest?.("#finder-filters > [data-kind]");
    if (sequence.some((el, i) => bar.children[i] !== el)) {
      for (const el of sequence) bar.insertBefore(el, moreWrap);
      if (had && document.activeElement !== had) had.focus({ preventScroll: true });
    }
    if (hidden.length) paintMore(bar, hidden, query);
    moreWrap.classList.toggle("hidden", !hidden.length);
    const commands = bar.querySelector(':scope > [data-kind="action"]');
    if (bar.lastElementChild !== commands) bar.appendChild(commands);
  }

  finderState.filters = { render };
})();
