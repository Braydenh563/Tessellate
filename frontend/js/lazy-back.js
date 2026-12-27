//: **A file that did not arrive is fetched again when the server answers** (L-general-8515), not at the next reload.
//: A file of its own, asked for at boot (lazy-entries.js): it has to be in before the server can drop, and ahead of
//: every bundle so it sees each one load. The banner and the retrying are status-banners.js's.
(() => {
  const ran = new WeakSet();
  const lost = new Set(); // `lazyScript` keys, in the order they have to run
  const tries = new Map();
  const src = (el) => el.getAttribute(el.tagName === "LINK" ? "href" : "src") || "";
  const keep = (el) => lost.add(src(el).startsWith("/bundle.js") ? src(el) : src(el).split("?")[0]);
  document.addEventListener("load", (e) => ran.add(e.target), true);
  document.addEventListener("error", ({ target: el }) => {
    if (!["SCRIPT", "LINK"].includes(el.tagName) || el.ownerDocument !== document || !src(el)) return;
    //: A preload is only a hint: whatever needs the file asks for it itself, and is seen here if that fails.
    if (el.rel === "preload") return;
    //: The editor bundle has its own fallback (`docCmBroken`): called lost, the app said the server was down and refused writes.
    if (src(el).startsWith("/vendor/codemirror/")) return;
    keep(el);
    lazyLoadFailed.at = Date.now(); // one message: the banner's, not a toast as well
    window.noteServerDown?.();
    //: Scripts run in insertion order, so a later one would run against what is missing, and could not be run twice to
    //: put that right. Moved out of the page a pending script never runs (checked in Chromium); it is then failed here.
    const inert = document.createElement("template").content;
    for (const other of el.tagName === "SCRIPT" ? document.head.querySelectorAll("script[src]") : []) {
      if (!(el.compareDocumentPosition(other) & 4) || ran.has(other)) continue;
      keep(other);
      inert.append(other);
      other.onerror?.();
    }
  }, true);
  document.addEventListener("server-back", async () => {
    const files = [...lost];
    lost.clear();
    if (!files.length) return;
    for (const file of files) tries.set(file, (tries.get(file) || 0) + 1);
    //: Three fetches with the server answering: it is not coming.
    if (files.some((file) => tries.get(file) > 3)) {
      toast("Part of the app did not load.", true, { action: ["Reload", () => location.reload()] });
      return;
    }
    const loaded = await Promise.all(files.map((file) => lazyScript(file, file.startsWith("/bundle.js"))));
    //: The open page was drawn without its code: draw it again.
    if (loaded.every(Boolean)) switchTab(prefs.get("activeTab", null));
  });
})();
