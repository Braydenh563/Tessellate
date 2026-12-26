// origin-bridge.js: the page of its own behind origin-bridge.html, which the
// launcher opens the app through (__main__.py `_entry_url`). Two jobs:
// - `#here=`: a one-time ticket that shows this page is on this computer, for a
//   machine whose ad blocker marks every request as somebody else's. Traded
//   for a cookie no script can read (core/launch_proof.py).
// - The desktop window moved from http://127.0.0.1:PORT to http://localhost:PORT
//   (Windows Hello refuses an IP address as an RP id) and localStorage belongs
//   to one origin, so the saved settings cross once, through the server
//   (api/routes_origin_handoff.py: this computer only, single use, no token).
//   On 127.0.0.1 (`?to=localhost`) it posts every key and moves on; on the new
//   origin it takes them once, unless its own storage already holds the marker.
(async () => {
  const MARK = "origin-moved";
  const query = new URLSearchParams(location.search);
  const said = new URLSearchParams(location.hash.slice(1));
  const target = query.get("to") || "";
  //: The window's own loading page came first: the app's splash holds its picture (theme-boot.js).
  const from = query.get("from") === "loading" ? "from=loading" : "";
  const post = (path, body) =>
    fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  const go = (url) => location.replace(url);

  async function leave() {
    const items = {};
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      items[key] = localStorage.getItem(key);
    }
    let secret = "";
    try {
      secret = (await (await post("/origin-handoff/put", { items })).json()).secret || "";
    } catch {
      // the new origin starts with defaults; nothing else is lost
    }
    // Both secrets ride in the fragment, which never reaches a server log (L-general-456).
    const next = new URLSearchParams({ secret, here: said.get("then") || "" });
    go(`${location.protocol}//${target}:${location.port}/origin-bridge.html?${from}#${next}`);
  }

  async function arrive() {
    if (!localStorage.getItem(MARK)) {
      try {
        const { items } = await (await post("/origin-handoff/take", { secret: said.get("secret") || "" })).json();
        for (const [key, value] of Object.entries(items || {})) {
          if (localStorage.getItem(key) === null) localStorage.setItem(key, value);
        }
      } catch {
        // keep going: the marker below stops a retry loop
      }
      localStorage.setItem(MARK, "1");
    }
    go(said.has("capture") ? "/capture.html" : `/${from && `?${from}`}`);
  }

  // Out of the address first: a ticket still in it could be copied with it.
  history.replaceState(null, "", location.pathname + location.search);
  if (said.get("here")) await post("/auth/here", { ticket: said.get("here") }).catch(() => {});
  if (/^(localhost|[a-z0-9-]{1,63}\.localhost)$/.test(target) && location.hostname !== target) leave();
  else arrive();
})();
