// note-cards.js: map chips and previews, the board index, entryItem (the note
// card). Moved out of app.js on 2026-09-26 as one contiguous range (INBOX 426
// cc, docs/roadmap/agent-remaining/appjs-split.md). A classic script sharing
// app.js's globals, loaded in app.js's old order; nothing in an earlier file
// calls into it while the page loads (scratchpad/appjs-map.js --check).

// --- one map chip and one map preview, used everywhere ----------------------
//
//: MINDMAP_PLAN.md §5 item 12, and the sentence in it that is the whole
//: reason this exists: *"One `mapChip()` and one `mapPreview()`, used by all
//: of them: the app's recurring failure is the same object drawn five
//: ways."*
//:
//: It had already happened twice before this was written. The Library's board
//: card (`renderLibraryBoardsGallery`, whiteboard.js) drew the minimap with
//: edges, labels, a sketch squiggle and an edge-aware label side; the
//: dashboard's boards widget (`dashBoardThumb`, dashboard.js) drew the *same*
//: `preview_items` at a different scale with **no edges at all**, so the one
//: fact that distinguishes a map from a board was missing from one of the two
//: places a map appears. Neither was wrong on its own; they were two opinions
//: of one picture.
//:
//: Lives in app.js because five files draw these, whiteboard.js, dashboard.js,
//: the timeline and the note renderer here, and the chat transcript, and
//: app.js is the one loaded before all of them (see index.html's script
//: order).

//: A miniature of what is on a board (map-preview.js draws it: lazy, for the boot
//: gzip ratchet). The svg comes back empty at once, so every caller can class and
//: place it, and the drawing lands in it when the file is in (a microtask later
//: once it is). An empty board draws the empty state there, not nothing.
function mapPreview(board, { size = "card", crop = 0 } = {}) {
  //: `crop`: the window aspect a map taller than it is cropped to around its root (L778); drawn, never the stored raster.
  const cropped = crop > 0 && board?.type === "map" && board.preview_aspect < crop;
  //: The stored thumbnail (board-raster.js, lazy) when this board has a current one.
  if (!cropped && board?.thumb_v && window.mapRaster) return mapRaster(board, size);
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  if (cropped) svg.dataset.crop = String(crop);
  svg.setAttribute("class", `board-minimap board-minimap-${size}`);
  svg.setAttribute("aria-hidden", "true");
  mapPreview.queue.push([svg, board, size]);
  if (mapPreview.queue.length === 1) ensureModule("mapPreview").then((ok) => (ok ? mapPreview.drain() : (mapPreview.queue.length = 0)));
  return svg;
}
//: **Drawn a few at a time** (L-world-class-354): every miniature waiting on the lazy file drew in the
//: one task its load ended, 92 to 119ms at 4x CPU at dashboard boot (bootlongtasks.js, 5,000 notes).
//: Now each task draws until 12ms have gone, then yields, so no draw run is a long task on its own.
mapPreview.queue = [];
mapPreview.drain = async () => {
  const queue = mapPreview.queue;
  while (queue.length) {
    const end = performance.now() + 12;
    //: One bad board is logged and skipped, so the queue never sticks with an item in it.
    while (queue.length && performance.now() < end) {
      try {
        mapPreviewDraw(...queue.shift());
      } catch (error) {
        console.error(error);
      }
    }
    if (queue.length) await (globalThis.scheduler?.yield ? scheduler.yield() : new Promise((resolve) => setTimeout(resolve, 0)));
  }
};

//: How many things are on a board, as the sentence a person reads. On a map
//: the objects *are* the nodes, so calling them "images", which every surface
//: did before maps existed, is simply the wrong noun for the only thing on
//: the board.
function mapCountLabel(board) {
  const isMap = board?.type === "map";
  const nodes = board?.node_count || 0;
  //: **Links, not "sketches"** (audit 2026-10-05, UX-06): a concept map of
  //: three cards and two lines read "3 cards · 2 sketches", the storage's
  //: word for what a person drew as connections. `link_count` is how many of
  //: the sketches are connectors; the rest are drawings.
  const links = board?.link_count || 0;
  const sketches = Math.max(0, (board?.sketch_count || 0) - links);
  const objects = board?.object_count || 0;
  const parts = [];
  if (nodes) parts.push(nounCount(nodes, "card"));
  if (links) parts.push(nounCount(links, "link"));
  if (sketches) parts.push(nounCount(sketches, "drawing"));
  if (objects) {
    //: **"items", not "images", on a board.** `object_count` is
    //: `count(WhiteboardObject)` with no filter on `kind`
    //: (`routes_whiteboard.py`, the `/whiteboard/boards` listing), and a
    //: board's objects are text, images, notes, documents, files and links.
    //: A board seeded with five text boxes read "5 images" in the dashboard
    //: widget and in the Library, which is the same class of wrong noun §5
    //: item 12 fixed for a map's nodes and missed here.
    parts.push(isMap
      ? nounCount(objects, "topic")
      : nounCount(objects, "item"));
  }
  return parts.length ? parts.join(" · ") : isMap ? "Empty map" : "Empty board";
}

