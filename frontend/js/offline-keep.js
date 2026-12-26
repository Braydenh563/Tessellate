// offline-keep.js: the lazy files are kept before they are wanted. A file the app fetches on first use is not there
// when the server or the network goes away, so once the page has been up a while this hands the service worker the
// list of them, and the worker fetches what it does not hold (sw.js `keepFiles`). Only bytes are kept: nothing here
// is parsed or run (the graph and Library code stay on intent, L-general-154). With data saving on, nothing is asked.

(() => {
  //: Long after boot work, and then only in an idle moment.
  const KEEP_AFTER_MS = 10000;

  //: Read from the lists the app already holds: every script and stylesheet of this version with its stamp (the
  //: page's `asset-stamps`), each surface fetched on its first open, and the vendored files a bundle names.
  function keptList() {
    lazyAssetStamp(); // fills `assetStampMap`
    const stamped = Object.keys(assetStampMap).map((file) => file + lazyAssetStamp(file));
    const surfaces = [...SURFACES.values()].map((entry) => entry.tpl?.dataset?.src).filter(Boolean);
    const vendored = Object.values(LAZY_MODULES).flat().filter((file) => file.startsWith("/vendor/"));
    return [...new Set([...stamped, ...surfaces, ...vendored])];
  }

  async function ask() {
    const registration = await navigator.serviceWorker.ready;
    registration.active?.postMessage({ type: "keep", urls: keptList() });
  }

  if (!navigator.serviceWorker || navigator.connection?.saveData) return;
  setTimeout(() => (window.requestIdleCallback ? requestIdleCallback(ask) : ask()), KEEP_AFTER_MS);
})();
