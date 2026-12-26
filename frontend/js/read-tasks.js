// read-tasks.js: a checkbox ticked where a text is read (the owner, 2026-12-22: "I want to be able to tick checkboxes
// and do similar actions in the documents read mode"). One handler for every reading view: the document's Read and
// Split panes (documents-preview.js), an open timeline note (timeline-detail.js), the note form's Read (wiring.js) and a
// note's card or page drawn whole (notes-list-late.js).
//
// **By position, never by words.** The renderer stamps every block and list item with its source line (`data-src-line`,
// navigation.js), so a box is paired with the marks of its own lines: a list item's, a table row's, a paragraph's. The pair is
// made only when that unit has as many marks as boxes and they agree on what is ticked; one that does not keeps its box
// a picture with the reason on it, and no other line is affected. (The whole text's counts had to agree before, so one
// ordered or quoted item left every box in the document dead.)
//
// A tick changes one character of the source, through the caller's `write`. Lazy: `readTasks` (lazy-entries.js) and the
// documents bundle. No global of its own: `renderMarkdown.tasks`.

(() => {
  //: A mark as the renderer draws one (`appendPlainText`, notes-list.js); code, remarks and emphasis are blanked first, at
  //: the same length, so an offset stays an offset.
  const blank = (s) => " ".repeat(s.length);
  const marksIn = (line) =>
    [...line.replace(/(`+).+?\1|%%.*?%%/g, blank).replace(/[*_~=|{}+]/g, " ").matchAll(/\[([ xX])\](?!\S)/g)].map((m) => ({ at: m.index + 1, done: m[1] !== " " }));
  //: A line without its ticks: what must still be there for a tick to land on it.
  const words = (line) => line.replace(/\[[xX]\](?!\S)/g, "[ ]");
  const FOOTNOTE = /^\s{0,3}\[\^[^\]]+\]:/;
  const FOREIGN = ".note-embed, .doc-embed-host, .doc-props"; // another text's words, or none of the body's
  const views = new WeakMap(); // host -> { spots: Map(box -> { line, nth, words }), read, write }

  //: What a box is for: its item's words; in a table, its row's and its column's.
  function nameOf(box, unit) {
    const cell = box.closest("td, th");
    const say = (root) => {
      const parts = [];
      const walk = (node) => {
        for (const child of node.childNodes) {
          if (child.nodeType === 3) parts.push(child.data);
          else if (child.nodeType === 1 && !/^(UL|OL|INPUT)$/.test(child.tagName)) walk(child);
        }
      };
      walk(root);
      return parts.join("").replace(/\s+/g, " ").trim();
    };
    let name = say(cell || unit);
    if (cell && !name) {
      const row = cell.parentElement;
      const head = row.closest("table")?.querySelector("thead tr")?.children[cell.cellIndex];
      name = [[...row.children].map(say).find(Boolean), head && head !== cell ? say(head) : ""].filter(Boolean).join(", ");
    }
    return name.length > 160 ? `${name.slice(0, 157).trimEnd()}…` : name || "Task";
  }

  //: The first line of the rendered text a box's marks are on, and the line after its last.
  //: A table with a remark among its lines is taken whole: its rows are not one line each in the source.
  function linesOf(box, unit, stamps, lines, shift) {
    const from = Number(unit.dataset.srcLine);
    const to = stamps.find((line) => line > from) ?? lines.length + shift;
    const row = box.closest("tr");
    if (!row || !unit.contains(row) || lines.slice(Math.max(0, from - shift), to - shift).some((line) => line.includes("%%"))) return [from, to];
    const line = row.parentElement.tagName === "THEAD" ? from : from + 2 + [...row.parentElement.children].indexOf(row);
    return [line, line + 1];
  }

  //: A note card's piece (`renderNoteText`) says which lines it was drawn from; the stamps inside one count from its own top.
  const pieceOf = (host, box) => [...host.children].find((el) => el.dataset.noteLines && el.contains(box));

  //: The boxes of a rendered text joined to their marks. `shift` is what a stamp is ahead of the source line by.
  function pair(host, text, shift) {
    const lines = text.split("\n");
    const boxes = [...host.querySelectorAll("li.md-task > input[type=checkbox], li.md-task > .cm-md-task-hit > input, input.md-task-inline, .entry-task > input, .entry-task > .cm-md-task-hit > input")].filter((box) => !box.closest(FOREIGN));
    const spots = new Map();
    if (!boxes.length) return spots;
    const stamps = [...new Set([...host.querySelectorAll("[data-src-line]")].map((el) => Number(el.dataset.srcLine)).filter(Number.isFinite))].sort((a, b) => a - b);
    const units = new Map();
    for (const box of boxes) {
      const piece = pieceOf(host, box);
      const unit = piece || box.closest("[data-src-line]");
      if (!unit || !host.contains(unit)) continue;
      const [from, to] = piece ? piece.dataset.noteLines.split(" ").map(Number) : linesOf(box, unit, stamps, lines, shift);
      const held = units.get(from) || units.set(from, { unit, to, boxes: [] }).get(from);
      held.boxes.push(box);
    }
    for (const [from, { unit, to, boxes: own }] of units) {
      const marks = [];
      for (let line = Math.max(0, from - shift); line < Math.min(to - shift, lines.length); line += 1) {
        if (!FOOTNOTE.test(lines[line])) marksIn(lines[line]).forEach((mark, nth) => marks.push({ ...mark, line, nth }));
      }
      if (marks.length !== own.length || marks.some((mark, n) => mark.done !== own[n].checked)) continue;
      own.forEach((box, n) => spots.set(box, { line: marks[n].line, nth: marks[n].nth, words: words(lines[marks[n].line]), name: nameOf(box, (unit.dataset.noteLines && box.closest("li.md-task, .entry-task")) || unit) }));
    }
    for (const box of boxes) if (!spots.has(box)) box.title = "Tick this one in Edit";
    return spots;
  }

  //: The Live view's task box, not a second one (audit 1102 DX21): the drawn box and its 24px press strip.
  function live(box, name) {
    box.disabled = false;
    box.removeAttribute("title");
    box.closest(".entry-task")?.removeAttribute("title");
    box.setAttribute("aria-label", name);
    if (box.parentElement.classList.contains("cm-md-task-hit")) return;
    const hit = document.createElement("span");
    hit.className = "cm-md-task-hit";
    box.classList.add("cm-md-task");
    box.replaceWith(hit);
    hit.append(box);
  }

  //: One tick. The line is found by its number and proved by its words: a text that moved since it was drawn refuses.
  function tick(view, box) {
    const spot = view.spots.get(box);
    const text = view.read();
    const lines = text.split("\n");
    const mark = spot && words(lines[spot.line] ?? "") === spot.words ? marksIn(lines[spot.line])[spot.nth] : null;
    if (!mark) {
      box.checked = !box.checked;
      toast("That line has changed since this was shown. Try again.", "info");
      return;
    }
    const at = lines.slice(0, spot.line).reduce((sum, line) => sum + line.length + 1, 0) + mark.at;
    const to = box.checked ? "x" : " ";
    view.write({ at, to, text: `${text.slice(0, at)}${to}${text.slice(at + 1)}`, line: spot.line, box });
  }

  function wire(host, { text, shift = 0, read = () => text, write, locked = false }) {
    const wired = views.has(host);
    const spots = pair(host, text, shift);
    //: A text that is read-only: each box says what it is for, and stays shut.
    if (locked) {
      views.get(host)?.spots.clear();
      host.querySelectorAll("input[title]").forEach((box) => box.removeAttribute("title"));
      return spots.forEach((spot, box) => box.setAttribute("aria-label", spot.name));
    }
    views.set(host, { spots, read, write });
    for (const [box, spot] of spots) live(box, spot.name);
    if (wired) return;
    //: A press on the strip beside the box lands on the strip (a pseudo-element cannot be the target): it is the box's.
    host.addEventListener("click", (event) => {
      const hit = event.target instanceof Element && event.target.matches(".cm-md-task-hit") ? event.target : null;
      const box = hit?.firstElementChild;
      if (!box || box.disabled) return;
      event.stopPropagation(); // a card opens on a press on its words
      box.click();
    });
    host.addEventListener("change", (event) => {
      const view = views.get(host);
      if (view?.spots.has(event.target)) tick(view, event.target);
    });
  }

  //: **A redraw keeps the reader where they were**: the scroll place, the box that had the focus and the folds they opened.
  //: Called before the text is emptied; the answer is called once it is drawn again and wired.
  //: `id` is whose text the pane holds: another document's place is not this one's.
  const held = new WeakMap();
  //: `shown` is false for a pane this press uncovered: its old text is about to go, and asking its place would lay all of it out.
  function keep(host, id, shown = true) {
    const was = held.get(host);
    held.set(host, id);
    //: Another document opens at its own top, not as far down as the last one was read; a new one given its id stays put.
    if (was !== id) return () => was && (host.scrollTop = 0);
    const top = shown ? host.scrollTop : null;
    const spot = views.get(host)?.spots.get(document.activeElement);
    const folds = new Map([...host.querySelectorAll("details[data-src-line]")].map((fold) => [fold.dataset.srcLine, fold.open]));
    return () => {
      for (const fold of host.querySelectorAll("details[data-src-line]")) if (folds.has(fold.dataset.srcLine)) fold.open = folds.get(fold.dataset.srcLine);
      if (top !== null && host.scrollTop !== top) host.scrollTop = top;
      if (!spot) return;
      for (const [box, now] of views.get(host)?.spots || []) if (now.line === spot.line && now.nth === spot.nth) box.focus({ preventScroll: true });
    };
  }

  //: **Two windows, one list.** `mine` differs from `base` by ticks alone: the same ticks on `theirs`, or null when there is
  //: anything else in it or a line can no longer be told apart. The save's conflict asks before it asks the person.
  function rebase(base, mine, theirs) {
    const [was, now, out] = [base, mine, theirs].map((text) => String(text ?? "").split("\n"));
    if (was.length !== now.length) return null;
    for (let i = 0; i < was.length; i += 1) {
      if (was[i] === now[i]) continue;
      if (words(was[i]) !== words(now[i])) return null;
      const same = out.flatMap((line, n) => (words(line) === words(was[i]) ? [n] : []));
      const at = same.includes(i) && out.length === was.length ? i : same.length === 1 ? same[0] : -1;
      if (at < 0) return null;
      const marks = marksIn(now[i]);
      const before = marksIn(was[i]);
      marks.forEach((mark, n) => {
        if (mark.done !== before[n].done) out[at] = `${out[at].slice(0, mark.at)}${mark.done ? "x" : " "}${out[at].slice(mark.at + 1)}`;
      });
    }
    return out.join("\n");
  }

  //: **A note open for reading** (`entry` as the server gave it). Every write, its Undo included, goes onto the note's text
  //: as it is now, with that text's hash: a word written elsewhere meanwhile stays. `redraw(content)` draws the view again; a card has none, the list draws it.
  let pressed = "";
  //: One save of a note at a time, for every card and view of it: a card drawn again while a tick was still being saved
  //: had a queue of its own, and the two writes met as "changed in another window" (L-general-6362).
  const saving = new Map();
  function note(host, entry, redraw = null, shift = 0) {
    let text = entry.content || "";
    const save = async (from, to) => {
      const now = await apiJson(`/entries/${entry.id}`);
      const content = rebase(from, to, now.content || "");
      if (content === null) throw new Error("That line has changed. Open the note to tick it.");
      await apiJson(`/entries/${entry.id}`, { method: "PUT", body: JSON.stringify({ content, base_hash: now.content_hash }) });
      return content;
    };
    //: `label` is a person's own tick, which goes on the undo stack; its Undo and Redo come back through here without one.
    const put = async (from, to, label = "") => {
      const run = (saving.get(entry.id) || Promise.resolve()).then(() => save(from, to));
      saving.set(entry.id, run.catch(() => {}));
      const content = await run;
      const drawn = refreshEntries([entry.id]).then(() => redraw || label || window.refreshNotePage?.([entry.id])).catch(() => {});
      //: An Undo or Redo is done when the card shows it, so a press just after lands on what is there.
      if (!label) await drawn;
      const swing = (was, next) => async () => {
        const drawn = await put(was, next);
        if (redraw && host.isConnected) redraw(drawn);
      };
      if (label) pushUndo(label, swing(to, from), swing(from, to));
      return content;
    };
    //: What Undo calls the line: its words after the box, or a table row's other cells.
    const saidOf = (row) =>
      (/^[\s>]*\|/.test(row)
        ? row.replace(/^[\s>]*/, "").split("|").map((cell) => cell.replace(/\[[ xX]\]/, "").trim()).filter(Boolean).join(", ")
        : row.replace(/^.*?\[[ xX]\]\s*/, "")
      ).replace(/(^|\s)(!(high|low)|#someday)\b/gi, "").trim();
    const write = ({ text: next, box }) => {
      const before = text;
      text = next;
      const spot = views.get(host).spots.get(box);
      const said = saidOf(before.split("\n")[spot.line] || "");
      const label = `${box.checked ? "Ticked" : "Unticked"} ${said ? `“${said.slice(0, 80)}”` : "a task"}`;
      pressed = `${entry.id} ${spot.line} ${spot.nth}`;
      (async () => {
        try {
          const saved = await put(before, next, label);
          if (redraw && saved !== next && host.isConnected && text === next) redraw(saved);
        } catch (error) {
          toast(error.message || voiceLine("failed", "save that"), true);
          const now = await apiJson(`/entries/${entry.id}`).catch(() => null);
          if (redraw && host.isConnected) redraw(now?.content ?? before);
          if (redraw) return;
          text = before;
          box.checked = !box.checked;
          refreshEntries([entry.id]).catch(() => {});
        }
      })();
    };
    wire(host, { text, shift, read: () => text, write });
  }

  //: **A note's card, drawn whole** (in the list, opened out, or on its own page; a clamped one is a preview). Its text is
  //: the note's without the title line, so the pieces' lines are that many behind the source's. The list draws the card
  //: again after a tick: the box that was pressed keeps the focus.
  function card(content, entry) {
    const text = entry.content || "";
    if (content.classList.contains("entry-clamped") || !text.endsWith(content.noteText)) return;
    note(content, entry, null, 1 - text.slice(0, text.length - content.noteText.length).split("\n").length);
    //: The list gives the keyboard back to the control with the same classes (`restoreNoteControl`), so each box has one of
    //: its own; this file coming after, the row got it instead, and it goes on to the box pressed last, until focus is moved.
    for (const [box, { line, nth }] of views.get(content).spots) {
      box.classList.add(`task-${line}-${nth}`);
      box.addEventListener("blur", (event) => event.relatedTarget && (pressed = ""));
      const lost = [document.body, box.closest("li[data-id]")].includes(document.activeElement);
      if (lost && pressed === `${entry.id} ${line} ${nth}`) box.focus({ preventScroll: true });
    }
  }

  //: The finished view of the note being written; a box ticked here changes the words in the box behind it.
  function box(pane) {
    const field = $("entry-content");
    wire(pane, {
      text: field.value,
      read: () => field.value,
      write: ({ text }) => {
        field.value = text;
        field.dispatchEvent(new Event("input", { bubbles: true }));
      },
    });
  }

  //: The letters and figures of a text, one character each, with where each one stands: the marks the renderer took out,
  //: a line wrapped or a curly quote are no difference between a sentence and its place on the card.
  const bare = (char) => (/[\p{L}\p{N}]/u.test(char) ? char.toLowerCase()[0] : "");
  function lettersOf(host) {
    const walk = document.createTreeWalker(host, NodeFilter.SHOW_TEXT);
    const at = [];
    let said = "";
    while (walk.nextNode()) {
      const node = walk.currentNode;
      if (node.parentElement.closest(FOREIGN)) continue;
      for (let i = 0; i < node.length; i += 1) {
        const char = bare(node.data[i]);
        if (char) [said, at[at.length]] = [said + char, { node, i }];
      }
    }
    return { said, at };
  }

  //: **A plan or a promise marked done shows it in its note** (L-chat-7963): `jobs` are the sentences (`done_jobs`,
  //: entry_out.py), each drawn as a ticked line is, its box first. Unticked, the job is open again wherever it shows;
  //: `after` draws a place no list refresh reaches.
  function told(host, { id, jobs, live = true, after }) {
    for (const job of jobs || []) {
      const { said, at } = lettersOf(host);
      const wanted = [...job].map(bare).join("");
      const start = wanted ? said.indexOf(wanted) : -1;
      if (start < 0) continue; // past what a clipped card holds
      const [first, last] = [at[start], at[start + wanted.length - 1]];
      const nodes = [...new Set(at.slice(start, start + wanted.length).map((spot) => spot.node))];
      const spans = nodes.map((node) => {
        const from = node === first.node ? first.i : 0;
        const to = node === last.node ? last.i + 1 + node.data.slice(last.i + 1).match(/^[.!…"”')]*/)[0].length : node.length;
        const span = Object.assign(document.createElement("span"), { className: "told-done" });
        const range = document.createRange();
        range.setStart(node, from);
        range.setEnd(node, to);
        range.surroundContents(span);
        return span;
      });
      const box = Object.assign(document.createElement("input"), { type: "checkbox", checked: true, disabled: !live, className: "cm-md-task told-box" });
      box.setAttribute("aria-label", job);
      box.title = live ? "Marked done. Untick to open it again" : "Marked done";
      const hit = Object.assign(document.createElement("span"), { className: "cm-md-task-hit" });
      hit.append(box);
      spans[0].before(hit);
      if (live) hit.addEventListener("click", (event) => event.stopPropagation()); // a card opens on a press on its words
      box.addEventListener("change", () => openAgain(id, job, box, after));
    }
  }

  async function openAgain(id, words, box, after) {
    const put = (done) => async () => {
      await apiJson(`/entries/${id}/job`, { method: "POST", body: JSON.stringify({ words, done }) });
      await refreshEntries([id]);
      await window.refreshNotePage?.([id]);
      await after?.();
    };
    try {
      await put(false)();
      const short = words.length > 60 ? `${words.slice(0, 57).trimEnd()}…` : words.replace(/[.!]+$/, "");
      offerUndo(`Opened “${short}” again`, `“${short}” is open again.`, put(true), put(false));
    } catch (error) {
      box.checked = true;
      toast(error.message || voiceLine("failed", "open that again"), true);
    }
  }

  renderMarkdown.tasks = { wire, note, card, box, keep, rebase, marksIn, told };
})();
