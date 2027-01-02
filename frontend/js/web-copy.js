// web-copy.js: notes as one web page anybody can open. One .html file holds a list, a search, the notes with their pictures and the
// links between them, and a map of those links. It asks nothing of a network (its own policy refuses one), so it reads the same on a
// phone, on a stick, or in twenty years with no Tessellate anywhere.
//
// Lazy (lazy-entries.js `LAZY_MODULES.webCopy`), loaded on the first press. A note is drawn by the documents' own page renderer and
// cleaned by the exports' own cleaner (documents-print.js, documents-export-ops.js), and the shell and its type are the HTML
// export's (documents-export.js), so a table or a callout looks here as it does in a saved document.
//
// **What never goes in**: a private note, and any note's number in the notebook. A link to a note that is not in the page stays as the
// words its writer typed.

(() => {
  //: Pictures are drawn down to this before they are written in, and past the budget a picture becomes its name.
  const PICTURE_EDGE = 1600;
  const PICTURE_KEEP = 300 * 1024;
  const PICTURE_BUDGET = 40 * 1024 * 1024;
  //: Notes drawn at once: each waits about a tenth of a second for its pictures and diagrams to settle.
  const AT_ONCE = 16;
  //: A map of more than this is a cloud of dots, and laying it out would hold the page.
  const MAP_MOST = 400;

  const POLICY = `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; font-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">\n`;

  const el = (tag, className = "", text = "") => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  };

  // WEB-COPY-PAGE-BEGIN
  const PAGE_CSS = `
body { padding: 0; }
main { max-width: none; }
.web { display: grid; grid-template-columns: 20rem minmax(0, 1fr); min-height: 100vh; }
.web-side { position: sticky; top: 0; align-self: start; height: 100vh; overflow-y: auto; padding: 1.5rem 1rem 3rem; border-right: 1px solid var(--rule); background: var(--inner); font: 0.95rem/1.45 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
.web-side h1 { margin: 0 0.5rem 0.2rem; font-size: 1.25rem; overflow-wrap: anywhere; }
.web-side h1 a { color: inherit; text-decoration: none; }
.web-facts { margin: 0 0.5rem 1rem; color: var(--muted); font-size: 0.85rem; }
.web-find { display: none; margin: 0 0 0.4rem; }
.js .web-find { display: block; }
.web-find input { width: 100%; padding: 0.55rem 0.7rem; border: 1px solid var(--muted); border-radius: 6px; background: var(--ground); color: var(--ink); font: inherit; }
.web-said { min-height: 1.4em; margin: 0 0.5rem; color: var(--muted); font-size: 0.85rem; }
.web-group { margin: 1rem 0.5rem 0.25rem; color: var(--muted); font-size: 0.85rem; font-weight: 600; }
.web-dot { display: inline-block; width: 0.6em; height: 0.6em; margin-right: 0.5em; vertical-align: 0.05em; }
.web-side ul { margin: 0; padding: 0; list-style: none; }
.web-side li a { display: block; padding: 0.35rem 0.5rem; border-radius: 6px; color: var(--ink); text-decoration: none; overflow-wrap: anywhere; }
.web-side li a:hover { background: var(--rule); }
.web-side li a[aria-current] { background: color-mix(in srgb, var(--accent) 14%, transparent); font-weight: 600; }
.web-side li small { display: block; color: var(--muted); }
.web-side li a[aria-current] small { color: inherit; }
.web mark { padding: 0; background: none; color: inherit; font-weight: 700; text-decoration: underline; }
.web :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.web-main { min-width: 0; padding: 3rem 2rem 6rem; }
.web-main > * { max-width: 42rem; margin-left: auto; margin-right: auto; }
.web-main > .web-cover { max-width: 60rem; }
.web-main article { padding-bottom: 3rem; }
.web-main article + article { padding-top: 3rem; border-top: 1px solid var(--rule); }
.js .web-main article { display: none; padding: 0; border: 0; scroll-margin-top: 100vh; }
.js .web-main article.on { display: block; }
.js.reading .web-cover { display: none; }
.web-back { display: none; font: 0.95rem system-ui, sans-serif; }
.web-main h2 { margin: 0 0 0.3em; font-size: 2rem; overflow-wrap: anywhere; }
.web-main h3 { font-size: 1.5rem; }
.web-main h4 { font-size: 1.2rem; }
.web-main h5, .web-main h6 { font-size: 1rem; }
.web-main p, .web-main li { overflow-wrap: anywhere; }
@media (min-width: 761px) { .web-side h1 + .web-facts { display: none; } .web-side h1 { margin-bottom: 1rem; } }
.web-main .web-facts { margin: 0 0 2rem; font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
.web-main h2:focus { outline: none; }
.web-main .md-mermaid img { padding: 0.75rem; border-radius: 6px; background: #fff; }
.web-links { margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--rule); font: 0.95rem/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
.web-links h3 { margin: 1rem 0 0.4rem; color: var(--muted); font-size: 0.85rem; }
.web-links ul { margin: 0; padding: 0; list-style: none; }
.web-links li { margin: 0.35rem 0; }
.web-links small { color: var(--muted); }
.web-map { width: 100%; height: auto; margin-top: 1.5rem; }
.web-map line { stroke: var(--muted); stroke-opacity: 0.45; }
.web-map circle { stroke: var(--ground); stroke-width: 1.5; }
.web-map a:hover circle, .web-map a:focus-visible circle { stroke: var(--ink); stroke-width: 2.5; }
.web-map text { fill: var(--ink); font: 13px system-ui, sans-serif; paint-order: stroke; stroke: var(--ground); stroke-width: 4px; pointer-events: none; }
@media (max-width: 760px) {
  .web { display: block; }
  .web-side { position: static; height: auto; border: 0; }
  .js .web-side { min-height: 100vh; }
  .js.reading .web-side, .js .web-main { display: none; }
  .js.reading .web-main { display: block; }
  .web-main { padding: 1rem 1.25rem 4rem; }
  .js .web-back { display: block; margin-bottom: 1rem; padding: 0.6rem 0; }
  .web-side li a { padding: 0.65rem 0.5rem; }
  .web-find input { font-size: 16px; }
}
@media print {
  .web { display: block; }
  .web-side, .web-back { display: none; }
  .js .web-main, .js .web-main article { display: block; }
  .web-main article { break-before: page; }
  .js.reading .web-main article:not(.on) { display: none; }
}
`;

  //: The page's own script, as text: it runs in the saved file, where none of the app is. It only shows, hides and finds; with it
  //: turned off the page is the list and every note under it.
  const PAGE_SCRIPT = `(function () {
  var root = document.documentElement, all = function (sel, from) { return [].slice.call((from || document).querySelectorAll(sel)); };
  var box = document.querySelector(".web-find input"), said = document.querySelector(".web-said"), main = document.querySelector(".web-main");
  var plain = function (text) { return text.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase(); };
  var rows = all(".web-side li").map(function (li) {
    var link = li.querySelector("a"), note = document.getElementById(link.getAttribute("href").slice(1));
    return { li: li, link: link, note: note, name: link.textContent, title: plain(link.textContent), text: null };
  });
  var groups = all(".web-side section");
  root.classList.add("js");
  function show(focus) {
    var id = "", at = null;
    try { id = decodeURIComponent(location.hash.slice(1)); } catch (e) {}
    at = id ? document.getElementById(id) : null;
    var note = at && at.closest("article");
    rows.forEach(function (row) {
      row.note.classList.toggle("on", row.note === note);
      if (row.note === note) { row.link.setAttribute("aria-current", "page"); if (row.link.offsetParent) row.link.scrollIntoView({ block: "nearest" }); document.title = row.name + " \\u00b7 " + root.dataset.name; }
      else row.link.removeAttribute("aria-current");
    });
    root.classList.toggle("reading", Boolean(note));
    if (!note) { document.title = root.dataset.name; return; }
    if (at === note) window.scrollTo(0, 0); else at.scrollIntoView();
    if (focus && at === note) note.querySelector("h2").focus({ preventScroll: true });
  }
  function piece(row, words) {
    var small = document.createElement("small"), text = row.whole, low = row.flat, at = -1, hit = "";
    words.forEach(function (word) { var k = low.indexOf(word); if (k >= 0 && (at < 0 || k < at)) { at = k; hit = word; } });
    if (at < 0) return null;
    var from = Math.max(0, at - 30);
    if (from) from = low.lastIndexOf(" ", from) + 1;
    var mark = document.createElement("mark");
    mark.textContent = text.slice(at, at + hit.length);
    small.append((from ? "\\u2026" : "") + text.slice(from, at), mark, text.slice(at + hit.length, at + hit.length + 60) + "\\u2026");
    return small;
  }
  function find() {
    var words = plain(box.value).split(/\\s+/).filter(Boolean), count = 0;
    rows.forEach(function (row) {
      if (words.length && row.text === null) {
        var copy = row.note.querySelector(".web-prose").cloneNode(true);
        all("p,li,h3,h4,h5,h6,td,th,pre,div,figure,br,.visually-hidden", copy).forEach(function (block) { block.before(" "); block.append(" "); });
        row.whole = copy.textContent.replace(/\\s+/g, " ").trim().normalize("NFC");
        row.flat = plain(row.whole);
        if (row.flat.length !== row.whole.length) row.whole = row.flat;
        row.text = plain(row.note.textContent);
      }
      var on = words.every(function (word) { return row.text.indexOf(word) >= 0; });
      var old = row.link.querySelector("small");
      if (old) old.remove();
      row.li.hidden = words.length > 0 && !on;
      if (words.length && on) {
        count += 1;
        var bit = piece(row, words);
        if (bit) row.link.append(bit);
      }
    });
    groups.forEach(function (group) { group.hidden = !group.querySelector("li:not([hidden])"); });
    said.textContent = !words.length ? "" : count ? count + (count === 1 ? " note" : " notes") : "Nothing found";
  }
  box.addEventListener("input", find);
  box.closest("form").addEventListener("submit", function (e) {
    e.preventDefault();
    var first = rows.filter(function (row) { return !row.li.hidden; });
    var named = first.filter(function (row) { return row.title.indexOf(plain(box.value).trim()) >= 0; });
    if (box.value.trim() && first.length) location.hash = (named[0] || first[0]).link.getAttribute("href");
  });
  document.addEventListener("keydown", function (e) {
    var typing = e.target === box;
    if (e.key === "/" && !typing && !e.ctrlKey && !e.metaKey && box.offsetParent) { e.preventDefault(); box.focus(); box.select(); }
    else if (e.key === "Escape" && typing && box.value) { box.value = ""; find(); }
    else if ((e.key === "ArrowDown" || e.key === "ArrowUp") && e.target.closest(".web-side")) {
      var stops = [box].concat(rows.filter(function (row) { return !row.li.hidden; }).map(function (row) { return row.link; }));
      var next = stops[stops.indexOf(e.target) + (e.key === "ArrowDown" ? 1 : -1)];
      if (next) { e.preventDefault(); next.focus(); }
    }
  });
  window.addEventListener("hashchange", function () { show(true); });
  show(false);
})();`;

  //: **Where each note sits on the map**: notes push apart, a link pulls, and a category gathers. No chance in it, so the same notes
  //: make the same map. `links` is pairs of indexes, `groups` each note's category number. Answers points inside `width` by `height`.
  function mapPlaces(groups, links, width, height) {
    const count = groups.length;
    const kinds = Math.max(1, new Set(groups).size);
    const homes = groups.map((group) => {
      const turn = (group / kinds) * Math.PI * 2;
      return kinds === 1 ? [0, 0] : [Math.cos(turn) * 0.62, Math.sin(turn) * 0.62];
    });
    //: A sunflower's spiral round its category's place: near its own, and never two on one spot.
    const seen = new Map();
    const at = groups.map((group, k) => {
      const n = (seen.get(group) || 0) + 1;
      seen.set(group, n);
      const reach = 0.05 * Math.sqrt(n);
      return [homes[k][0] + Math.cos(n * 2.399963) * reach, homes[k][1] + Math.sin(n * 2.399963) * reach];
    });
    const near = 1.5 / Math.sqrt(count);
    const rounds = count > 200 ? 120 : 260;
    for (let round = 0; round < rounds; round++) {
      const push = at.map(() => [0, 0]);
      for (let a = 0; a < count; a++) {
        for (let b = a + 1; b < count; b++) {
          const x = at[a][0] - at[b][0];
          const y = at[a][1] - at[b][1];
          const far = Math.max(1e-4, x * x + y * y);
          const force = (near * near * 0.6) / far;
          push[a][0] += x * force; push[a][1] += y * force;
          push[b][0] -= x * force; push[b][1] -= y * force;
        }
        push[a][0] += (homes[a][0] - at[a][0]) * 0.35;
        push[a][1] += (homes[a][1] - at[a][1]) * 0.35;
      }
      for (const [a, b] of links) {
        const x = at[a][0] - at[b][0];
        const y = at[a][1] - at[b][1];
        const pull = Math.max(0, Math.hypot(x, y) - near) * 0.5;
        push[a][0] -= x * pull; push[a][1] -= y * pull;
        push[b][0] += x * pull; push[b][1] += y * pull;
      }
      const step = 0.12 * (1 - round / rounds) + 0.002;
      push.forEach(([x, y], k) => {
        const size = Math.hypot(x, y) || 1;
        const move = Math.min(size, step) / size;
        at[k][0] += x * move; at[k][1] += y * move;
      });
    }
    const span = (axis) => [Math.min(...at.map((p) => p[axis])), Math.max(...at.map((p) => p[axis]))];
    const [[left, right], [top, bottom]] = [span(0), span(1)];
    const fit = (value, low, high, size, edge) => (high - low < 1e-6 ? size / 2 : edge + ((value - low) / (high - low)) * (size - 2 * edge));
    return at.map(([x, y]) => [Math.round(fit(x, left, right, width, 70)), Math.round(fit(y, top, bottom, height, 34))]);
  }
  // WEB-COPY-PAGE-END

  // --- the notes ----------------------------------------------------------------------------------------------------------------

  const dayWords = (when) => new Date(when).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });

  //: A category's colour as the page needs it: worked out here, where the theme's names mean something.
  function colourOf(category) {
    const probe = document.body.appendChild(el("i"));
    probe.hidden = true;
    probe.style.color = categoryDotColour(category) || "";
    const colour = getComputedStyle(probe).color;
    probe.remove();
    return colour;
  }

  //: The text to draw: no title line (it is the note's heading), no properties, and a note or a file shown inside this one as a link
  //: or a picture. What another note says is not copied in: it may be private, and its own place in the page is a press away.
  function textOf(note) {
    const text = note.title ? bodyWithoutTitleLine(note.content) : stripFrontmatter(note.content);
    return text.replace(/!\[\[([^[\]\n]{1,300})\]\]/g, (whole, name) => {
      const file = (note.attachments || []).find((one) => one.filename.toLowerCase() === name.split("|")[0].trim().toLowerCase());
      if (!file) return `[[${name}]]`;
      file.placed = true;
      return file.is_image ? `![${file.filename.replace(/[[\]]/g, "")}](/files/${file.id})` : file.filename;
    });
  }

  //: The drawn note, ready for a file: links between notes join up, headings start under the note's own, and every id is the note's
  //: own, since two notes may each have a "Plan" heading and share one page.
  function cleanNote(host, key, keys) {
    const linkTo = (id, words) => {
      const link = el("a", "", words);
      link.setAttribute("href", `#${keys.get(id)}`);
      return link;
    };
    for (const button of host.querySelectorAll(".wiki-link[data-wiki]")) {
      const target = resolveWikiTarget(button.dataset.wiki);
      if (target?.kind === "note" && keys.has(target.entry.id)) button.replaceWith(linkTo(target.entry.id, button.textContent));
    }
    for (const link of host.querySelectorAll('a[href^="#/"]')) {
      const id = Number(/^#\/notes\/(\d+)/.exec(link.getAttribute("href"))?.[1]);
      link.replaceWith(keys.has(id) ? linkTo(id, link.textContent) : link.textContent);
    }
    //: A drawn diagram lives at an address of this page only.
    window.mermaidInlineForExport?.(host, host);
    docExportClean(host);
    const own = new Map([...host.querySelectorAll("[id]")].map((node) => [node.id, `${key}-${node.id}`]));
    const mine = new Set(keys.values());
    for (const link of host.querySelectorAll('a[href^="#"]')) {
      const to = decodeURIComponent(link.getAttribute("href").slice(1));
      if (own.has(to)) link.setAttribute("href", `#${own.get(to)}`);
      else if (!mine.has(to)) link.removeAttribute("href");
    }
    for (const node of host.querySelectorAll("[id]")) node.id = own.get(node.id);
    for (const node of host.querySelectorAll("[aria-describedby]")) node.setAttribute("aria-describedby", own.get(node.getAttribute("aria-describedby")) || "");
    //: From the last level up, so a heading moved down is not met again as the next level.
    for (const level of [4, 3, 2, 1]) {
      for (const head of [...host.querySelectorAll(`h${level}`)]) {
        const lower = document.createElement(`h${level + 2}`);
        for (const { name, value } of [...head.attributes]) lower.setAttribute(name, value);
        lower.append(...head.childNodes);
        head.replaceWith(lower);
      }
    }
    return host;
  }

  //: A photo from a phone is several megabytes and is read here at a column's width.
  async function smaller(blob) {
    if (blob.size <= PICTURE_KEEP || !/^image\/(?:jpeg|png|webp)$/.test(blob.type)) return blob;
    try {
      const picture = await createImageBitmap(blob);
      const scale = Math.min(1, PICTURE_EDGE / Math.max(picture.width, picture.height));
      const canvas = Object.assign(document.createElement("canvas"), { width: Math.round(picture.width * scale), height: Math.round(picture.height * scale) });
      canvas.getContext("2d").drawImage(picture, 0, 0, canvas.width, canvas.height);
      picture.close();
      const made = await new Promise((done) => canvas.toBlob(done, "image/webp", 0.82));
      return made && made.size < blob.size ? made : blob;
    } catch {
      return blob; // a picture this browser cannot draw goes in as it is
    }
  }

  async function articleOf(note, key, keys, near, colour) {
    const article = el("article");
    article.id = key;
    const head = el("h2", "", note.webName);
    head.tabIndex = -1;
    const facts = [note.category, dayWords(note.created_at), ...(note.tags || []).map((tag) => `#${tag}`)].filter(Boolean).join(" · ");
    const body = el("div", "web-prose");
    const drawn = await docPaper.text(textOf(note), (host) => cleanNote(host, key, keys));
    body.append(...drawn.childNodes);
    for (const file of note.attachments || []) {
      if (file.placed) continue;
      if (file.is_image) {
        const picture = Object.assign(el("img"), { alt: file.filename });
        picture.setAttribute("src", `/files/${file.id}`);
        body.appendChild(el("figure")).append(picture);
      } else body.append(el("p", "doc-export-missing", `File not included: ${file.filename}`));
    }
    const line = el("p", "web-facts", facts);
    if (note.category) line.prepend(dotOf(colour));
    article.append(head, line, body);
    if (/^https?:/i.test(note.source_url || "")) {
      const from = body.appendChild(el("p", "", "From "));
      from.append(Object.assign(el("a", "", note.source_title || note.source_url), { href: note.source_url }));
    }
    const links = el("nav", "web-links");
    links.setAttribute("aria-label", "Linked notes");
    for (const [words, list] of [["Links to", near.out], ["Linked from", near.in]]) {
      if (!list.length) continue;
      const ul = el("ul");
      for (const one of list) {
        const li = ul.appendChild(el("li"));
        const link = el("a", "", one.name);
        link.setAttribute("href", `#${one.key}`);
        li.append(link, ...(one.reason ? [" ", el("small", "", one.reason)] : []));
      }
      links.append(el("h3", "", words), ul);
    }
    if (links.childNodes.length) article.append(links);
    return article;
  }

  //: Who links to whom inside this page. A link is stored once and told by both its notes, so it is counted by its number.
  function linksIn(notes, keys) {
    const near = new Map(notes.map((note) => [note.id, { out: [], in: [] }]));
    const pairs = new Map();
    const nameOf = new Map(notes.map((note) => [note.id, note.webName]));
    for (const note of notes) {
      for (const link of note.links || []) {
        if (!keys.has(link.entry_id)) continue;
        near.get(note.id)[link.direction === "in" ? "in" : "out"].push({ key: keys.get(link.entry_id), name: nameOf.get(link.entry_id), reason: link.reason || "" });
        pairs.set(link.link_id, [note.id, link.entry_id]);
      }
    }
    return { near, pairs: [...pairs.values()] };
  }

  function mapOf(notes, keys, pairs, colours) {
    if (pairs.length < 2 || notes.length > MAP_MOST) return null;
    const svg = (tag, attributes) => {
      const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
      for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
      return node;
    };
    const [width, height] = [960, 560];
    const names = [...colours.keys()];
    const index = new Map(notes.map((note, k) => [note.id, k]));
    const links = pairs.map(([a, b]) => [index.get(a), index.get(b)]);
    const places = mapPlaces(notes.map((note) => names.indexOf(note.category)), links, width, height);
    const degree = notes.map(() => 0);
    for (const pair of links) for (const k of pair) degree[k] += 1;
    const picture = svg("svg", { class: "web-map", viewBox: `0 0 ${width} ${height}`, role: "group", "aria-label": "Map of the links between these notes" });
    for (const [a, b] of links) picture.append(svg("line", { x1: places[a][0], y1: places[a][1], x2: places[b][0], y2: places[b][1] }));
    //: The most linked notes are named, and only where the name has room.
    const radius = (k) => Math.min(13, 5 + degree[k] * 0.9);
    const taken = [];
    const named = new Set();
    const nameAt = (k) => {
      const words = notes[k].webName.length > 26 ? `${notes[k].webName.slice(0, 25).trimEnd()}…` : notes[k].webName;
      const half = words.length * 3.6;
      const [cx, cy] = places[k];
      const off = radius(k) + 6;
      //: Over its dot, under it, beside it or at a corner: the first place that covers no other name and no dot.
      for (const [x, y] of [[cx, cy - off], [cx, cy + off + 8], [cx + off + half, cy + 4], [cx - off - half, cy + 4],
        [cx - off - half, cy + off + 4], [cx + off + half, cy + off + 4], [cx - off - half, cy - off + 4], [cx + off + half, cy - off + 4]]) {
        const [left, right] = [x - half, x + half];
        if (left < 4 || right > width - 4 || y < 14 || y > height - 4) continue;
        if (taken.some(([from, to, line]) => right > from && left < to && Math.abs(line - y) < 16)) continue;
        if (places.some(([px, py], at) => at !== k && px + radius(at) + 2 > left && px - radius(at) - 2 < right && py + radius(at) > y - 12 && py - radius(at) < y + 4)) continue;
        taken.push([left, right, y]);
        return { words, x, y };
      }
      return null;
    };
    const texts = [];
    for (const k of degree.map((_, at) => at).sort((a, b) => degree[b] - degree[a]).slice(0, 24)) {
      const spot = degree[k] ? nameAt(k) : null;
      if (!spot) continue;
      named.add(k);
      const text = svg("text", { x: spot.x, y: spot.y, "text-anchor": "middle", "aria-hidden": "true" });
      text.textContent = spot.words;
      texts.push(text);
    }
    notes.forEach((note, k) => {
      const link = svg("a", { href: `#${keys.get(note.id)}`, "aria-label": note.webName });
      const title = svg("title", {});
      title.textContent = note.webName;
      link.append(title, svg("circle", { cx: places[k][0], cy: places[k][1], r: radius(k), fill: colours.get(note.category) }));
      picture.append(link);
    });
    picture.append(...texts);
    return picture;
  }

  function sideOf(title, facts, notes, keys, colours) {
    const side = el("nav", "web-side");
    side.setAttribute("aria-label", "Notes");
    const home = Object.assign(el("a", "", title), { href: "#" });
    home.setAttribute("href", "#");
    const heading = el("h1");
    heading.append(home);
    const form = el("form", "web-find");
    form.setAttribute("role", "search");
    const box = Object.assign(el("input"), { type: "search", placeholder: "Search these notes", autocomplete: "off" });
    box.setAttribute("aria-label", "Search these notes");
    form.append(box);
    const said = el("p", "web-said");
    said.setAttribute("role", "status");
    side.append(heading, el("p", "web-facts", facts), form, said);
    for (const [category, colour] of colours) {
      const group = el("section");
      const name = el("h2", "web-group");
      name.append(dotOf(colour), category);
      const list = el("ul");
      for (const note of notes) {
        if (note.category !== category) continue;
        const link = el("a", "", note.webName);
        link.setAttribute("href", `#${keys.get(note.id)}`);
        list.appendChild(el("li")).append(link);
      }
      group.append(name, list);
      side.append(group);
    }
    return side;
  }

  //: Drawn, not coloured by a class: the page's one style sheet is written before the categories are known.
  function dotOf(colour) {
    const dot = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    for (const [name, value] of Object.entries({ class: "web-dot", viewBox: "0 0 10 10", "aria-hidden": "true" })) dot.setAttribute(name, value);
    const round = dot.appendChild(document.createElementNS("http://www.w3.org/2000/svg", "circle"));
    for (const [name, value] of Object.entries({ cx: 5, cy: 5, r: 5, fill: colour })) round.setAttribute(name, value);
    return dot;
  }

  /** The whole page as text: `notes` are whole entries, none of them private. */
  async function webPage(title, notes) {
    const keys = new Map(notes.map((note, k) => [note.id, `n${k + 1}`]));
    for (const note of notes) note.webName = note.title || noteNamePlain(note.content, 80) || "Untitled note";
    const colours = new Map([...new Set(notes.map((note) => note.category))].sort(compareCategoryNames).map((name) => [name, colourOf(name)]));
    const { near, pairs } = linksIn(notes, keys);
    const page = el("div");
    const web = page.appendChild(el("div", "web"));
    const facts = `${nounCount(notes.length, "note")}, saved ${dayWords(Date.now())}`;
    const main = el("div", "web-main");
    const back = el("a", "web-back", "All notes");
    back.setAttribute("href", "#");
    const cover = el("header", "web-cover");
    cover.append(el("h2", "", title), el("p", "web-facts", facts));
    const map = mapOf(notes, keys, pairs, colours);
    if (map) cover.append(map);
    main.append(back, cover);
    for (let at = 0; at < notes.length; at += AT_ONCE) {
      main.append(...await Promise.all(notes.slice(at, at + AT_ONCE).map((note) => articleOf(note, keys.get(note.id), keys, near.get(note.id), colours.get(note.category)))));
    }
    web.append(sideOf(title, facts, notes, keys, colours), main);
    const pictures = await docExportHtmlRun.inlineImages(page, { budget: PICTURE_BUDGET, fit: smaller });
    const script = `<script>document.documentElement.dataset.name = document.querySelector(".web-side h1").textContent;\n${PAGE_SCRIPT}</script>`;
    return { html: docExportHtmlRun.shell(title, `${page.innerHTML}\n${script}`, "", PAGE_CSS, POLICY), dropped: pictures.dropped };
  }

  /** These notes as the notebook has them now; every note for no ids. Never the list's rows: those behind its first page have no links,
   *  the list may still be filling, and a note made private in another window is not private there yet. */
  async function readNow(ids) {
    const got = [];
    if (!ids.length) {
      for (let cursor = "", more = true; more;) {
        const response = await api(`/entries?limit=1000${cursor && `&cursor=${encodeURIComponent(cursor)}`}`);
        if (!response.ok) throw new Error("Your notes could not be read.");
        got.push(...await response.json());
        cursor = response.headers.get("X-Next-Cursor") || "";
        more = Boolean(cursor);
      }
      return got.filter((note) => !note.is_draft && !note.map_topic);
    }
    for (let at = 0; at < ids.length; at += REFRESH_ENTRIES_MAX) got.push(...await apiJson(`/entries?ids=${ids.slice(at, at + REFRESH_ENTRIES_MAX)}&boards=include`));
    const by = new Map(got.map((note) => [note.id, note]));
    //: An archived note is not in that answer.
    return Promise.all(ids.map((id) => by.get(id) || apiJson(`/entries/${id}`)));
  }

  /** `saveWebCopy(ids, name)`: asks what the page is called, then saves it. No ids is every note. */
  async function saveWebCopy(ids = [], name = "") {
    if (!(await ensureModule("library")) || !(await ensureModule("skills")) || !(await lazyScript("/js/documents-export.js"))) return toast("The web page could not be made.", true, { action: ["Try again", () => saveWebCopy(ids, name)] });
    const again = { action: ["Try again", () => saveWebCopy(ids, name)] };
    let asked;
    try {
      asked = await readNow(ids);
    } catch (error) {
      return toast(error.message || "Your notes could not be read.", true, again);
    }
    const open = asked.filter((note) => !note.is_private && !note.is_board);
    if (!open.length) return toast(asked.length ? "Those notes are private, and a web page has none of those." : "There are no notes there.", "info");
    const left = asked.filter((note) => note.is_private).length;
    const title = await promptDialog("Save as a web page", name || "My notes", {
      confirmLabel: "Save page",
      required: true,
      note: `${nounCount(open.length, "note")} in one file that opens in any browser, with a search and no connection.${left ? ` ${nounCount(left, "private note")} left out.` : ""}`,
    });
    if (!title) return;
    if (open.length > AT_ONCE * 2) toast("Making the page. A notebook with many notes takes a moment.", "info");
    try {
      const { html, dropped } = await webPage(title, open);
      await saveFile(docExportName(title, "html"), new Blob([html], { type: "text/html" }));
      if (dropped) toast(`${nounCount(dropped, "picture")} would not fit or could not be read, so the page has the name instead.`, "info");
    } catch (error) {
      toast(error.message || "The web page could not be made.", true, again);
    }
  }

  Object.assign(window, { saveWebCopy });
})();
