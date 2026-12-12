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
    toast("Board exported as PlantUML.");
  }

  wbFmtState.plantuml = { text: puText, export: puExport };
})();
