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
  //: **Settings, Help, Credits**: every library the app is built on, from
  //: frontend/credits.json (scripts/build_credits.py writes it from docs/THIRD_PARTY.md;
  //: tests/test_credits.py holds the two equal). Drawn the first time the fold opens:
  //: a group head per part, then a row per library with its licence and source link.
  let creditsLoad = null;
  helpPage.credits = function renderCredits() {
    const fold = $("credits-fold");
    const box = $("credits-list");
    if (!fold || !box || fold.dataset.wired) return;
    fold.dataset.wired = "1";
    const draw = () => {
      if (!fold.open || creditsLoad) return;
      creditsLoad = api("/credits.json", { silent: true })
        .then((answer) => (answer.ok ? answer.json() : Promise.reject(new Error(String(answer.status)))))
        .then((data) => {
          const parts = [];
          for (const group of data.groups || []) {
            const head = document.createElement("h4");
            head.className = "setting-subhead";
            head.textContent = group.title;
            const list = document.createElement("ul");
            list.className = "credits-rows";
            for (const row of group.rows) {
              const item = document.createElement("li");
              const name = document.createElement("a");
              name.href = row.source;
              name.target = "_blank";
              name.rel = "noopener noreferrer";
              name.textContent = row.name;
              const licence = document.createElement("span");
              licence.className = "muted";
              licence.textContent = row.licence;
              item.append(name, licence);
              list.append(item);
            }
            parts.push(head, list);
          }
          box.replaceChildren(...parts);
          box.removeAttribute("aria-busy");
        })
        .catch(() => {
          creditsLoad = null;
          const line = document.createElement("p");
          line.className = "muted";
          line.textContent = "The credits did not load. The full list is in docs/THIRD_PARTY.md.";
          box.replaceChildren(line);
          box.removeAttribute("aria-busy");
        });
    };
    fold.addEventListener("toggle", draw);
    draw();
  };

  Object.assign(window, { helpPage });
})();
