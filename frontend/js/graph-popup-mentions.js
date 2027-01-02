// graph-popup-mentions.js: "Mentioned, not linked" in a note's map popup (L-graph-30).
// Wrapped whole (ranked row 37a): only renderGraphPopupMentions, which graph-popup.js calls, joins the shared scope.
// The body keeps column 0 so each function still ends at a bare `}` line; nothing here runs at load.

(() => {
//: **Notes that name this one without linking it**, at the end of the card's body: a heading with the
//: count and a chip each (the Suggest links chip shape); one click writes the [[link]]
//: (`linkNoteMention`, the same call the note panel's row makes), then the map reloads so the new
//: edge is drawn. Notes only: a document is not a node on this map.
function graphMentionRows(data) {
  const seen = new Set();
  const rows = [];
  for (const m of data?.mentions || []) {
    if (m.kind !== "note" || seen.has(m.id)) continue;
    seen.add(m.id);
    rows.push(m);
  }
  return rows;
}

function graphMentionChip(entry, m, redraw) {
  const chipEl = chip("", "link entry-related-chip graph-mention-chip", async () => {
    if (chipEl.getAttribute("aria-disabled") === "true") return;
    chipEl.setAttribute("aria-disabled", "true");
    await ensureModule("connections");
    await linkNoteMention(entry.id, m, chipEl);
    await refreshEntries([entry.id, m.id]).catch(() => {});
    renderGraph();
    redraw();
  });
  const mark = document.createElement("i");
  mark.className = "ph ph-link ph-lead";
  mark.setAttribute("aria-hidden", "true");
  const name = document.createElement("span");
  name.textContent = m.title;
  chipEl.append(mark, name);
  chipEl.setAttribute("aria-label", `Link from ${m.title}`);
  chipEl.title = m.linkable === false ? m.why || "Can't be written as a link" : `Link the words “${m.title}” here`;
  if (m.linkable === false) chipEl.setAttribute("aria-disabled", "true");
  return chipEl;
}

//: A note written again and again (note-again.js): its strip heads the body, and an arrow opens the one before or after
//: in this card, which stays where it is so the arrow does too; the map slides when the note's dot would lie under it.
async function renderGraphPopupAgain(entry, body) {
  const old = body.querySelector(".note-again");
  if (old?.again.has(entry.id)) return void old.again.show(entry.id);
  old?.remove();
  if (!(await lazyScript("/js/note-again.js"))) return;
  const strip = await noteAgain(entry.id, async ({ id }) => {
    const node = graphNodeById(id);
    if (!node || !Number.isFinite(node.x)) {
      toast("That note is not on the graph right now: a filter or the view may be hiding it.", "info");
      return false;
    }
    const at = $("graph-popup").getBoundingClientRect();
    await openGraphPopup({ clientX: graphPopupAnchor.x, clientY: graphPopupAnchor.y, stopPropagation() {} }, node);
    if (graphPopupId !== id) return false;
    focusGraphNode(node, { announceIt: false });
    const dot = graphNodeScreenPoint(node);
    const under = dot.clientX > at.left - 24 && dot.clientX < at.right + 24 && dot.clientY > at.top - 24 && dot.clientY < at.bottom + 24;
    if (under && graphSvg && graphZoom) {
      const to = at.left > window.innerWidth - at.right ? at.left - 48 : at.right + 48;
      graphGlide(graphSvg, graphZoom, "translateBy", [(to - dot.clientX) / d3.zoomTransform(graphSvg.node()).k, 0], 250);
    }
    return true;
  });
  if (!strip || graphPopupId !== entry.id) return;
  body.querySelector(".note-again")?.remove();
  //: A phone's sheet opens at a peek, and the words are what it is opened for: the strip comes under them there.
  if ($("graph-popup").classList.contains("graph-popup-sheet")) body.querySelector(".graph-popup-about").before(strip);
  else body.prepend(strip);
  placeGraphPopup();
}

async function renderGraphPopupMentions(entry) {
  const body = document.querySelector("#graph-popup .graph-popup-body");
  renderGraphPopupAgain(entry, body);
  //: What a later note changed in this one (moved-lines.js), under its words.
  body.querySelector(".moved-lines")?.remove();
  const still = () => graphPopupId === entry.id;
  if (entry.moved) ensureModule("movedLines").then((ok) => ok && still() && movedLines.under($("graph-popup-content"), entry, still, placeGraphPopup));
  body.querySelector(".graph-popup-mentions")?.remove();
  const data = await apiJson(`/entries/${entry.id}/backlinks`, { silent: true }).catch(() => null);
  if (graphPopupId !== entry.id) return;
  body.querySelector(".graph-popup-mentions")?.remove();
  const rows = graphMentionRows(data);
  if (!rows.length) return;
  const wrap = document.createElement("div");
  wrap.className = "graph-popup-mentions";
  const head = document.createElement("p");
  head.className = "connection-heading";
  head.textContent = `Mentioned, not linked (${rows.length})`;
  const strip = document.createElement("div");
  strip.className = "entry-links";
  strip.setAttribute("aria-label", "Notes that mention this one without a link");
  const redraw = () => { if (graphPopupId === entry.id) renderGraphPopupMentions(entry); };
  for (const m of rows.slice(0, 5)) strip.appendChild(graphMentionChip(entry, m, redraw));
  wrap.append(head, strip);
  body.append(wrap);
  placeGraphPopup();
}

//: **The note's own title line is not drawn twice.** Most notes open on a heading, and the card's
//: head already says it, so the words began with the same title again, larger. While that first
//: heading is the head's title, its line (and the blank one after it) has no height, the way a
//: document's frontmatter lines hide; it comes back the moment the caret reaches it (Tab, the
//: up arrow, a click on the title), so it is still where the title is edited. Only a heading: a
//: one-line note with no heading is its words, and they stay.
const sameName = (a, b) => {
  const plain = (text) => noteNamePlain(text).replace(/[\s:;,.–-]+$/, "").trim().toLowerCase();
  return plain(a) === plain(b);
};

function titleLines(view) {
  const doc = view.state.doc;
  let first = 1;
  //: Past the note's `---` fields, which the editor hides itself.
  if (doc.line(1).text.trim() === "---") {
    first = 2;
    while (first < doc.lines && doc.line(first).text.trim() !== "---") first += 1;
    first += 1;
  }
  if (first > doc.lines) return [];
  const top = first;
  while (first < doc.lines && !doc.line(first).text.trim()) first += 1;
  const line = doc.line(first);
  if (!/^#{1,6}\s+\S/.test(line.text) || !sameName(line.text, $("graph-popup-title").title)) return [];
  //: A note that is only its title keeps it: hidden, the card would hold nothing.
  if (!doc.sliceString(line.to).trim()) return [];
  const blank = !doc.line(first + 1).text.trim();
  const last = blank ? doc.line(first + 1) : line;
  const caret = view.state.selection.main.from;
  if (view.hasFocus && caret >= doc.line(top).from && caret <= last.to) return [];
  return Array.from({ length: last.number - top + 1 }, (_, i) => doc.line(top + i).from);
}

//: Added once to the card's editor, which one card reuses for every note.
async function graphPopupTitleLine() {
  const view = noteSurfaceViews.get($("graph-popup-content"));
  //: An editor that is up came through `loadCodeMirror`, so without it there is no line to hide.
  if (!view || view.graphTitleLine || typeof loadCodeMirror === "undefined") return;
  view.graphTitleLine = true;
  const CM = await loadCodeMirror();
  const { Decoration, ViewPlugin } = CM.view;
  const draw = (v) => Decoration.set(titleLines(v).map((at) => Decoration.line({ class: "cm-md-frontmatter" }).range(at)));
  const plugin = ViewPlugin.fromClass(
    class {
      constructor(v) { this.decorations = draw(v); }
      update(u) { this.decorations = draw(u.view); }
    },
    { decorations: (v) => v.decorations }
  );
  view.dispatch({ effects: CM.state.StateEffect.appendConfig.of(plugin) });
  //: The head is a drag handle, and its pointer capture sends the click to the head: a press
  //: that did not travel and ended on the title puts the caret on the title's own line.
  const title = $("graph-popup-title");
  title.closest(".graph-popup-head").addEventListener("click", (event) => {
    const at = title.getBoundingClientRect();
    const on = event.clientX >= at.left && event.clientX <= at.right && event.clientY >= at.top && event.clientY <= at.bottom;
    const doc = view.state.doc;
    const line = titleLines(view).map((from) => doc.lineAt(from)).find((l) => l.text.trim());
    if (!on || graphLate.popupTravelled || !line) return;
    view.dispatch({ selection: { anchor: line.to }, scrollIntoView: true });
    view.focus();
  });
}

//: The file's whole surface: what graph-popup.js calls.
Object.assign(window, { renderGraphPopupMentions, graphPopupTitleLine });
})();