//: **A map as a chip**: its icon, its title and how many nodes it holds, and
//: pressing it opens the map. The one control every surface uses to refer to a
//: map in passing: a note body, the timeline, a dashboard row, the chat
//: transcript.
//:
//: A `<button>`, not a link: opening a map is a tab switch plus a board load
//: (`openWhiteboardBoard` does both), not a navigation this app has a URL for.
//: `.map-chip` sits on `.chip`, the app's own recipe, so it inherits the chip
//: height, radius and hover state rather than inventing a fourth pill shape.
//:
//: `board` may be as little as `{id, title}`, the chat transcript has an id
//: and a label and nothing else. The count line is simply omitted then, rather
//: than the chip refusing to draw or claiming "0 nodes".
//:
//: **`interactive: false` draws the same chip as a `<span>` with no handler**,
//: for the one context where the thing around it is already the control: the
//: dashboard's board rows are `role="button"` list items, and a `<button>`
//: inside one is a nested interactive control, two tab stops that do the same
//: thing, which is worse for a keyboard user than no chip at all. The chip is
//: identical to look at either way; only the element and the listener differ.
function mapChip(board, { onOpen = null, count = true, interactive = true } = {}) {
  const chip = document.createElement(interactive ? "button" : "span");
  if (interactive) chip.type = "button";
  chip.className = "chip map-chip";
  const isMap = board?.type !== "board";
  const title = board?.title || "Untitled map";
  setLabel(chip, `${isMap ? "ph:tree-structure" : "ph:squares-four"} ${title}`);
  const known = board && (board.object_count != null || board.node_count != null);
  if (count && known) {
    const meta = document.createElement("span");
    meta.className = "map-chip-count";
    meta.textContent = mapCountLabel(board);
    chip.appendChild(meta);
  }
  chip.title = known
    ? `${title}: ${mapCountLabel(board)}${interactive ? ". Press to open it." : ""}`
    : interactive
      ? `Open “${title}”`
      : title;
  if (interactive) {
    chip.addEventListener("click", (event) => {
      event.stopPropagation();
      if (onOpen) onOpen(board);
      else openWhiteboardBoard(board?.id ?? null);
    });
  }
  return chip;
}

//: Every board the notebook has, by id, for the surfaces that are handed an
//: *entry* id and have to find out whether it is a board.
//:
//: One shared cache rather than a fetch per surface: the timeline paints a
//: hundred dots and the note list paints a chip per wiki link, and neither can
//: afford a request each. `apiJson`'s own `cacheMs` does the de-duplication: 
//: this only holds the id→row index built from it, which is the part that
//: would otherwise be rebuilt per dot.
let mapBoardIndexCache = null;
//: When that cache was last filled. It used to be `apiJson`'s own `cacheMs`
//: doing this, and that stopped working when `GET /whiteboard/boards` became
//: paged: `apiPagedList` walks pages through `api`, which has no read cache,
//: and one first page is not an index of every board anyway. So the eight
//: seconds moved here, onto the thing it was really protecting, which is the
//: index rather than the response.
let mapBoardIndexAt = 0;
//: The walk in flight, if there is one. The eight seconds above only help a
//: caller that arrives after an earlier one has *finished*, and at boot they
//: do not arrive like that: the note list and the agent panel both ask within
//: the same tick, both find an empty cache, and both walk every page of
//: `/whiteboard/boards` (WORLD_CLASS_PLAN A2, measured as the same request
//: twice). A second caller joins the first walk instead.
let mapBoardIndexWalk = null;

//: `force` skips the eight seconds. One caller passes it: a note's board
//: object that could not find its board (`boardEmbedElement`). Eight seconds
//: is the right answer for a chip that is merely decorating a row, and the
//: wrong one for a card that is about to tell somebody their board has been
//: deleted: a board made a moment ago is missing from an index built before
//: it existed, and nothing else ever rebuilds that index (every other caller
//: returns early while it is set). A walk already in flight is still joined
//: rather than doubled.
function loadMapBoardIndex(force = false) {
  if (!force && mapBoardIndexCache && Date.now() - mapBoardIndexAt < 8000) {
    return Promise.resolve(mapBoardIndexCache);
  }
  if (mapBoardIndexWalk) return mapBoardIndexWalk;
  mapBoardIndexWalk = apiPagedList("/whiteboard/boards", 200, { silent: true })
    .catch(() => null)
    .then((rows) => {
      //: The walk failed. The stale index is better than none, and an empty
      //: Map keeps `mapBoardById` and friends synchronous for their callers.
      //: Deliberately not cached as an answer: `mapBoardIndexAt` is untouched,
      //: so the next caller tries again rather than waiting out the eight
      //: seconds on a failure.
      if (!rows) return mapBoardIndexCache || new Map();
      mapBoardIndexAt = Date.now();
      mapBoardIndexCache = new Map(rows.filter((b) => b.id != null).map((b) => [b.id, b]));
      return mapBoardIndexCache;
    })
    .finally(() => {
      mapBoardIndexWalk = null;
    });
  return mapBoardIndexWalk;
}

