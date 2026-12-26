//: What a drawn diagram says, for a screen reader (L-documents-275). The picture is an <img>, whose alt is only its kind and title;
//: the labels drawn in it, in order, go in a hidden line the image is described by. Loads with mermaid-draw.js (the `mermaid` bundle).
(() => {
  let count = 0;
  function mermaidSaid(img, svg) {
    const words = [...new DOMParser().parseFromString(svg, "image/svg+xml").querySelectorAll("text, foreignObject")]
      .map((el) => el.textContent.replace(/\s+/g, " ").trim()).filter(Boolean).filter((t, i, all) => all.indexOf(t) === i).join(", ");
    if (!words) return null;
    const said = Object.assign(document.createElement("span"), { className: "visually-hidden", textContent: words.slice(0, 600) });
    said.id = `mmd-said-${++count}`;
    img.setAttribute("aria-describedby", said.id);
    return said;
  }
  window.mermaidSaid = mermaidSaid;
})();
