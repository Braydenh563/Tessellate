// help-page.js: a Guide topic's text drawn as a page (the owner, 2026-12-22: "walls of text"), for the manual and
// Settings, Help alike. `ai/help_page.py` holds the shape: a sentence or two, then "## Heading" and "- line". Lazy,
// fetched with whichever of the two opens first. DOM nodes only; `fill(element, text)` puts the words in, so Settings
// can draw its key caps and mark the words searched for.
(() => {
  function helpPage(text, fill = (el, words) => el.append(words)) {
    const out = [];
    let list = null;
    for (const line of String(text || "").split("\n")) {
      if (!line.trim()) continue;
      const tag = line.startsWith("## ") ? "h5" : line.startsWith("- ") ? "li" : "p";
      const el = document.createElement(tag);
      fill(el, tag === "p" ? line : line.slice(tag === "h5" ? 3 : 2));
      if (tag === "li") {
        if (!list) out.push((list = document.createElement("ul")));
        list.append(el);
      } else {
        list = null;
        out.push(el);
      }
    }
    return out;
  }
  Object.assign(window, { helpPage });
})();