//: The board behind an entry id, or null, synchronous, because the callers
//: are inside a render loop. Returns null until `loadMapBoardIndex` has run
//: once, which is a surface that has not asked for boards yet rather than an
//: error: it degrades to the plain note rendering it had before.
function mapBoardById(id) {
  return mapBoardIndexCache?.get(id) || null;
}

//: The board whose title is `needle` (already lower-cased), or null.
//:
//: One matcher for the `[[wiki]]` resolver and the editor's `@` picker, so
//: the link the picker inserts and the link the renderer resolves cannot
//: drift apart. A board's own row carries `title` with the `# ` already
//: stripped; the raw `# My map` form is matched too, because that is what
//: the picker inserted before it learned better and those links are in real
//: notes now.
function mapBoardTitled(needle) {
  if (!needle || !mapBoardIndexCache) return null;
  for (const board of mapBoardIndexCache.values()) {
    const title = String(board.title || "").trim().toLowerCase();
    if (!title) continue;
    if (title === needle || `# ${title}` === needle) return board;
  }
  return null;
}

//: Every board the notebook has, newest-looking order preserved from
//: `/whiteboard/boards`, the editor's `@`/`[[` picker's own source. Empty
//: until `loadMapBoardIndex` has run once, which is the same "a surface that
//: has not asked for boards yet" degradation `mapBoardById` documents.
function mapBoardRows() {
  return mapBoardIndexCache ? [...mapBoardIndexCache.values()] : [];
}

//: **Which boards the Library counts** (INBOX 464 (15)): `/whiteboard/boards`
//: always returns the default scratch board (`id: null`), and `/library`
//: lists boards that are notes, which it is not, so Everything said "Boards 1"
//: where Boards & maps said "All 2". The default board is listed when
//: something is on it (its content is reachable only there) and not when it
//: is empty. Every Library view of boards, its counts and the dashboard's
//: widget go through this one predicate.
function libraryListsBoard(board) {
  if (board.id !== null && board.id !== undefined) return true;
  return (board.node_count || 0) + (board.sketch_count || 0) + (board.object_count || 0) > 0;
}

//: ---------------------------------------------------------------------------
//: **Shared by surfaces that are not loaded yet** (WORLD_CLASS_PLAN A1). Five
//: files now arrive on first use rather than at boot (`ensureModule` below),
//: and a `const` in one of them is a *lexical* global: a bare read of it from
//: here throws ReferenceError until that file has run, which no `typeof`
//: guard and no `window.` stub can paper over. Everything in this block was
//: read by app.js's own boot path (the note list) or by `editor.js`, both of
//: which run with no tab open at all, so each one moved here, to the file
//: that is always present, rather than pinning its whole module to boot.
//:
//: None of it is graph, library or document logic: the clamp is the note
//: list's, the size formatter is read by four files, and the page sizes are
//: the paging contract the backend publishes. They were in those files only
//: because that is where the app.js split happened to leave them.

// How much of a linked note's text a link chip shows. Long enough to know
// which note it is, short enough that four of them are a row rather than a
// paragraph: a chip is a signpost, and a signpost with a sentence on it is
// not a signpost. The full text is the chip's tooltip.
//: Raised from 28 (the owner, 2026-09-21: "note text gets cut off at like
//: 2/3 through the note width, I think it should have a bit more width"). A
//: character count rather than a width is what made it look arbitrary: the
//: chip was cut at the same word whether it sat in a 400px column or across
//: a 1900px card, so on a wide card it stopped two thirds of the way along a
//: row that had room to spare. The chips wrap, so a longer label costs a row
//: at worst, never an overflow.
const LINK_CHIP_CHARS = 48;

// How much of a note the list shows before clamping it: a note list is an
// index you scan, so the preview only needs enough to recognise the note.
// Raised again (INBOX 473, "increase the amount of lines or characters"): the
// clamp is `--note-preview-lines` (4, 3 compact, 5 spacious; the CSS holds
// it), and a note of more than three text lines is a candidate for it. The
// settle pass below takes "Show more" back off any note that fits.
const LONG_NOTE_CHARS = 280;
const LONG_NOTE_LINES = 3;
// Which notes the user has opened out, for this session. Not persisted: it is
// a reading position, not a preference.
const expandedNotes = new Set();

