// documents-align.js: align the paragraphs the selection touches (L-documents-260; the Video insert is documents-md-actions.js's picker).
// Classic script, loaded right after documents-md-actions.js, whose `applyMarkdown` calls `docAlign.run`; one closure.
// Saved as `<p align="center">text</p>`, the one wrapper other Markdown readers honour. Left takes the wrapper off.
(() => {
  const MODES = ["left", "center", "right", "justify"];
  const OPEN = /^<p align="(left|center|right|justify)">/;
  const CLOSE = /<\/p>[ \t]*$/;
  //: Not a plain paragraph: a heading, list item, quote, table row, rule, maths or column fence, TOC line, footnote
  //: definition, indented code or other raw HTML. These are left alone (the wrapper would break them or mean nothing).
  const NOT_PROSE = /^(?:[ \t]*(?:#{1,6}[ \t]|[-*+][ \t]|\d+[.)][ \t]|>|\||:::|\$\$|\\newpage|\[TOC\]|\[\^[^\]]+\]:|```|~~~)|(?: {4}|\t)|[ \t]*([-*_])([ \t]*\1){2,}[ \t]*$)/;

  //: Which lines are inside front matter or a fence, so a line of code is never taken for a paragraph.
  function protectedLines(lines) {
    const hold = new Array(lines.length).fill(false);
    let fence = "";
    let from = 0;
    if (lines[0] === "---") {
      const close = lines.indexOf("---", 1);
      if (close > 0) {
        for (let i = 0; i <= close; i += 1) hold[i] = true;
        from = close + 1;
      }
    }
    for (let i = from; i < lines.length; i += 1) {
      const mark = /^[ \t]*(```|~~~)/.exec(lines[i]);
      if (fence) {
        hold[i] = true;
        if (mark && mark[1] === fence) fence = "";
      } else if (mark) {
        fence = mark[1];
        hold[i] = true;
      }
    }
    return hold;
  }

  //: One paragraph's lines, wrapped for `mode` (or bare for left); null when it is not a plain paragraph.
  function alignParagraph(block, mode) {
    const lines = block.slice();
    const wrapped = OPEN.test(lines[0]) && CLOSE.test(lines[lines.length - 1]);
    if (wrapped) {
      lines[0] = lines[0].replace(OPEN, "");
      lines[lines.length - 1] = lines[lines.length - 1].replace(CLOSE, "");
    } else if (lines.some((line) => NOT_PROSE.test(line))) {
      return null;
    }
    if (mode === "left") return lines;
    lines[0] = `<p align="${mode}">${lines[0]}`;
    lines[lines.length - 1] += "</p>";
    return lines;
  }

  //: The text after aligning every paragraph from `start` to `end`, with the range it now fills; null when none could change.
  function edit(value, start, end, mode) {
    if (!MODES.includes(mode)) return null;
    const lines = String(value).split("\n");
    const hold = protectedLines(lines);
    const offsets = [];
    let at = 0;
    for (const line of lines) {
      offsets.push(at);
      at += line.length + 1;
    }
    const lineOf = (pos) => {
      let row = 0;
      while (row + 1 < lines.length && offsets[row + 1] <= pos) row += 1;
      return row;
    };
    const first = lineOf(Math.min(start, end));
    //: A selection that ends at the very start of a line has not touched that line.
    const last = lineOf(Math.max(start, end) > Math.min(start, end) && offsets[lineOf(end)] === end ? end - 1 : end);
    const out = [];
    let changed = false;
    let row = 0;
    let range = null;
    while (row < lines.length) {
      if (!lines[row].trim()) {
        out.push(lines[row]);
        row += 1;
        continue;
      }
      let stop = row;
      while (stop + 1 < lines.length && lines[stop + 1].trim()) stop += 1;
      const block = lines.slice(row, stop + 1);
      const touched = stop >= first && row <= last;
      const free = !hold.slice(row, stop + 1).some(Boolean);
      const done = touched && free ? alignParagraph(block, mode) : null;
      if (done) {
        if (done.join("\n") !== block.join("\n")) changed = true;
        const from = out.join("\n").length + (out.length ? 1 : 0);
        range = range ? [range[0], from + done.join("\n").length] : [from, from + done.join("\n").length];
        out.push(...done);
      } else {
        out.push(...block);
      }
      row = stop + 1;
    }
    if (!range) return null;
    return { value: out.join("\n"), from: range[0], to: range[1], changed };
  }

  //: The editor's press: the paragraphs under the caret or selection, as one undo step (the caller's `docUndoBreak` came first).
  function run(action, box, boxId) {
    const done = edit(box.value, box.selectionStart, box.selectionEnd, action.mode);
    if (!done) {
      toast("Alignment applies to plain paragraphs, not headings, lists, tables or code.", "info");
      return;
    }
    if (!done.changed) return;
    box.value = done.value;
    box.setSelectionRange(done.from, done.to);
    finishMarkdownEdit(box, boxId);
  }

  //: Live view: the paragraph's lines take the alignment and the tags hide off the caret (`docLiveMarkScans` hands its scanner in).
  function liveScan(scan, c, d) {
    const { ranges, doc, rangeRevealed, hide } = c;
    const { Decoration } = d;
    scan(/^<p align="(left|center|right|justify)">(?:[^\n]*(?:\n(?![ \t]*\n)[^\n]*)*?)<\/p>[ \t]*$/gm, (match, from, to) => {
      const mode = match[1];
      for (let pos = from; pos <= to;) {
        const line = doc.lineAt(pos);
        ranges.push(Decoration.line({ class: `cm-md-align cm-md-align-${mode}` }).range(line.from));
        pos = line.to + 1;
      }
      if (rangeRevealed(from, to)) return;
      hide(from, from + 12 + mode.length);
      hide(to - 4 - (match[0].length - match[0].trimEnd().length), to);
    });
  }

  window.docAlign = { edit, run, liveScan, MODES };
})();
