//: A drawn diagram's actions menu (L-documents-308): a reply's diagram in Chat and Ask, and a diagram in a document's Live view,
//: copy or save the picture from the figure itself, as the diagram builder's ... menu does. Loads with mermaid-draw.js (the
//: `mermaid` bundle). The exports are diagram-embed.js's `out`, loaded on the first press; its registration is in
//: documents-mermaid.js, so the `library` bundle comes first (as library-render.js does for a saved diagram).
(() => {
  const ROWS = [["ph:image Copy as picture", "picture"], ["ph:file-png Download as .png", "png"], ["ph:file-svg Download as .svg", "svg"], ["ph:copy Copy as Mermaid", "mermaid"]];
  const run = (how, source, name) => async () => (await ensureModule("library")) && (await ensureModule("diagramEmbed")) && diagramModel.embed.out(how, source, name);

  //: The menu alone, for a host that places it (the Live figure), or with `lead` (the reply's Open as a diagram) in one line under the picture.
  mermaidFill.menu = (source, lead = null, name = "") => {
    const title = name || mermaidAltFor(source).replace(/:.*/, "") || "diagram";
    const menu = kebabMenu(ROWS.map(([label, how]) => ({ label, run: run(how, source, title) })), "Diagram actions");
    menu.classList.add("md-mermaid-menu");
    if (!lead) return menu;
    const line = document.createElement("div");
    line.className = "md-mermaid-actions";
    line.append(lead, menu);
    return line;
  };
})();
