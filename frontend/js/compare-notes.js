// compare-notes.js: two notes side by side, what differs marked. Two notes on one thing were told apart only by opening each and
// reading both, and Tidy offered to merge a pair on a percentage nobody could look behind.
//
// The lines, the columns and the colours are the version history's (`docRenderDiff`, documents-history.js); the words marked inside
// a changed line come from Improve writing's (`docDiffWords`, diff-words.js). Lazy: lazy-entries.js `LAZY_MODULES.compareNotes`.

(() => {
  const lineOf = (words, className = "muted text-sm") => Object.assign(document.createElement("p"), { className, textContent: words });

  //: A changed line stands against the one that replaced it, in the order they were drawn: only what differs between them is marked.
  //: A line with nothing left in common is a different line, and marking all of it would say nothing.
  function markWords(host) {
    let out = [];
    let put = [];
    const pair = () => {
      out.slice(0, put.length).forEach((left, k) => {
        const sides = [left, put[k]].map((line) => line.querySelector(".doc-diff-text"));
        const ops = docDiffWords(...sides.map((side) => side.textContent));
        if (!ops.some((run) => run.op === " " && /\p{L}|\p{N}/u.test(run.text))) return;
        sides.forEach((side, at) => side.replaceChildren(...ops.filter((run) => run.op !== "+-"[at]).map((run) => {
          if (run.op === " ") return run.text;
          return Object.assign(document.createElement("mark"), { textContent: run.text });
        })));
      });
      out = [];
      put = [];
    };
    for (const line of host.children) {
      if (line.classList.contains("diff-removed")) {
        if (put.length) pair();
        out.push(line);
      } else if (line.classList.contains("diff-added")) put.push(line);
      else pair();
    }
    pair();
  }

  /** `compareNotes(ids, {merge})`: the first note on the left. `merge()` puts a Merge button under them. */
  async function compareNotes([first, second], { merge = null } = {}) {
    const [ready, ...notes] = await Promise.all([
      ensureModule("library").then(async (ok) => ok && (await lazyScript("/js/documents-history.js")) && lazyScript("/js/diff-words.js")),
      ...[first, second].map((id) => fullEntry(id).catch(() => null)),
    ]);
    if (!ready || notes.some((note) => !note)) {
      return toast("Those two notes could not be compared.", true, { action: ["Try again", () => compareNotes([first, second], { merge })] });
    }
    const names = notes.map((note) => note.title || noteNamePlain(note.content, 60) || "Untitled note");
    //: Two copies share their name, so each says when it was written.
    const dated = notes.map((note, k) => `${names[k]}, ${new Date(note.created_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short", ...clockOptions() })}`);
    const ops = docDiffLines(...notes.map((note) => note.content));
    //: Counted without the blank lines between paragraphs, which nobody would call a difference.
    const { added, removed } = docDiffStat(ops.filter((line) => line.text.trim()));
    openSheet({
      label: "Compare two notes",
      name: "compare-notes",
      build(card, close) {
        card.classList.add("compare-card", "stack");
        const view = document.createElement("div");
        const said = added || removed ? `${nounCount(removed, "line")} only in the first, ${added.toLocaleString()} only in the second.` : "The two say the same.";
        card.append(lineOf(said), view);
        const side = matchMedia("(min-width: 600px)").matches;
        if (!side) view.before(lineOf(`− ${dated[0]}`), lineOf(`+ ${dated[1]}`));
        docRenderDiff(view, ops, { emptyText: dated.join(" and "), split: null });
        //: Marked while each change is still one run after another; the columns then place the same lines.
        markWords(view);
        if (side && ops.some((line) => line.op !== " ")) docRenderDiff.columns(view, dated);
        if (!merge) return;
        const foot = Object.assign(document.createElement("div"), { className: "row" });
        foot.append(smallButton("ph:git-merge Merge into one note", "Join the two notes into one", () => {
          close();
          merge();
        }));
        card.append(foot);
      },
    });
  }

  Object.assign(window, { compareNotes });
})();
