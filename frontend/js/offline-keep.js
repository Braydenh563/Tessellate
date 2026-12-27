// offline-keep.js: the lazy files are kept before they are wanted. A file the app fetches on first use is not there
// when the server or the network goes away, so once the page has been up a while this hands the service worker the
// list of them, and the worker fetches what it does not hold (sw.js `keepFiles`). Only bytes are kept: nothing here
// is parsed or run (the graph and Library code stay on intent, L-general-154). With data saving on, nothing is asked.

(() => {
  //: **A bundle runs whole or not at all.** Its classic scripts name each other, so the ones that arrived when another
  //: did not (the server gone a moment after a load) ran in pieces and threw (`mdRunFormat is not defined`). With two
  //: or more requests each is preloaded first, the tags then read those bytes, and one failure runs none:
  //: `ensureModule` answers false. A bundle sharing a waiting file waits on that gate too, which keeps the order.
  //: Here and not in lazy-entries.js, which is boot's; `early` only starts fetches (documents-warm.js).
  const early = new Set(["/js/documents-warm.js"]);
  const gates = new Map(); // file: its load, while its bundle's gate is shut
  const preload = (url) =>
    new Promise((resolve) => {
      const el = document.createElement("link");
      el.rel = "preload";
      el.as = url.includes(".css") ? "style" : "script";
      el.href = url;
      el.onload = () => (el.remove(), resolve(true));
      el.onerror = () => (el.remove(), resolve(false));
      document.head.appendChild(el);
    });
  const gateFor = (files) => {
    const runs = new Map(lazyBundleRuns(files).flatMap((run) => run.js.map((f) => [f, run.url])));
    const urls = new Set(), shared = new Set();
    for (const f of files) {
      if (gates.has(f)) shared.add(gates.get(f));
      else if (!lazyFileLoads.has(f) && !early.has(f) && !lazyScript.modules?.has(f)) urls.add(runs.get(f) || f + lazyAssetStamp(f));
    }
    if (!shared.size && urls.size < 2) return null;
    return Promise.all([...shared, ...[...urls].map(preload)]).then((all) => all.every(Boolean));
  };
  //: The loader is wrapped here, so boot carries none of this. A file waiting behind a gate answers with that gate's
  //: load; a gate's callbacks run in the order the bundles asked, so a shared file runs first.
  const plain = lazyFiles;
  lazyFiles = Object.assign((files) => {
    const gate = gateFor(files);
    if (!gate) return plain(files).map((load, i) => gates.get(files[i]) || load);
    let loads = null;
    return files.map((f, i) => {
      if (early.has(f)) return lazyScript(f);
      if (gates.has(f) || lazyFileLoads.has(f)) return gates.get(f) || lazyFileLoads.get(f);
      const load = gate.then((ok) => {
        gates.delete(f);
        return ok ? (loads ??= plain(files))[i] : false;
      });
      gates.set(f, load);
      return load;
    });
  }, plain);
  //: A tab press whose code did not arrive calls into nothing: said, not raised. A fault with the code in still is.
  if (typeof switchTab === "function") {
    const go = switchTab;
    switchTab = Object.assign((name) => go(name).catch((error) => {
      if (!TAB_MODULES[name] || ensureModule.ready.has(TAB_MODULES[name])) throw error;
      lazyLoadFailed();
    }), go);
  }
  //: capture-ask.js calls it as soon as its bundle settles: nothing to open when that did not arrive.
  globalThis.openSearchSuggest ??= () => {};

  //: The document editor's engine, which no bundle names (documents-cm-load.js loads it).
  const ENGINE = "/vendor/codemirror/codemirror.min.js";
  //: Long after boot work, and then only in an idle moment.
  const KEEP_AFTER_MS = 10000;

  //: Read from the lists the app already holds: every script and stylesheet of this version with its stamp (the
  //: page's `asset-stamps`), each surface fetched on its first open, and the vendored files a bundle names.
  function keptList() {
    lazyAssetStamp(); // fills `assetStampMap`
    const stamped = Object.keys(assetStampMap).map((file) => file + lazyAssetStamp(file));
    //: A surface already stamped in was fetched, so the worker holds it; the rest still name their file.
    const named = (root) => [...[...root.querySelectorAll("[data-src]")].map((el) => el.dataset.src), ...[...root.querySelectorAll("template")].flatMap((t) => named(t.content))];
    const surfaces = named(document);
    const vendored = Object.values(LAZY_MODULES).flat().filter((file) => file.startsWith("/vendor/"));
    return [...new Set([...stamped, ...surfaces, ...vendored, ENGINE])];
  }

  async function ask() {
    const registration = await navigator.serviceWorker.ready;
    registration.active?.postMessage({ type: "keep", urls: keptList() });
  }

  if (!navigator.serviceWorker || navigator.connection?.saveData) return;
  setTimeout(() => (window.requestIdleCallback ? requestIdleCallback(ask) : ask()), KEEP_AFTER_MS);
})();
