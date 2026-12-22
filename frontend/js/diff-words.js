// diff-words.js: the document editor's diff (documents-history.js) over words instead of lines, and drawn as running
// text. Loaded after it, by the first surface that shows proposed words beside a person's own (improve-panel.js).

(() => {
  //: Past this many pairs of words the texts are compared by the sentence.
  const DIFF_WORDS_MAX_CELLS = 4000000;

  // DIFF-WORDS-START
  //: **The same model over words** (Improve writing): a note is often one long line, so a line diff of a proofread
  //: note is the whole note out and the whole note in. The parts keep their spaces, so `docDiffApply` joins them
  //: with nothing. Changes with only a space or a short word between them are one change, and a text that shares
  //: little is compared by the sentence: a rewrite cut into single words cannot be read.
  function docDiffWords(before, after) {
    const words = (text) => String(text ?? "").match(/\n|[^\S\n]+|[\p{L}\p{N}]+(?:['’_-][\p{L}\p{N}]+)*|\S/gu) || [];
    const sentences = (text) => String(text ?? "").match(/\n+|[^.!?\n]*[.!?]+["'”’)\]]*[^\S\n]*|[^.!?\n]+/g) || [];
    const a = words(before);
    const b = words(after);
    const size = (ops) => ops.reduce((n, entry) => n + (entry.op === " " ? entry.text.trim().length : 0), 0);
    if (a.length * b.length <= DIFF_WORDS_MAX_CELLS) {
      const ops = docDiffParts(a, b);
      //: Counted as `size` counts, without the spaces: with them a short text with a few words cut read as rewritten.
      const longer = Math.max(...[a, b].map((list) => list.join("").replace(/\s+/g, "").length));
      if (size(ops) >= longer * 0.4 || !longer) return docDiffRuns(ops);
    }
    return docDiffRuns(docDiffParts(sentences(before), sentences(after)));
  }

  //: Ops gathered into runs: what stayed, then one removal and one addition per change.
  function docDiffRuns(ops) {
    const runs = [];
    let out = "";
    let put = "";
    let same = "";
    const change = () => {
      if (out) runs.push({ op: "-", text: out });
      if (put) runs.push({ op: "+", text: put });
      out = put = "";
    };
    for (const { op, text } of ops) {
      if (op === " ") {
        same += text;
        continue;
      }
      if (same && (out || put) && /^[^\S\n]*(?:\p{L}{1,3}[^\S\n]*)?$/u.test(same)) {
        out += same;
        put += same;
      } else if (same) {
        change();
        runs.push({ op: " ", text: same });
      }
      same = "";
      if (op === "-") out += text;
      else put += text;
    }
    change();
    if (same) runs.push({ op: " ", text: same });
    return runs;
  }
  // DIFF-WORDS-END

  //: **As running text**: the note reads through, each change is the words taken out
  //: beside the words put in, and its own small button leaves it out or puts it back.
  function docRenderWordDiff(host, ops, opts = {}) {
    //: A press redraws the lot, so the button pressed keeps the focus it had.
    const held = host.contains(document.activeElement) ? document.activeElement.dataset.hunk : undefined;
    host.replaceChildren();
    host.classList.add("doc-diff", "diff-viewer", "doc-diff-flow");
    docDiffFlow(host, ops, opts);
    if (held !== undefined) host.querySelector(`[data-hunk="${held}"]`)?.focus({ preventScroll: true });
  }

  function docDiffFlow(host, ops, opts) {
    const hunks = opts.hunks || [];
    const skipped = opts.skipped instanceof Set ? opts.skipped : new Set();
    //: A change made of spaces or line ends alone still has to be seen.
    const seen = (text) => (text.trim() ? text : text.replace(/[^\S\n]/g, "·").replace(/\n/g, "¶\n"));
    let at = 0;
    for (const hunk of [...hunks, { from: ops.length, to: ops.length }]) {
      for (; at < hunk.from; at++) host.append(ops[at].text);
      if (at >= ops.length) return;
      const index = hunks.indexOf(hunk);
      const part = document.createElement("span");
      part.className = "doc-diff-change";
      part.classList.toggle("is-skipped", skipped.has(index));
      const said = { "-": "", "+": "" };
      for (; at <= hunk.to; at++) {
        const { op, text } = ops[at];
        said[op] += text.trim();
        const words = document.createElement(op === "-" ? "del" : "ins");
        words.className = op === "-" ? "diff-removed" : "diff-added";
        words.textContent = seen(text);
        part.append(words);
      }
      if (opts.onToggleHunk) part.append(docDiffFlowToggle(index, hunks.length, said, skipped.has(index), opts.onToggleHunk));
      host.append(part);
    }
  }

  function docDiffFlowToggle(index, total, said, off, onToggle) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small icon-only doc-diff-flow-toggle";
    button.dataset.hunk = index;
    button.setAttribute("aria-pressed", String(!off));
    const what = said["-"] && said["+"] ? `“${said["-"]}” to “${said["+"]}”` : said["-"] ? `take out “${said["-"]}”` : said["+"] ? `add “${said["+"]}”` : "spacing";
    button.setAttribute("aria-label", `Keep change ${index + 1} of ${total}: ${what}`);
    button.title = off ? "Put this change back in" : "Leave this change out";
    setLabel(button, off ? "ph:arrow-u-up-right" : "ph:x");
    button.addEventListener("click", () => onToggle(index));
    return button;
  }

  Object.assign(window, { docDiffWords, docRenderWordDiff });
})();