//: **"Show more" is offered for text that is clipped, measured** (INBOX 678,
//: the owner: "this note has show more but it doesnt have any text cut off").
//: The character count in `entryItem` decides which notes *might* be too
//: tall; only a measurement can say, because that depends on the width. The
//: clamp goes on optimistically and this takes it back off wherever the note
//: fits. It was one `requestAnimationFrame` after the card was built, plus a
//: settle pass on the threaded render only: a card built while its sub-tab
//: was hidden (every size 0) or appended in a later chunk (not yet in the
//: document) kept its "Show more", and a search or sort never settled at
//: all. A ResizeObserver answers when the text first has a size, whenever
//: that is (shown, scrolled into a `content-visibility` window, a chunk
//: landing) and again when the width changes, and a removed card leaves it.
const noteClampFit = new ResizeObserver((seen) => {
  //: Whether the whole of a trimmed note may fit its clamp: the height its preview takes, scaled by the words still
  //: to come (`word_count` is the whole note's, counted by the server before the cut), against the clamp's lines.
  function noteWholeMayFit(target) {
    const style = getComputedStyle(target);
    const room = parseFloat(style.lineHeight) * Number(style.getPropertyValue("--note-preview-lines"));
    const shown = target.textContent.trim().split(/\s+/).length;
    return room > 0 && target.scrollHeight * (target.wholeWords / Math.max(1, shown)) <= room * 1.25;
  }

  //: Every read first, then the writes: an unclip between two cards' reads made each next read a forced layout.
  const fits = [];
  for (const { target } of seen) {
    if (!target.isConnected) noteClampFit.unobserve(target);
    else if (target.clientHeight && target.classList.contains("entry-clamped") && target.scrollHeight <= target.clientHeight + 2) fits.push([target, target.wholeWords ? noteWholeMayFit(target) : null]);
  }
  //: A trimmed preview that fits says nothing about the whole note (L-chat-710): the whole is read and measured
  //: when it may fit, and a really long note keeps its toggle without a read.
  for (const [target, whole] of fits) whole === null ? target.unclip() : whole ? target.fillWhole() : noteClampFit.unobserve(target);
});

//: Measure a card again after its text or its fold changed: a ResizeObserver only speaks on a change of size.
function noteClampRefit(content) {
  noteClampFit.unobserve(content);
  noteClampFit.observe(content);
}




//: The page size each of those lists is asked for, matching the server's own
//: default (routes_documents.DOCUMENTS_PAGE_SIZE and routes_files
//: .MEDIA_PAGE_SIZE): one request for any realistic notebook, more only when
//: there genuinely is more.
const DOCUMENTS_PAGE_SIZE = 200;
const MEDIA_PAGE_SIZE = 200;

// One entry card, shared by the browse list, chat results, and the bin.
// "2 hours ago" style, with the exact date kept for the hover tooltip
// (Wave J). Anything older than a week just shows the date.

let notesSpanMemo = { list: null, many: false };

