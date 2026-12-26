//: A drawn diagram's actions menu (L-documents-308): a reply's diagram in Chat and Ask, and a diagram in a document's Live view,
//: copy or save the picture from the figure itself, as the diagram builder's ... menu does. Loads with mermaid-draw.js (the
//: `mermaid` bundle). The exports are diagram-embed.js's `out`, loaded on the first press; its registration is in
//: documents-mermaid.js, so the `library` bundle comes first (as library-render.js does for a saved diagram).
(() => {
  const ROWS = [["ph:image Copy as picture", "picture"], ["ph:file-png Download as .png", "png"], ["ph:file-svg Download as .svg", "svg"], ["ph:copy Copy as Mermaid", "mermaid"]];
  //: Under a reply's or a note's heading, the diagram is that heading's; its kind only names the file (L-general-5521).
  const run = (how, source, name, menu) => async () => {
    if (!(await ensureModule("pictureFrame"))) return toast("The part that saves files could not be loaded.", true, { action: ["Try again", run(how, source, name, menu)] });
    const title = name || saveFile.picture.headingOver(menu().closest(".md-mermaid-actions")?.previousElementSibling);
    return (await ensureModule("library")) && (await ensureModule("diagramEmbed")) && diagramModel.embed.out(how, source, title, mermaidAltFor(source).replace(/:.*/, ""));
  };

  //: The menu alone, for a host that places it (the Live figure), or with `lead` (the reply's Open as a diagram) in one line under the picture.
  mermaidFill.menu = (source, lead = null, name = "") => {
    const menu = kebabMenu(ROWS.map(([label, how]) => ({ label, run: run(how, source, name, () => menu) })), "Diagram actions");
    menu.classList.add("md-mermaid-menu");
    if (!lead) return menu;
    const line = document.createElement("div");
    line.className = "md-mermaid-actions";
    line.append(lead, menu);
    return line;
  };
})();
