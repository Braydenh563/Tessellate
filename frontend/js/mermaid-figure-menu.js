//: The one menu on every drawn diagram (L-documents-308): in a chat answer, in a document's Read view and in Live.
//: Loads with mermaid-draw.js (the `mermaid` bundle), which calls `mermaidShow.menu` each time a picture is shown.
//: The exports are diagram-embed.js's `out`, not a second rasteriser; this file only chooses and words the rows.
(() => {
  //: A figure inside the builder is its own surface and keeps its own tools.
  const wanted = (figure) => !figure.closest(".dgm-picture, .dgm-template-figure");

  //: diagram-embed.js and its `diagramModel` come with the Library bundle, which a chat answer may be drawn before: ask for it first.
  async function embedTools() {
    if ((await ensureModule("library")) && (await ensureModule("diagramEmbed"))) return diagramModel.embed;
    toast("The diagram tools did not load. Try again.", "info");
    return null;
  }

  //: A reply's diagram cannot be written back into the message, so "open" makes a diagram document of it (1546 D6) and edits that.
  async function asDiagram(source) {
    try {
      const doc = await apiJson("/documents", { method: "POST", body: JSON.stringify({ title: mermaidAltFor(source).replace(/:.*/, ""), content: source, file_type: "mmd" }) });
      switchTab("documents");
      await openDocument(doc.id);
      offerCreateUndo(doc);
    } catch (error) {
      toast(error.message || voiceLine("failed", "make the diagram"), true);
    }
  }

  //: A Read view fence has no place to write to either: the editor opens on a copy and Save to Library keeps what it holds.
  async function openCopy(source) {
    return (await embedTools())?.open({ source, title: "Diagram copy" });
  }

  //: `figure.mermaidHost` is how a surface that can write back (the Live widget) supplies `edit` and `save`.
  function rowsFor(figure, source) {
    const out = (how) => async () => (await embedTools())?.out(how, source, mermaidAltFor(source).replace(/:.*/, ""));
    const host = figure.mermaidHost || {};
    //: Asked when the row is pressed, not when it is built: the figure may not be in the page yet when its picture arrives.
    const inReply = () => !!figure.closest(".step-answer, .answer");
    const edit = host.edit || (() => (inReply() ? asDiagram(source) : openCopy(source)));
    const save = host.save || (async () => (await embedTools())?.save(source));
    return [
      { label: "ph:image Copy as image", group: "copy", run: out("picture") },
      { label: "ph:copy Copy source", group: "copy", run: async () => (await copyToClipboard(source)) && toast(voiceLine("done", "Copied the Mermaid source")) },
      { label: "ph:file-svg Save as SVG", group: "file", run: out("svg") },
      { label: "ph:file-png Save as PNG", group: "file", run: out("png") },
      { label: host.edit ? "ph:squares-four Edit as blocks" : inReply() ? "ph:squares-four Open as a diagram" : "ph:squares-four Open a copy in the diagram editor", group: "open", run: edit },
      { label: "ph:books Save to Library", group: "open", run: save },
    ];
  }

  //: Put the ... button on a drawn figure; a redraw empties the figure, so each picture makes its own.
  function mermaidFigureMenu(figure, source) {
    if (!wanted(figure)) return;
    figure.querySelector(":scope > .md-mermaid-tools")?.remove();
    const menu = kebabMenu(rowsFor(figure, source), "Diagram actions");
    menu.classList.add("md-mermaid-tools");
    //: The Live figure's own press puts the caret in the fence; the menu is not that press.
    menu.addEventListener("mousedown", (event) => event.stopPropagation());
    figure.append(menu);
  }

  //: A property of `mermaidShow`, which calls it, as `mermaidShow.links` is: no new name in the shared scope.
  mermaidShow.menu = mermaidFigureMenu;
})();
