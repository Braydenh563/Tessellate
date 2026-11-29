// documents-line-clip.js: the editor's whole-line copy, cut and paste, out of documents-view.js whole (L624 size cap).
// Classic script like its host; documents-wiring.js calls `docLineClipboardExtension` at run time and documents-prose.js reads `DOC_LINE_CLIP` behind a typeof.

//: **Copy and cut with nothing selected take the whole line, as VS Code
//: does** (INBOX 652, the owner: "whole line copying or cutting ... quality
//: of life stuff"). CodeMirror already does the same inside the view (a
//: linewise copy is remembered and a paste of it goes above the current
//: line), measured on :8797 with `scratchpad/ui-sweeps/linecopy.js`; what
//: differed from VS Code was the clipboard text, `bravo` where VS Code puts
//: `bravo\n`, so pasting into any other app joined the line onto whatever
//: sat at the caret, and cutting the last line left an empty one behind.
//: This handler writes the line with its newline, remembers that text, and
//: pastes it as a whole line above the caret's own. One caret only: with
//: several, or any selection, CodeMirror's own behaviour is untouched.
const DOC_LINE_CLIP = { text: null };

function docLineClipboardRange(state) {
  const sel = state.selection;
  if (sel.ranges.length !== 1 || !sel.main.empty) return null;
  const line = state.doc.lineAt(sel.main.head);
  //: The last line has no newline after it, so cutting it takes the one
  //: before, which leaves the caret on the line above like VS Code.
  const last = line.to >= state.doc.length;
  const from = last && line.from > 0 ? line.from - 1 : line.from;
  const to = last ? line.to : line.to + 1;
  return { text: `${line.text}\n`, from, to };
}

function docLineClipboardEvent(event, view) {
  const hit = docLineClipboardRange(view.state);
  const data = event.clipboardData;
  if (!hit || !data) return false;
  data.clearData();
  data.setData("text/plain", hit.text);
  DOC_LINE_CLIP.text = hit.text;
  if (event.type === "cut" && !view.state.readOnly) {
    view.dispatch({ changes: { from: hit.from, to: hit.to }, scrollIntoView: true, userEvent: "delete.cut" });
  }
  return true;
}

function docLinePasteEvent(event, view) {
  const text = event.clipboardData?.getData("text/plain");
  const sel = view.state.selection;
  if (!DOC_LINE_CLIP.text || text !== DOC_LINE_CLIP.text || sel.ranges.length !== 1 || !sel.main.empty || view.state.readOnly) return false;
  const line = view.state.doc.lineAt(sel.main.head);
  view.dispatch({
    changes: { from: line.from, insert: text },
    selection: { anchor: sel.main.head + text.length },
    scrollIntoView: true,
    userEvent: "input.paste",
  });
  return true;
}

function docLineClipboardExtension(CM) {
  return CM.view.EditorView.domEventHandlers({
    copy: docLineClipboardEvent,
    cut: docLineClipboardEvent,
    paste: docLinePasteEvent,
  });
}
