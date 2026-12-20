(() => {
  // whiteboard-convert.js: GraphML, Miro and PlantUML files, and an EMF, brought in through the Import dialog
  // (L-whiteboard-41 and 45). The reading is the server's (`wb_convert.py`, POST /whiteboard/convert: size caps and
  // hardened XML are there); this file only recognises what was pasted or chosen, asks, and hands the answer to
  // the placers the Mermaid import already has (`wbImportMermaid`, `wbImportMermaidSequence`, whiteboard-interchange.js).
  // Everything stays on this computer: the one request is to this app's own server.

  const HEAD = 4096;

  //: Pure: which reader a pasted text is for, or null. Cheap on purpose: the server decides for real.
  function cvSniff(text) {
    const head = String(text || "").slice(0, HEAD);
    if (/<graphml[\s>]/i.test(head)) return "graphml";
    if (/@startuml/i.test(head)) return "plantuml";
    //: Miro's REST items: a list, or `{"data": [...]}`, whose items name a Miro `type`.
    if (/^\s*[[{]/.test(head) && /"type"\s*:\s*"(sticky_note|shape|frame|connector|text|card|app_card)"/.test(String(text).slice(0, 20000))) return "miro";
    return null;
  }

  function cvBase64(bytes) {
    let out = "";
    for (let i = 0; i < bytes.length; i += 0x8000) out += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    return btoa(out);
  }

  //: Ask the server to read `body` (`{format, content}` or `{format, data_b64}`) and draw the answer. One undo step.
  async function cvRun(body, at = wbViewCentre(), name = "", kept = null) {
    let got;
    try {
      got = await apiJson("/whiteboard/convert", { method: "POST", body: JSON.stringify(body) });
    } catch (err) {
      toast(err.message || "That file could not be read.", "info");
      return 0;
    }
    if (got.kind === "sequence") return wbImportMermaidSequence(null, at, got.sequence);
    if (got.kind === "emf") return cvEmf(got, name, at, kept);
    return wbImportMermaid(null, at, got.graph);
  }

  //: An EMF is not drawn (no browser decodes one and no MIT pure-Python renderer exists, see `inspect_emf`). The
  //: board gets a note box that says so and names the file's size, so nothing is silently dropped.
  async function cvEmf(info, name, at, kept = null) {
    const link = kept ? `\nOriginal file: ${new URL(`/files/${kept}`, location.origin).href}` : "";
    const words = `${name || "A file"} is an EMF picture, ${info.width} by ${info.height}. ${info.message}${link}`;
    await wbRecordGesture(async () => {
      await wbCreateObject("text", { content: words, bg: "#fff4a3", border_color: "#e8d56a", color: "#2a2a1f" }, Math.round(at[0] - 160), Math.round(at[1] - 55), 320, kept ? 140 : 110);
    });
    renderWhiteboardNow();
    toast(info.message, "info");
    wbAnnounce(info.message);
    return 1;
  }

  //: The original is kept as a file on a note of its own (`POST /entries/{id}/files`, a download only: the server
  //: sends it as a generic type, as an attachment, with no sniffing), so nothing is lost for want of a renderer.
  //: Null when it could not be stored; the note box still says what the file is.
  async function cvKeepEmf(file) {
    try {
      const note = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: `EMF picture: ${file.name}`, tags: [], defer_filing: true }) });
      const body = new FormData();
      body.append("file", file, file.name);
      const saved = await apiJson(`/entries/${note.id}/files`, { method: "POST", body });
      return saved?.attachments?.[0]?.id ?? null;
    } catch {
      return null;
    }
  }

  async function cvImportEmf(file) {
    const bytes = new Uint8Array(await file.arrayBuffer());
    const kept = await cvKeepEmf(file);
    return cvRun({ format: "emf", data_b64: cvBase64(bytes) }, wbViewCentre(), file.name, kept);
  }

  wbFmtState.convert = { sniff: cvSniff, run: cvRun, importEmf: cvImportEmf, keepEmf: cvKeepEmf, base64: cvBase64 };

  //: The other way: the board written as PlantUML text, folded in from whiteboard-plantuml.js to keep the boards pack's
  //: request count at its ratchet (tests/test_static_warm_333.py) after the map drag split added a file.
  // The board's joined shapes written as PlantUML text (L-whiteboard-41). The reading
  // of PlantUML is the server's (`wb_convert.py`); this is the other way, next to the Mermaid writer in
  // whiteboard-interchange.js and fed by the same `wbBoardToMermaid.graph`, so the two say the same things. No renderer is
  // needed: the text is for a PlantUML tool, or a person, to read. The writer is pure; `export` saves it.

  //: Words safe in a PlantUML quoted name: the quote, a line break and the backslash would end or bend it.
  const puWords = (text) => String(text || "").replace(/["\\]/g, " ").replace(/\s+/g, " ").trim().slice(0, 120) || " ";

  //: A rectangle, a diamond (a decision) or a circle, each with the board's words, then the connectors:
  //: `-->` where the board has an arrow end, `--` where it has none, a dashed line `..>` and `..`. Frames are
  //: `package`s round what they hold. Pure: `graph` is `wbBoardToMermaid.graph`'s answer.
  function puText(graph) {
    const kinds = { rect: "rectangle", diamond: "diamond", circle: "circle" };
    const declare = (n, pad) => `${pad}${kinds[n.shape] || "rectangle"} "${puWords(n.words)}" as ${n.id}`;
    const lines = ["@startuml"];
    for (const { title, nodes } of graph.frames.values()) {
      lines.push(`package "${puWords(title)}" {`, ...nodes.map((n) => declare(n, "  ")), "}");
    }
    lines.push(...graph.loose.map((n) => declare(n, "")));
    for (const e of graph.edges) {
      const bar = e.dashed ? ".." : "--";
      lines.push(`${e.from} ${bar}${e.arrow ? ">" : ""} ${e.to}${e.label ? ` : ${puWords(e.label)}` : ""}`);
    }
    lines.push("@enduml");
    return lines.join("\n") + "\n";
  }

  async function puExport() {
    const graph = wbBoardToMermaid.graph(wbState, wbCardTitleForExport, wbMermaidFrameOf);
    if (!graph.edges.length) {
      toast("Nothing on this board is joined by a connector, so there is no PlantUML to write.");
      return;
    }
    await saveFile(wbExportFileName("whole", "puml"), new Blob([puText(graph)], { type: "text/plain" }));
  }

  wbFmtState.plantuml = { text: puText, export: puExport };
})();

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
