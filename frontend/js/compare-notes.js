// compare-notes.js: two notes side by side, the words that differ marked. Two notes on one thing were told apart only by opening each
// and reading both, and Tidy offered to merge a pair on a percentage nobody could look behind.
//
// Drawn to be read: the notes' own type in two columns, one highlighter, and no plus, minus, red or green. Those belong to a change
// somebody made (the version history); neither of two notes is the old one. Lines are matched by the history's `docDiffLines`, words
// by Improve writing's `docDiffWords`. Lazy: lazy-entries.js `LAZY_MODULES.compareNotes`.

(() => {
  const el = (tag, className = "", ...kids) => {
    const node = Object.assign(document.createElement(tag), { className });
    node.append(...kids);
    return node;
  };

  // COMPARE-ROWS-BEGIN
  //: What the two notes say, line against line: `{same}`, or `{left, right}` as runs of words, `null` where one note says nothing.
  //: A line stands against the one that replaced it. With no word in common they are two lines, and marking every word says nothing.
  function rowsOf(ops) {
    const rows = [];
    let [out, put] = [[], []];
    const flush = () => {
      for (let k = 0; k < Math.max(out.length, put.length); k += 1) {
        const [left, right] = [out[k], put[k]];
        const words = left && right ? docDiffWords(left, right) : [];
        const near = words.some((run) => run.op === " " && /\p{L}|\p{N}/u.test(run.text));
        const side = (line, other) => {
          if (!line) return null;
          return near ? words.filter((run) => run.op !== other).map((run) => ({ text: run.text, mark: run.op !== " " })) : [{ text: line, mark: false }];
        };
        rows.push({ left: side(left, "+"), right: side(right, "-"), near });
      }
      [out, put] = [[], []];
    };
    for (const { op, text } of ops) {
      if (op === " ") {
        flush();
        rows.push({ same: text });
      } else (op === "-" ? out : put).push(text);
    }
    flush();
    return rows;
  }
  // COMPARE-ROWS-END

  //: A heading is a heading here, without its hash marks.
  const HEADING = /^#{1,6}\s+/;

  function lineOf(runs, number) {
    const cell = el("p", "compare-line");
    if (!runs) return Object.assign(cell, { className: "compare-line compare-nothing" });
    const heading = HEADING.test(runs.map((run) => run.text).join(""));
    if (heading) cell.classList.add("compare-heading");
    //: Which note is speaking: seen where the two are in one column, heard everywhere.
    if (number) cell.append(el("span", "compare-number", `${number} `));
    runs.forEach((run, k) => {
      const text = heading && k === 0 ? run.text.replace(HEADING, "") : run.text;
      cell.append(run.mark ? el("mark", "", text) : text);
    });
    return cell;
  }

  //: A long stretch the two share folds to one line that opens; what stands beside a difference stays, to place it.
  function sameRows(lines) {
    const drawn = lines.map((text) => el("div", "compare-row compare-same", lineOf([{ text }]), lineOf([{ text }])));
    if (lines.length < 5) return drawn;
    const hidden = drawn.slice(1, -1);
    const more = el("button", "compare-more ghost small", `Show ${nounCount(hidden.length, "line")} that match`);
    more.type = "button";
    more.addEventListener("click", () => {
      more.replaceWith(...hidden);
      hidden[0].tabIndex = -1;
      hidden[0].focus();
    });
    return [drawn[0], more, drawn.at(-1)];
  }

  function draw(view, rows, notes) {
    view.append(el("div", "compare-row compare-names", ...notes.map((note, k) => {
      const name = el("p", "compare-name", el("span", "compare-number", `${k + 1} `), note.title || noteNamePlain(note.content, 60) || "Untitled note");
      //: Two copies share their name, so each says when it was written.
      const when = new Date(note.created_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short", ...clockOptions() });
      return el("div", "", name, el("p", "muted text-sm", when));
    })));
    let same = [];
    for (const row of [...rows, null]) {
      if (row && "same" in row) {
        same.push(row.same);
        continue;
      }
      view.append(...sameRows(same));
      same = [];
      if (row) view.append(el("div", "compare-row", ...[row.left, row.right].map((runs, k) => lineOf(row.near ? runs : runs?.map((run) => ({ ...run, mark: true })), k + 1))));
    }
  }

  const named = (note) => (note.title || "").trim();

  //: The blank lines between paragraphs are spacing, and nobody would call one a difference. A heading that only says the name both
  //: notes have is left to the names above them.
  function wordsOf(note, _, notes) {
    const lines = note.content.split("\n").filter((line) => line.trim());
    if (HEADING.test(lines[0] || "") && lines[0].replace(HEADING, "").trim() === named(note) && notes.every((other) => named(other) === named(note))) lines.shift();
    return lines.join("\n");
  }

  /** `compareNotes(ids, {merge})`: the first note on the left. `merge()` puts a Merge button under them. */
  async function compareNotes([first, second], { merge = null } = {}) {
    //: A locked note's row says only that it is locked, so two of them would read as the same.
    if ([first, second].some((id) => allEntries.find((note) => note.id === id)?.is_private) && !(await ensureVaultOpen())) return;
    const [ready, ...notes] = await Promise.all([
      ensureModule("library").then(async (ok) => ok && (await lazyScript("/js/documents-history.js")) && lazyScript("/js/diff-words.js")),
      ...[first, second].map((id) => fullEntry(id).catch(() => null)),
    ]);
    if (!ready || notes.some((note) => !note)) {
      return toast("Those two notes could not be compared.", true, { action: ["Try again", () => compareNotes([first, second], { merge })] });
    }
    const rows = rowsOf(docDiffLines(...notes.map(wordsOf)));
    const apart = rows.filter((row) => !("same" in row)).length;
    openSheet({
      label: "Compare two notes",
      name: "compare-notes",
      build(card, close) {
        card.classList.add("compare-card", "stack");
        const view = el("div", "compare-view");
        draw(view, rows, notes);
        card.append(el("p", "muted compare-said", apart ? `${nounCount(apart, "line")} ${apart === 1 ? "differs" : "differ"}.` : "The two say the same."), view);
        if (!merge) return;
        card.append(el("div", "row", smallButton("Merge into one note", "Join the two notes into one", () => {
          close();
          merge();
        })));
      },
    });
  }

  Object.assign(window, { compareNotes });
})();