//: **A note's details line is one line** (INBOX 455 (1), the owner: "note
//: metadata wraps now and needs a better redesign"). Measured at 1100 before:
//: six of ten seeded cards wrapped, and the time sat on a line of its own on
//: some and beside the facts on others. The line is `nowrap`; what does not
//: fit folds, from the end, into one "+N" chip: suggestions first, then tags.
//: The other facts ellipsise if it is still too long (a component file (08-consistency.css until UI plan 13b)).
//: Every line on a resize is reset in one pass, read in one layout and folded
//: in a third, so a list of a hundred cards costs two layouts, not a hundred.
//: The observer's own box says what a read would: a width of 0 is a row not drawn yet (it reports again when
//: drawn), and the width a line was last fitted at needs no refit. The fit itself waits for a timer past the
//: frame, all lines in one pass: inside the callback, while the row window was building rows, `checkVisibility`
//: and then the width reads each paid a whole style pass, 476 ms in ten wheel steps at 4x CPU
//: (L-ui-modernisation-334).
const noteMetaFitWidth = new WeakMap();
const noteMetaFitDue = new Set();
const noteMetaFit = new ResizeObserver((seen) => {
  for (const { target, contentRect: { width } } of seen) {
    //: A line still measuring was never fitted (its list hid before the fit): shown again, it is fitted then.
    if (!width || (noteMetaFitWidth.get(target) === width && !target.classList.contains("is-measuring"))) continue;
    noteMetaFitWidth.set(target, width);
    if (noteMetaFitDue.size === 0) afterFrames(() => setTimeout(fitNoteMetasDue), 1);
    noteMetaFitDue.add(target);
  }
});
//: **A line is born measuring** (L-general-508): built in the state the fit measures in (`is-measuring`, every tag
//: shown, the "+N" counting them all but not seen), so its first fit reads the frame's own layout and writes once.
//: Reset first, as a refit is, every fit in a 30-step wheel forced a layout of the rows the window had just built
//: (28 to 38 fits, 726 to 1,228 ms at 4x CPU). A line with no "+N" is never fitted, so it is born as it is drawn,
//: and so is a phone's: it wraps rather than folds (L-ui-modernisation-439), so it is never over as drawn.
noteMetaFit.observe = (meta) => {
  const more = meta.querySelector(":scope > .note-meta-more");
  if (more && !noteMetaFitWidth.has(meta) && !matchMedia("(max-width: 599.98px)").matches) {
    const folds = meta.querySelectorAll(":scope > :is([data-tag], [data-offer])").length;
    more.hidden = !folds;
    more.firstChild.textContent = `+${folds}`;
    more.style.visibility = "hidden";
    meta.classList.add("is-measuring");
  }
  ResizeObserver.prototype.observe.call(noteMetaFit, meta);
};
//: What sizes a chip besides its words: the window, the fonts, the root's look and density, the list's view.
noteMetaFit.key = () => {
  const root = document.documentElement;
  return [innerWidth, document.fonts?.status, ...[...root.attributes].map((a) => (a.name === "data-scrolling" ? "" : `${a.name}=${a.value}`))].join("|");
};
//: The line's words but the "+N", which the fit itself rewrites.
noteMetaFit.text = (meta, more) => [...meta.children].map((el) => (el === more ? "" : el.textContent)).join("\u0001");
//: Every width the fit asks of a line, read once in the state it measures in (every tag shown, the "+N" counting them).
//: A line's kept fit is good while the sizing key, its card's view and its words are the same (L-general-1114).
noteMetaFit.keyOf = (meta, key) => key + meta.parentElement?.parentElement?.className;
noteMetaFit.keptFor = (meta, more, key) => meta.fitKept?.key === noteMetaFit.keyOf(meta, key) && meta.fitKept.text === noteMetaFit.text(meta, more) && meta.fitKept;
//: A replayed line folds as it already shows: its tags, its " · edited" and its worded facts are as kept.
noteMetaFit.asWas = ({ folds, fold, icons, kept, edited }, iconNow) => folds.every((el) => el.hidden === fold.includes(el))
  && (!kept.edited || kept.edited.hidden === (edited === kept.edited))
  && iconNow.length === icons.length && icons.every((el) => iconNow.includes(el));
noteMetaFit.measure = (line, right, before) => {
  const { meta, more, folds } = line;
  const fitAt = meta.clientWidth;
  const scroll = meta.scrollWidth;
  const end = right([...meta.querySelectorAll(":scope > .chip")].at(-1) || more) - meta.getBoundingClientRect().left;
  const edited = meta.querySelector(":scope > .entry-date > .entry-edited");
  const first = meta.querySelector(":scope > .hashtag");
  const gap = (el) => el.getBoundingClientRect().left - before(el);
  //: The "+N" is never one of them: its words are all it has, and folded it was a blank square (the owner, 2026-12-14).
  //: Still too long (a phone, with its ⋯ on the line): the facts after
  //: the tags keep their icon and lose their words, the words on the
  //: title, from the end; the low-score warning goes last.
  //: Ask's match reason folds last too (INBOX 728): an icon-only "70%
  //: similar" beside a worded one read as two different facts.
  //: The "Tag with Atlas" offer is an action named by its words (INBOX
  //: 292): a gallery card folded it to a lone sparkle beside a worded
  //: "Untagged" (L-ui-modernisation-414), so the status folds first.
  const isLast = (text) => text.parentElement.matches(".review, .result-reason-chip, .untagged-ai");
  const words = [...meta.querySelectorAll(":scope > .chip:not(.category, .filing-sure, [data-tag], [data-offer], .note-meta-more) > .ph-text")]
    .reverse().sort((x, y) => isLast(x) - isLast(y));
  //: The category folds to its dot after every other fact and before those last ones: on a 273px card the offer
  //: could not keep its words otherwise (L-ui-modernisation-454); its aria-label survives (below).
  const lastAt = words.findIndex(isLast);
  words.splice(lastAt < 0 ? words.length : lastAt, 0, ...[...meta.querySelectorAll(":scope > .chip.category > .ph-text")].reverse());
  return {
    fitAt,
    natural: scroll > fitAt ? scroll : end > fitAt - 12 ? end : null,
    edited,
    editedWidth: edited?.getBoundingClientRect().width ?? 0,
    spans: folds.map((el) => right(el) - before(el)),
    first,
    gap: first && folds.length ? gap(first) - gap(more) : 0,
    words: words.map((text) => [text, right(text) - before(text)]),
  };
};
//: What folds at `width`: the line's `fold`, `icons` and `edited`.
noteMetaFit.decide = (line, kept, width) => {
  //: 12px spare: the end padding is not in the overflow, and folding moves the gaps left by a few px. Without
  //: it a gallery line, which may wrap, dropped a lone "+" onto a second row.
  let over = kept.natural + 12 - width;
  line.fold = [];
  line.icons = [];
  //: The time's " · edited" goes first, on any width (the phone's rule, UX-13):
  //: its title says it too. Kept, it cost the Atlas offer its words in a 362px
  //: line 4px over (tagoffer.js in CI, where system-ui is DejaVu Sans).
  line.edited = over > 0 ? kept.edited : null;
  if (line.edited) over -= kept.editedWidth;
  for (let i = line.folds.length - 1; i >= 0 && over > 0; i--) {
    over -= kept.spans[i];
    line.fold.push(line.folds[i]);
  }
  //: With every tag gone the "+N" stands alone, a group's gap from the
  //: score rather than a tag's from the tag before it.
  if (kept.first && line.fold.includes(kept.first)) over += kept.gap;
  //: On a phone the line wraps, so a fact keeps its words: as bare icons (a dot, a glyph, three circles) they
  //: named nothing (audit 1222 c2). Tags still fold into the "+N". Under a finger "+ Tag" keeps its word too: it
  //: is no wider than the 44px its icon alone takes.
  if (matchMedia("(max-width: 599.98px)").matches) return line;
  const keep = matchMedia("(max-width: 819.98px), (pointer: coarse)").matches ? ".tag-add" : "";
  for (const [text, w] of kept.words) {
    if (over <= 0) break;
    if (keep && text.parentElement.matches(keep)) continue;
    over -= w;
    line.icons.push(text.parentElement);
  }
  return line;
};
function fitNoteMetasDue() {
  const due = [...noteMetaFitDue];
  noteMetaFitDue.clear();
  fitNoteMetas(due);
}
//: The icon font landing changes a chip's width but not the line's.
document.fonts?.addEventListener("loadingdone", () => fitNoteMetas([...document.querySelectorAll(".note-meta")]));

