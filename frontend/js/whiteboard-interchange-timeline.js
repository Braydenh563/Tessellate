// whiteboard-interchange-timeline.js: a Mermaid `timeline` read onto a board (L-whiteboard-150), out of whiteboard-interchange.js (size cap).
// Classic script, wrapped; loads after whiteboard-interchange.js, names whiteboard.js functions at run time only.

(() => {
  //: **A Mermaid `timeline` as text**: `title X`, `section Name`, then one line
  //: per period, `2002 : LinkedIn` or `2004 : Facebook : Google` (further
  //: events may sit on indented `: Event` lines under it). Periods before any
  //: `section` belong to an unnamed one. Lines it cannot read are counted.
  function wbMermaidTimelineParse(source) {
    const lines = String(source || "").split("\n").map((l) => l.replace(/%%.*$/, "").trimEnd());
    const out = { title: "", sections: [], skipped: 0 };
    let section = null, period = null, seenHead = false;
    for (const raw of lines) {
      const line = raw.trim();
      if (!line) continue;
      if (!seenHead) { seenHead = /^timeline\b/i.test(line); continue; }
      let m = line.match(/^title\s+(.+)$/i);
      if (m) { out.title = m[1].trim(); continue; }
      m = line.match(/^section\s+(.+)$/i);
      if (m) { section = { name: m[1].trim(), periods: [] }; out.sections.push(section); period = null; continue; }
      if (line.startsWith(":")) {
        if (!period) { out.skipped++; continue; }
        period.events.push(...line.slice(1).split(":").map((s) => s.trim()).filter(Boolean));
        continue;
      }
      const parts = line.split(":").map((s) => s.trim());
      if (!parts[0]) { out.skipped++; continue; }
      if (!section) { section = { name: "", periods: [] }; out.sections.push(section); }
      period = { label: parts[0], events: parts.slice(1).filter(Boolean) };
      section.periods.push(period);
    }
    return out;
  }

  //: One frame per period, left to right, titled with its label and holding one
  //: sticky per event; a section's name and the title are text above. One undo step.
  async function wbImportMermaidTimeline(source, at = wbViewCentre()) {
    const tl = wbMermaidTimelineParse(source);
    const periods = tl.sections.flatMap((s) => s.periods);
    if (!periods.length) {
      toast("No timeline found. Start with a line like: timeline, then lines such as 2004 : Event", "info");
      return 0;
    }
    const frameW = 200, gap = 24, stickyH = 56, pad = 16, head = 40;
    const tallest = Math.max(...periods.map((p) => p.events.length), 1);
    const frameH = head + pad + tallest * (stickyH + 8) + pad;
    const total = periods.length * frameW + (periods.length - 1) * gap;
    const left = Math.round(at[0] - total / 2), top = Math.round(at[1] - frameH / 2);
    const textAt = (content, x, y, w, size) => wbCreateObject("text", { content, font_size: size, color: "#2a2a1f" }, x, y, w, 32);
    let events = 0, x = left;
    await wbRecordGesture(async () => {
      if (tl.title) await textAt(tl.title.slice(0, 200), left, top - 96, Math.max(total, frameW), 24);
      for (const s of tl.sections) {
        if (s.name) await textAt(s.name.slice(0, 200), x, top - 48, Math.max(s.periods.length * (frameW + gap) - gap, frameW), 18);
        for (const p of s.periods) {
          await wbCreateObject("frame", { content: p.label.slice(0, 200) }, x, top, frameW, frameH);
          let y = top + head + pad;
          for (const ev of p.events) {
            await wbCreateObject("text", { content: ev.slice(0, 500), sticky: true, bg: (typeof WB_STICKY_PAPERS !== "undefined" && WB_STICKY_PAPERS[0]?.value) || "#fff3a3", color: "#2a2a1f", font_size: 16 }, x + pad, y, frameW - pad * 2, stickyH);
            y += stickyH + 8;
            events++;
          }
          x += frameW + gap;
        }
      }
    });
    renderWhiteboardNow();
    const said = `Brought in ${nounCount(periods.length, "period")} and ${nounCount(events, "event")}${tl.skipped ? `; ${nounCount(tl.skipped, "line")} left out` : ""}.`;
    wbAnnounce(said);
    toast(said, "info");
    return periods.length + events;
  }

  //: Mermaid `mindmap` in and a frame out (L-whiteboard-151) join the functions of whiteboard-interchange.js (size cap); both exist by now, it loads first.
  //: Guarded so the parser above also loads on its own (its test runs this file alone in node).
  if (window.wbMermaidKind && window.wbExportMermaid) {
    //: A Mermaid `mindmap` as the flowchart graph the import places (L-whiteboard-151): indentation is the depth, each
    //: node a box joined to its parent, the root a circle, laid out left to right. `id((words))`, `id[words]`, `id(words)`
    //: and bare words are read; icon and class lines carry no topic. The map's own import is the server's
    //: `_mermaid_mindmap_outline`, which reads the same text.
    wbMermaidKind.mindmap = function (source) {
      const out = { dir: "LR", nodes: [], edges: [], subgraphs: [], skipped: 0 };
      const path = [];
      let started = false;
      for (const raw of String(source || "").split("\n")) {
        const line = raw.replace(/%%.*$/, "").replace(/\t/g, "    ").trimEnd();
        const words = line.trim();
        if (!words) continue;
        if (!started) {
          started = /^mindmap\b/i.test(words);
          continue;
        }
        if (words.startsWith("::")) continue;
        const shaped = words.match(/^(?:[^\s()[\]{}]+)?(?:\(\(|\)\)|\{\{|[(\[)])(.*?)(?:\)\)|\(\(|\}\}|[)\](])$/);
        const text = (shaped ? shaped[1] : words).trim().replace(/^["`]+|["`]+$/g, "");
        if (!text) {
          out.skipped += 1;
          continue;
        }
        const indent = line.length - line.trimStart().length;
        while (path.length && path[path.length - 1].indent >= indent) path.pop();
        const node = { id: `m${out.nodes.length + 1}`, text: text.slice(0, 200), shape: path.length ? "rounded" : "circle", indent };
        if (path.length) out.edges.push({ from: path[path.length - 1].id, to: node.id, arrow: false });
        out.nodes.push(node);
        path.push(node);
      }
      return out;
    };

    //: A frame as Mermaid, to the clipboard (L-whiteboard-151): only the connectors whose two ends lie inside that frame,
    //: written inside a subgraph of its title, as the whole-board export does.
    wbExportMermaid.frame = async function (frame) {
      const inside = (kind, item) => wbMermaidFrameOf(kind, item)?.id === frame.id;
      const at = (kind, id) => (wbState[{ node: "nodes", object: "objects", sketch: "sketches" }[kind]] || []).find((i) => i.id === id);
      const sketches = (wbState.sketches || []).filter((s) => {
        try {
          const d = JSON.parse(s.data);
          if (!String(d?.type || "").startsWith("link-") || d.sourceId == null || d.targetId == null) return false;
          const a = at(d.sourceKind || "node", d.sourceId), b = at(d.targetKind || "node", d.targetId);
          return Boolean(a && b && inside(d.sourceKind || "node", a) && inside(d.targetKind || "node", b));
        } catch { return false; }
      });
      const text = wbBoardToMermaid({ ...wbState, sketches }, wbCardTitleForExport, wbMermaidFrameOf);
      if (text.trim() === "flowchart TD") return toast("Nothing in this frame is joined by a connector, so there is no flowchart to copy.", "info");
      if (await copyToClipboard(text)) toast("Copied the frame as a Mermaid flowchart.", "info");
    };
  }

  Object.assign((window.WbInterchangeKit = window.WbInterchangeKit || { state: {} }), { wbMermaidTimelineParse, wbImportMermaidTimeline });
})();
