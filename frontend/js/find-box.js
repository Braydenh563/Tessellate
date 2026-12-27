// find-box.js: the Find box's rows, its keys and what a row does (L-general-8506). search.js asks the notebook and
// opens the box; app-palette.js matches the commands; find-order.js orders the two; this file draws the answer.
// The `search` bundle loads it after search.js.

(() => {
  //: Rows drawn at once; more as the lit row or the scroll nears the end (108 commands at rest were +599 nodes).
  const DRAWN = 30;

  //: The rows for what is typed. At rest the app's own list, with the searches run before after the recent commands.
  function rowsFor(query) {
    const sort = document.getElementById("finder-sort")?.value || "best";
    const commands = (finderKind && finderKind !== "action") || !window.paletteFind ? [] : paletteFind(query);
    const hits = finderKind === "action" || query.startsWith(">") ? [] : finderSorted();
    const rows = findOrder(query, commands, hits, { kind: finderKind, all: finderState.all || sort !== "best", total: finderState.total, names: finderState.names });
    if (!query && !finderKind && typeof searchRecent !== "undefined") {
      const recent = searchRecent.load("notes").slice(0, 4)
        .map((text) => ({ kind: "action", section: "Recent searches", label: `ph:clock-counter-clockwise ${text}`, stay: true, run: () => finderUse(text) }));
      rows.splice(rows.findLastIndex((row) => row.section === "Recent") + 1, 0, ...recent);
    }
    //: What the box already offers as buttons of its own (`data-says`) is not a row as well.
    const said = (finderOverlay().dataset.says || "").split(" ");
    return rows.filter((row) => !said.includes(row.special || row.does));
  }

  //: The rows the box writes itself (find-order.js `special`): what each says and does.
  function special(row) {
    const q = row.query;
    if (row.special === "room") {
      //: A page already kept under these words is offered before one that would be made by looking.
      const kept = findOrder.kept(q, finderState.names || []);
      const name = kept || q;
      return { label: `ph:door-open Everything about ${kept || `“${q}”`}`, about: "Its own page: notes, tasks and what is new.", run: () => openRoom(name) };
    }
    if (row.special === "all") return { label: `ph:list-magnifying-glass Show ${finderState.capped ? "the best" : "all"} ${row.total.toLocaleString()}`, stay: true, run: showAll };
    if (row.special === "new") {
      return {
        label: `ph:plus New note called “${q}”`,
        about: "Start writing",
        keys: chordLabel("Ctrl+Enter"),
        //: The stand-in (first use) answers a promise; the window is filled once it is drawn, as quickadd.js does.
        run: async () => {
          await openQuickNote();
          setTimeout(() => {
            const box = $("quick-note-text");
            box.value = `${q}\n\n`;
            box.dispatchEvent(new Event("input", { bubbles: true }));
            box.focus();
          }, 60);
        },
      };
    }
    return {
      label: `ph:chat-circle Ask Atlas about “${q}”`,
      about: "Answered from your notes",
      keys: chordLabel("Alt+Enter"),
      run: async () => {
        await switchTab("chat");
        sendChatMessage(/\?$/.test(q) ? q : `What do my notes say about “${q}”?`);
      },
    };
  }

  //: "All" means the rows the count names, so the later pages are asked for too (L-general-10653).
  async function showAll() {
    finderState.all = true;
    finderRender();
    const asked = `${finderKind} ${finderQuery}`;
    while (finderState.more && asked === `${finderKind} ${finderQuery}`) {
      const held = finderHits.length;
      await finderSearch(true);
      if (finderHits.length === held) break;
    }
  }

  const make = (tag, className, text) => Object.assign(document.createElement(tag), { className, textContent: text || "" });

  //: A command, a place or one of the box's own rows: its glyph and name, its key, one line of what it does.
  function commandRow(row, abouts) {
    const parts = window.paletteRowParts(row.special ? { ...row, ...special(row) } : row, abouts);
    const button = make("button", `finder-row${row.special ? " finder-offer" : ""}`);
    button.type = "button";
    const head = make("span", "finder-row-head");
    const title = make("span", "finder-row-title");
    const icon = parts.face || make("i", `ph ph-${parts.icon.replace(/^ph-/, "")}`);
    icon.setAttribute("aria-hidden", "true");
    icon.classList.add("ph-lead");
    title.append(icon, document.createTextNode(parts.label));
    head.appendChild(title);
    if (parts.keys) head.appendChild(make("kbd", "finder-row-keys", parts.keys));
    button.appendChild(head);
    if (parts.about) button.appendChild(make("span", "finder-row-snippet muted", parts.about));
    if (row.why) button.title = row.why;
    return button;
  }

  //: A thing the person keeps. `names` and `icons` are the kinds'; `oneSpace` drops a "where" every row says.
  function hitRow(hit, names, oneSpace) {
    const row = make("button", "finder-row is-hit");
    row.type = "button";
    //: What a drag or a copy reads the row as (obj-ref.js); a kind that is not an object is skipped there.
    const dragKey = finderState.kinds.dragKey(hit);
    if (dragKey) Object.assign(row.dataset, { obj: dragKey, objTitle: hit.title || "" });
    const head = make("span", "finder-row-head");
    const title = make("span", "finder-row-title");
    //: `setNoteLabel`, not `setLabel`: a hit's title is the thing's own text and can begin with anything, a `#` or a
    //: `1.` included, so it must not go through the markdown renderer joined to an app-written icon token.
    const words = hit.matched?.length ? hit.matched : finderQuery.trim().split(/\s+/).filter((word) => word.length > 2);
    setNoteLabel(title, names[hit.kind]?.icon || "ph:dot", findOrder.title(hit.title || "(untitled)", words), 70, hit.matched);
    head.appendChild(title);
    //: **A kind chip on every row** (decision 46). The display chip, not a control: the row is the control.
    const kindWord = finderState.kinds.kindWord(hit, names);
    if (kindWord) head.appendChild(chip(kindWord, "tag finder-kind"));
    //: A meeting's own day, before when it was written: two of one name are told apart by it.
    if (hit.held) head.appendChild(chip(heldDay(hit.held), "tag finder-kind"));
    if (hit.written) head.appendChild(when(hit));
    row.appendChild(head);
    if (hit.thumb) row.appendChild(finderState.kinds.thumb(hit));
    contextLine(row, hit);
    //: Where it lives (L-general-179) and every reason, for whoever asks with a hover.
    row.title = [oneSpace ? "" : hit.where, ...(hit.explain || [])].filter(Boolean).join(" · ");
    return row;
  }

  //: The second line, one line of context (L-general-8506): the words around the match or after the title, else the
  //: note's category, else nothing. A reason is said only where the match would surprise (find-order.js `why`).
  function contextLine(row, hit) {
    const why = findOrder.why(hit.explain);
    const category = hit.category && hit.category !== "Uncategorised" ? hit.category : "";
    const line = finderState.kinds.snippetLine(hit) || (category ? make("span", "finder-row-snippet muted", category) : null);
    if (why && line) line.prepend(`${why} · `);
    if (line) row.appendChild(line);
    else if (why) row.appendChild(make("span", "finder-why muted", why));
  }

  const heldDay = (held) => clockOptions.day(new Date(held.replace(" ", "T").padEnd(16, "T00:00")), { weekday: "short", day: "numeric", month: "short" });

  //: A day the way the rest of the app writes one ("23 Sept"), not the ISO date the API sends.
  function when({ written, due, done }) {
    const said = findOrder.due({ due, done });
    const el = make("span", `finder-row-when muted text-xs${said?.late ? " is-late" : ""}`);
    const lead = said ? `${said.lead} ` : "";
    //: A due time is an instant: its day is this computer's, not the date in the stored text.
    if (due?.length > 10) written = new Date(due).toLocaleDateString("en-CA");
    const day = /^\d{4}-\d\d-\d\d$/.test(written) ? new Date(`${written}T00:00:00`) : null;
    if (!day || Number.isNaN(day.getTime())) {
      el.textContent = lead + written;
      return el;
    }
    el.textContent = lead + day.toLocaleDateString(undefined, { day: "numeric", month: "short", year: day.getFullYear() === new Date().getFullYear() ? undefined : "numeric" });
    el.title = day.toLocaleDateString(undefined, { dateStyle: "full" });
    return el;
  }

  //: A heading's words: none over the act rows at the top, the category or kind when sorted by category.
  function headingOf(row, byCategory) {
    if (row.section === "top") return row.place ? "Go to" : "";
    if (row.section === "do") return "Do";
    if (row.section !== "notebook") return row.section;
    if (!byCategory || !row.id) return byCategory ? "" : "Your notebook";
    const kind = FINDER_KINDS.find((k) => k.key === row.kind);
    const word = row.kind === "note" ? row.category || "Uncategorised" : kind?.many || row.kind;
    return word.charAt(0).toUpperCase() + word.slice(1);
  }

  //: Draws rows up to `upTo`: a heading whenever its words change, never an option.
  function draw(upTo) {
    const results = document.getElementById("finder-results");
    const { rows, names, abouts, oneSpace, byCategory } = finderState.view;
    for (let index = finderState.view.drawn; index < Math.min(upTo, rows.length); index++) {
      const row = rows[index];
      const heading = headingOf(row, byCategory) || finderState.view.heading;
      if (headingOf(row, byCategory) && heading !== finderState.view.heading) {
        const head = make("div", "finder-group muted", heading);
        head.setAttribute("aria-hidden", "true");
        if (byCategory && row.kind === "note") paintCategoryDot(head, heading);
        results.appendChild(head);
        finderState.view.heading = heading;
      }
      const el = row.kind === "action" ? commandRow(row, abouts) : hitRow(row, names, oneSpace);
      el.setAttribute("role", "option");
      el.setAttribute("aria-selected", "false");
      el.id = `finder-option-${index}`; // the input's aria-activedescendant names it (L-ui-modernisation-357)
      el.dataset.index = String(index);
      results.appendChild(el);
      finderState.view.drawn = index + 1;
    }
  }

  //: Lights one row and names it on the input, which keeps the focus.
  function light(index) {
    const results = document.getElementById("finder-results");
    const input = document.getElementById("finder-input");
    const last = results.querySelector(".finder-row.is-active");
    last?.classList.remove("is-active");
    last?.setAttribute("aria-selected", "false");
    finderState.active = index;
    const row = document.getElementById(`finder-option-${index}`);
    if (!row) return input?.removeAttribute("aria-activedescendant");
    row.classList.add("is-active");
    row.setAttribute("aria-selected", "true");
    input?.setAttribute("aria-activedescendant", row.id);
    return row;
  }

  //: The same row after a redraw: the one the person moved to stays lit; a person who has not moved is on the first.
  const keyOf = (row) => row && `${row.kind}:${row.id ?? row.special ?? row.label}`;

  //: The count line, said aloud when it changes: what was worked out first, then how many, then any notice.
  function said(query, rows, hits) {
    if (!query) return "";
    const notices = [...finderState.notices, finderSealed()].filter(Boolean);
    if (!hits && !rows.some((row) => !row.special)) {
      const nearest = finderState.nearest && !finderState.undated?.query ? ` Maybe you mean “${finderState.nearest}”.` : "";
      return ["Nothing matched.", ...finderState.notices].join(" ") + nearest;
    }
    const shown = rows.filter((row) => !row.special && (!hits || row.section === "notebook")).length;
    const total = hits ? Math.max(finderState.everywhere || finderState.total || 0, finderHits.length) : shown;
    const count = total > shown ? `${shown} of ${total.toLocaleString()}${finderState.capped && !finderState.everywhere ? "+" : ""} results` : nounCount(shown, "result");
    const answer = rows[0]?.group === "Answer" ? `Answer: ${rows[0].why.replace(/\.$/, "")}. ` : "";
    const corrected = finderState.corrected ? `, showing results for “${finderState.corrected}”` : "";
    return `${answer}${count}${corrected}${notices.length ? `. ${notices.join(" ")}` : ""}`;
  }

  //: "Show more results" is an action on the list, not one of its options (axe aria-required-children).
  function more(results, rows) {
    if (!finderState.more || !rows.some((row) => row.section === "notebook") || rows.some((row) => row.special === "all")) return;
    const button = make("button", "ghost small finder-more");
    button.type = "button";
    setLabel(button, "ph:caret-down Show more results");
    button.addEventListener("click", () => finderSearch(true));
    results.after(button);
  }

  //: The kept names, asked for as the box opens (search.js), so a name typed in full finds its page first.
  function wantNames() {
    apiJson("/entities", { silent: true }).then((names) => {
      finderState.names = names;
      finderState.refresh();
    }, () => {});
  }

  //: What the list at rest holds, so a reopen with the same rows draws nothing (L-general-521). Typed words: none.
  function restKey(query, rows) {
    if (query) return "";
    return JSON.stringify([finderKind, rows.map((row) => [keyOf(row), row.label, row.section, row.keys])]);
  }

  //: The kept list, lit from the top again, with this opening's actions behind it.
  function reopened(results, rows) {
    finderState.view.rows = rows;
    finderState.pointer = null;
    light(0);
    results.scrollTop = 0;
  }

  function render() {
    const results = document.getElementById("finder-results");
    const summary = document.getElementById("finder-summary");
    if (!results) return;
    const query = finderQuery.trim();
    const held = finderState.moved ? keyOf(finderState.view?.rows[finderState.active]) : null;
    let rows = rowsFor(query);
    const commandsOnly = finderKind === "action" || query.startsWith(">");
    const hits = commandsOnly ? 0 : finderHits.length;
    //: Nothing of theirs and no command: the box says why, with one way on, over the two rows that start something.
    const nothing = Boolean(query) && !commandsOnly && !hits && !rows.some((row) => !row.special && row.group !== "Nearest");
    if (nothing) rows = rows.filter((row) => row.group !== "Nearest");
    const rest = restKey(query, rows);
    if (rest && rest === finderState.rest && results.childElementCount) {
      reopened(results, rows);
      return pressHeld();
    }
    finderState.rest = rest;
    finderRenderFilters();
    finderState.pointer = null;
    results.replaceChildren();
    results.parentNode.querySelectorAll(":scope > .finder-more, :scope > .finder-nothing").forEach((el) => el.remove());
    finderState.view = {
      rows,
      drawn: 0,
      heading: "",
      names: Object.fromEntries(FINDER_KINDS.map((k) => [k.key, k])),
      abouts: typeof paletteAbouts === "function" ? paletteAbouts() : new Map(),
      //: "In Default space" under every row says nothing when every row says it (L-chat-959).
      oneSpace: finderState.oneSpace(rows.filter((row) => row.section === "notebook")),
      byCategory: document.getElementById("finder-sort")?.value === "category",
    };
    if (nothing) {
      const box = make("div", "finder-nothing");
      results.before(box);
      finderRenderNothing(box);
    }
    finderResultsRole(results, rows.length > 0);
    const at = held ? Math.max(0, rows.findIndex((row) => keyOf(row) === held)) : 0;
    draw(Math.max(DRAWN, at + DRAWN / 2));
    const lit = light(at);
    if (held && lit) scrollTo(lit)();
    else results.scrollTop = 0;
    if (summary) {
      const line = said(query, rows, hits);
      if (summary.textContent !== line) summary.textContent = line;
    }
    //: Sort and the star are about results: they show when there are some (or the words are already saved).
    document.querySelector(".finder-sort")?.classList.toggle("hidden", !hits);
    const star = document.getElementById("finder-save");
    star?.classList.toggle("hidden", !hits && star.getAttribute("aria-pressed") !== "true");
    more(results, rows);
    //: The suggestion list gives way once rows are drawn (search-suggest.js `data-suggest-pane`, L-chat-958).
    window.fillSearchSuggest?.();
    pressHeld();
  }

  //: The list's own `scrollTop`, never `scrollIntoView`, which walks every scrolling ancestor (DESIGN.md).
  //: Read now, written by the call it returns: a box read after the class is written lays the list out again (lag 1662).
  function scrollTo(row) {
    const box = row.parentElement;
    const top = row.offsetTop;
    const bottom = top + row.offsetHeight;
    let to = box.scrollTop;
    //: The first row keeps its heading in view.
    if (!Number(row.dataset.index)) to = 0;
    else if (top < to) to = top;
    else if (bottom > to + box.clientHeight) to = bottom - box.clientHeight;
    return () => { box.scrollTop = to; };
  }

  //: Up and down move a highlight rather than focus, so the input keeps the caret and you can keep typing.
  function move(step) {
    const count = finderState.view?.rows.length;
    if (!count) return;
    const next = (finderState.active + step + count) % count;
    draw(next + DRAWN / 2);
    finderState.moved = true;
    const row = document.getElementById(`finder-option-${next}`);
    const settle = row && scrollTo(row);
    light(next);
    settle?.();
  }

  //: Every row's one way to run, by click and by Enter.
  function run(row) {
    if (!row) return;
    if (row.kind !== "action") {
      closeFinder();
      return finderState.openHit(row);
    }
    const act = row.special ? { ...row, ...special(row) } : row;
    if (act.stay) return act.run();
    //: A command is counted and remembered (app-palette.js `paletteRun`); the box's own rows are not features.
    if (!row.special) return paletteRun(act);
    closeFinder(true);
    return act.run();
  }

  function press(which) {
    const rows = finderState.view?.rows || [];
    if (which) return run(rows.find((row) => row.special === which) || (which === "ask" ? rows.find((row) => row.ask) : null));
    const input = document.getElementById("finder-input");
    const row = rows[finderState.active];
    //: A sentence's reading arrives after its words: an Enter in the same breath waits for it, under a second.
    if (!row || finderState.moved || row.told || row.place || row.picked || input.value.trim().split(/\s+/).length < 3 || typeof quickAddSlots !== "function") return run(row);
    const asked = input.value;
    return Promise.race([quickAddSlots(input).catch(() => null), new Promise((done) => setTimeout(done, 900))]).then(() => {
      if (finderOverlay().classList.contains("hidden") || input.value !== asked) return;
      render();
      run(finderState.view.rows[0]);
    });
  }

  //: **Enter pressed before the notebook has answered** opens what they would have seen: it is held, and the render
  //: that draws these words presses it. Held on the box, not on one search, which a later one may replace.
  function enter(which) {
    const value = document.getElementById("finder-input").value.trim();
    if (finderState.drawn === value) return press(which);
    finderState.held = { which, value };
    clearTimeout(finderState.timer);
    finderSearch();
  }

  function pressHeld() {
    const held = finderState.held;
    if (!held || finderState.drawn !== held.value) return;
    finderState.held = null;
    if (document.getElementById("finder-input").value.trim() === held.value) press(held.which);
  }

  //: One listener each for the whole list, and the pointer lights the row it is over, so Enter and a click agree.
  function wire(results) {
    results.addEventListener("click", (event) => {
      const index = event.target.closest?.(".finder-row")?.dataset.index;
      if (index !== undefined && !event.target.closest("a[href]")) run(finderState.view.rows[Number(index)]);
    });
    results.addEventListener("mousemove", (event) => {
      const stirred = findOrder.stirred(finderState.pointer, event);
      finderState.pointer = { clientX: event.clientX, clientY: event.clientY };
      if (!stirred) return;
      const index = Number(event.target.closest?.(".finder-row")?.dataset.index);
      if (!Number.isInteger(index) || finderState.active === index) return;
      finderState.moved = true;
      light(index);
    });
    results.addEventListener("scroll", () => {
      if (results.scrollTop + 2 * results.clientHeight > results.scrollHeight) draw((finderState.view?.drawn || 0) + DRAWN);
    }, { passive: true });
  }

  Object.assign(finderState, { render, move, enter, wantNames });
  //: Now, or when the box's markup is first built: search.js wires before this file has run.
  onSurface("finder", () => wire(document.getElementById("finder-results")));
})();