function fitNoteMetas(metas) {
  if (!metas.length) return;
  const drawn = [];
  for (const meta of metas) {
    const more = meta.querySelector(":scope > .note-meta-more");
    if (!meta.isConnected) noteMetaFit.unobserve(meta);
    else if (!more) continue;
    //: A card a window off screen is not laid out (`content-visibility`,
    //: 07-whiteboard-misc.css), and measuring it lays it out alone: 60 of
    //: them cost 90ms. It is fitted when it is drawn.
    else if (!meta.checkVisibility({ contentVisibilityAuto: true })) {
      const row = meta.closest("li");
      if (row && !row.metaWait) {
        row.metaWait = 1;
        //: One shot: it unhooks when the row is drawn, and a fit that finds the row off screen again re-arms it, so
        //: scrolling a fitted row in and out measures nothing (L-ui-modernisation-334).
        const drawnAgain = (event) => {
          if (event.skipped) return;
          row.removeEventListener("contentvisibilityautostatechange", drawnAgain);
          row.metaWait = 0;
          fitNoteMetas([meta]);
        };
        row.addEventListener("contentvisibilityautostatechange", drawnAgain);
      }
    } else drawn.push({ meta, more, folds: [...meta.querySelectorAll(":scope > :is([data-tag], [data-offer])")] });
  }
  const right = (el) => el.getBoundingClientRect().right;
  //: A first child has no left neighbour (a phone resize, seen in the perch
  //: sweep): measure from its parent's left edge instead.
  const before = (el) => (el.previousElementSibling ? right(el.previousElementSibling) : el.parentElement.getBoundingClientRect().left);
  const span = (el) => right(el) - before(el);
  const foldNoun = (fold) => (fold.some((el) => el.dataset.offer) ? nounCount(fold.length, "more suggestion", "more suggestions") : nounCount(fold.length, "more tag", "more tags"));
  //: Most lines fit as drawn: nothing folded, nothing cut, nothing over.
  //: Those are left alone (one shared read), and only the rest are refitted.
  //: A line born measuring is over only by more than its "+N", and one that is not is settled with the writes.
  const born = new Set();
  const settled = [];
  const cut = (meta) => [...meta.querySelectorAll(":scope > .chip > .ph-text")].some((t) => t.scrollWidth > t.clientWidth) || wrapped(meta);
  //: A gallery line may wrap (07-whiteboard-misc.css), so its scrollWidth never exceeds its width: a line fitted before
  //: the icon font landed then took a second row and was never refolded (the filing offer's chips, L-general-604).
  const wrapped = (meta) => {
    const chips = meta.querySelectorAll(":scope > .chip:not([hidden])");
    return chips.length > 1 && chips[chips.length - 1].offsetTop > chips[0].offsetTop + 4;
  };
  //: **A refit replays the line's kept widths** (L-general-1114): its chips do not wrap, so their widths and the line's
  //: own do not change with the card's (kept while its text is the same); a view switch refitted 22 to 41 fitted lines by showing every tag again and
  //: measuring, a forced style and layout of the list (1,075 elements, 152 ms style and 117 ms layout over 6 switches
  //: at 4x). Kept while nothing that sizes a chip changed (`noteMetaFit.key`); a new width is one read.
  const key = noteMetaFit.key();
  const replays = [];
  const lines = drawn.filter((line) => {
    const { meta, more } = line;
    if (!meta.classList.contains("is-measuring")) {
      const kept = noteMetaFit.keptFor(meta, more, key);
      const width = kept && meta.clientWidth;
      if (kept && (kept.natural !== null || width >= kept.fitAt)) return void replays.push(Object.assign(noteMetaFit.decide(line, kept, width), { kept }));
      return meta.scrollWidth > meta.clientWidth
        || meta.querySelector(":scope > :is([data-tag], [data-offer])[hidden], :scope > .is-icon, :scope > .entry-date > .entry-edited[hidden]") || cut(meta);
    }
    born.add(meta);
    if (meta.scrollWidth - (more.hidden ? 0 : span(more)) > meta.clientWidth) return true;
    settled.push({ meta, more, fits: true });
    return false;
  });
  for (const { meta, more, folds } of lines) {
    if (born.has(meta)) continue;
    for (const el of folds) el.hidden = false;
    const edited = meta.querySelector(":scope > .entry-date > .entry-edited");
    if (edited) edited.hidden = false;
    for (const el of meta.querySelectorAll(":scope > .is-icon")) el.classList.remove("is-icon");
    more.hidden = !folds.length;
    more.firstChild.textContent = `+${folds.length}`;
    meta.classList.add("is-measuring");
  }
  for (const line of lines) {
    const kept = noteMetaFit.measure(line, right, before);
    line.meta.fitKept = Object.assign(kept, { key: noteMetaFit.keyOf(line.meta, key), text: noteMetaFit.text(line.meta, line.more) });
    noteMetaFit.decide(line, kept, kept.fitAt);
  }
  //: A replay writes only what changed: most lines fold as they were, and write nothing.
  for (const line of replays) {
    const { meta, more, folds, fold, icons, kept } = line;
    const iconNow = [...meta.querySelectorAll(":scope > .is-icon")];
    if (noteMetaFit.asWas(line, iconNow)) continue;
    for (const el of folds) if (el.hidden !== fold.includes(el)) el.hidden = fold.includes(el);
    if (kept.edited) kept.edited.hidden = line.edited === kept.edited;
    for (const el of iconNow) if (!icons.includes(el)) el.classList.remove("is-icon");
    lines.push(line);
  }
  for (const line of lines) {
    const { meta, more, fold, icons } = line;
    if (line.edited) line.edited.hidden = true;
    for (const el of fold) el.hidden = true;
    for (const el of icons) {
      el.classList.add("is-icon");
      el.title ||= el.textContent;
      //: Its words are hidden now, so the title alone named it.
      if (el.getAttribute("role") === "button" && !el.matches(".category[aria-label]")) el.setAttribute("aria-label", el.title);
    }
    more.hidden = !fold.length;
    more.firstChild.textContent = `+${fold.length}`;
    more.setAttribute("aria-label", foldNoun(fold));
    more.title = fold.map((el) => (el.dataset.tag ? `#${el.dataset.tag}` : el.offerItem?.name || "")).reverse().join(" ");
    settled.push(line);
  }
  for (const { meta, more, fits } of settled) {
    if (fits) more.hidden = true;
    more.style.visibility = "";
    meta.classList.remove("is-measuring");
  }
}

