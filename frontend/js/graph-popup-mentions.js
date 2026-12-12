// graph-popup-mentions.js: "Mentioned, not linked" in a note's map popup (L-graph-30).
// Wrapped whole (ranked row 37a): only renderGraphPopupMentions, which graph-popup.js calls, joins the shared scope.
// The body keeps column 0 so each function still ends at a bare `}` line; nothing here runs at load.

(() => {
//: **Notes that name this one without linking it**, under the action row: a heading with the
//: count and a chip each (the Suggest links chip shape); one click writes the [[link]]
//: (`linkNoteMention`, the same call the note panel's row makes), then the map reloads so the new
//: edge is drawn. Notes only: a document is not a node on this map.
const GRAPH_MENTIONS_SHOWN = 5;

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
  chipEl.title = m.linkable === false ? m.why || "This name can't be written as a [[link]]." : `Turn the words in “${m.title}” into a link to this note`;
  if (m.linkable === false) chipEl.setAttribute("aria-disabled", "true");
  return chipEl;
}

async function renderGraphPopupMentions(entry) {
  const actions = $("graph-popup-actions");
  actions.parentElement.querySelector(".graph-popup-mentions")?.remove();
  const data = await apiJson(`/entries/${entry.id}/backlinks`, { silent: true }).catch(() => null);
  if (graphPopupId !== entry.id) return;
  actions.parentElement.querySelector(".graph-popup-mentions")?.remove();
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
  for (const m of rows.slice(0, GRAPH_MENTIONS_SHOWN)) strip.appendChild(graphMentionChip(entry, m, redraw));
  wrap.append(head, strip);
  const after = actions.parentElement.querySelector(".graph-popup-suggest") || actions;
  after.after(wrap);
  placeGraphPopup();
}

//: The file's whole surface: what graph-popup.js calls.
Object.assign(window, { renderGraphPopupMentions });
})();