//: A document is a node of its own (`document:<id>`, routes_graph.py) that the
//: map draws only while its Documents switch is on, so asking for one turns
//: that switch on first, the way the map's own Show switches would.
//: The graph's own half is `graphShowNote` (graph.js, 2026-10-10: the boot
//: script budget); the tab switch loads it first.
async function showNoteInGraph(id, options = {}) {
  await switchTab("graph");
  return graphShowNote(id, options);
}

//: One door into the chat for any object: a note, a document, a board, a
//: file. Named, so the agent's own tools find it.
async function askAtlasAboutThing(kind, name) {
  const label = String(name || "").trim().slice(0, 80) || `this ${kind}`;
  await switchTab("chat");
  const input = $("chat-input");
  if (!input) return;
  input.value = `Tell me about my ${kind} "${label}" and what it connects to.`;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.focus();
}

//: UX-10: only the Notes list's stop card lends its controls to Tab (27
//: notes were 281 stops); tests/test_entry_list_keys_in_fields.py.
function entryCardControls(li, on) {
  for (const write of entryCardControlWrites(li, on)) write();
}
//: Reads first, writes after (L-ui-modernisation-335): `el.tabIndex` forces a style recalc when a write came
//: before it, so a read-write loop over a list's controls cost 179 ms at 4x CPU on opening one note's form.
//: The writes come back as closures for the caller to run once every read is done.
function entryCardControlWrites(li, on) {
  if (li.querySelector("textarea, .cm-editor")) on = true;
  const writes = [];
  for (const el of li.querySelectorAll('button, a[href], summary, input[type="checkbox"], [tabindex="0"]')) {
    if (on && el.dataset.rovingOff !== undefined) {
      const was = el.dataset.rovingOff;
      writes.push(() => {
        if (was) el.setAttribute("tabindex", was);
        else el.removeAttribute("tabindex");
        delete el.dataset.rovingOff;
      });
    } else if (!on && el.dataset.rovingOff === undefined && el.tabIndex >= 0) {
      const was = el.getAttribute("tabindex") || "";
      writes.push(() => {
        el.dataset.rovingOff = was;
        el.tabIndex = -1;
      });
    }
  }
  return writes;
}
function entryListSetStop(items, stop) {
  const writes = [];
  for (const li of items) writes.push(...entryCardControlWrites(li, li === stop));
  for (const li of items) li.tabIndex = li === stop ? 0 : -1;
  for (const write of writes) write();
}

// The `.unlink` "×" spans (detach/remove/dismiss) predate chip()'s own
// keyboard support and never got it retrofitted, mouse-only, same gap
// chip() already closed once this session for the "Go to note" chip.
// Dispatches a real click rather than duplicating each call site's own
// handler, so this stays a one-line addition wherever a `.unlink` span
// already has its click listener attached.
function makeUnlinkAccessible(span) {
  span.setAttribute("role", "button");
  //: A title alone never shows on touch; callers set it first.
  if (span.title) span.setAttribute("aria-label", span.title);
  span.setAttribute("tabindex", "0");
  span.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      span.click();
    }
  });
}

//: **The row's small picture, in one place** (the owner, 2026-12-13: a sketch and a PDF showed none, and it sat before
//: the text on one row and after the title on another). With `li` and `entry` (the card, after every fill, which
//: empties the text): the first picture in the text, else the first picture attachment (a sketch is one), else a glyph
//: tile for the first file, always first in the row's text cell: the title when there is one, the text otherwise.
//: **What a collapsed Notes row shows in place of a table, a code block and a picture** (the owner,
//: 2026-12-13: "I cant even see the images in this collapsed view", and a live table ran a row tall).
//: Called by `renderNoteText` for a card's own text. A block gets a one-line brief ("Table, 3 columns")
//: before it and the first picture a small copy leading the text; both are drawn only by the row
//: (`.entry-md-brief`, `.entry-row-thumb`, 01-forms-settings.css), so a card is unchanged.
function noteRowGlance(content, li, entry) {
  if (li) {
    li.querySelector(".entry-row-thumb")?.remove();
    const inline = content.querySelector(".thumb-wrap > img, img.entry-inline-image");
    const files = entry.attachments || [];
    const file = files.find((a) => a.is_image) || files[0];
    let thumb;
    if (inline || file?.is_image) {
      thumb = Object.assign(document.createElement("img"), { alt: "", loading: "lazy", className: "entry-row-thumb" });
      if (inline) thumb.src = inline.currentSrc || inline.src;
      else attachmentObjectUrl(file).then((src) => (thumb.src = src), () => thumb.remove());
    } else if (file) {
      thumb = Object.assign(document.createElement("span"), { className: "entry-row-thumb is-file" });
      thumb.setAttribute("aria-hidden", "true");
      thumb.append(Object.assign(document.createElement("i"), { className: `ph ${attachmentIconClass(`/files/${file.id}`, file.filename)}` }));
    } else return;
    (li.querySelector(":scope > .entry-title") || content).prepend(thumb);
    return;
  }
  if (!content.classList.contains("entry-content")) return;
  for (const block of content.querySelectorAll(":scope > .entry-md-block")) {
    const table = block.querySelector("table");
    const brief = document.createElement("span");
    brief.className = "entry-md-brief";
    const glyph = Object.assign(document.createElement("i"), { className: `ph ph-${table ? "table" : "code"}` });
    glyph.setAttribute("aria-hidden", "true");
    const lines = (block.querySelector("pre")?.textContent || "").replace(/\n$/, "").split("\n").length;
    brief.append(glyph, table ? ` Table, ${nounCount(table.rows[0]?.cells.length || 0, "column")}` : ` Code, ${nounCount(lines, "line")}`);
    block.before(brief);
  }
}
