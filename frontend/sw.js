// Service worker: caches what can never be stale, and still refuses to paint
// the app without its server.
//
// Two decisions meet here and agree once the offline answer is an honest page:
//
// 1. The owner, earlier: *"if the backend is closed the ui should fail to load
//    or connect on browsers until started back up again."* Tessellate is a front
//    end for a local server that holds every note, file and model call. With
//    the server down, a cached shell painted tabs, toolbars and empty lists: a
//    working-looking app over an empty notebook, the most alarming thing it
//    could show someone whose notes are all on that machine. So the shell
//    (`/`, `/index.html`) is **never** cached here, and nothing under `/api/`
//    or `/auth/` is either.
// 2. WORLD_CLASS_PLAN decision 49 (25d): the reason the worker used to cache
//    nothing (a stale `app.js` served after an update) is gone, because every
//    local script and stylesheet URL is `?v=<version>-<hash of that file>`
//    (`_stamp_for` in api/app.py). A cache keyed on the full URL cannot hand
//    back a stale file: an edited file is a different key. So stamped
//    `/js/*`, `/css/*` and `/surfaces/*` (a surface's markup fetched on its first open), the vendored libraries, the icons and the manifest
//    are cache-first, and a reload no longer waits on the disk cache's
//    revalidation. The lazy ones, which would otherwise be held only after
//    a first use, are fetched once the page is idle (`keepFiles`).
//
// What a failed navigation gets is `/offline.html`: "Tessellate is not running
// on this computer", one line of what to do, and Retry. It is kept at install
// together with the stylesheets and script it links.
//
// The cache is named for the app version (`tessellate-assets-<version>`, read
// from this worker's own `?v=` in settings-wiring.js), so a version bump
// installs a new worker, which drops the old set when it activates. The
// caches the earlier shell-caching worker left (`memorymap-shell-*`) and the
// ones this worker made before the rename (`memorymap-assets-*`) are
// deleted too, which is why this file must keep running: a worker that is
// simply removed is not fetched again, and every browser that installed the
// old one would serve its stale shell forever. `clearAppCache` (phone-shell.js)
// still clears everything on demand.

const CACHE_PREFIX = "tessellate-assets-";
const RETIRED_CACHE_PREFIXES = ["memorymap-shell-", "memorymap-assets-"];
const VERSION = new URL(self.location.href).searchParams.get("v") || "dev";
const CACHE = CACHE_PREFIX + VERSION;
const OFFLINE_PATH = "/offline.html";

// Unstamped files that change only with a release, so the per-version cache
// is their staleness bound. /css, /js and /surfaces are cached only when stamped.
const FIXED_PATHS = new Set([
  "/favicon.svg",
  "/icon-maskable.svg",
  "/icon-512.png",
  "/apple-touch-icon.png",
  "/icon.ico",
  "/manifest.webmanifest",
]);

// The allow-list is the whole policy: anything not matched here, the API,
// the auth routes, the page itself, this worker, is left to the network.
function cacheable(url) {
  if (url.origin !== self.location.origin) return false;
  const path = url.pathname;
  if (path.startsWith("/js/") || path.startsWith("/css/") || path.startsWith("/surfaces/")) return url.searchParams.has("v");
  return path.startsWith("/vendor/") || FIXED_PATHS.has(path);
}

// A plain 200 from this origin. Not a redirect, an error, or a response that
// sets a cookie (a session must never be replayed from a cache).
function storable(response) {
  return (
    response.status === 200 &&
    response.type !== "opaque" &&
    !response.headers.has("set-cookie")
  );
}

async function keepOfflinePage() {
  const cache = await caches.open(CACHE);
  const page = await fetch(OFFLINE_PATH, { cache: "reload" });
  if (!storable(page)) return;
  const html = await page.clone().text();
  await cache.put(new URL(OFFLINE_PATH, self.location.origin).href, page);
  const linked = [...html.matchAll(/(?:href|src)="(\/[^"#]+)"/g)].map((m) => new URL(m[1], self.location.origin));
  await Promise.all(
    linked
      .filter(cacheable)
      .map((url) =>
        fetch(url.href)
          .then((res) => (storable(res) ? cache.put(url.href, res) : undefined))
          .catch(() => {})
      )
  );
}

self.addEventListener("install", (event) => {
  // `skipWaiting` so a browser still running an older worker replaces it on
  // this load rather than the next one. A failed keep (the server went away
  // mid-install) is not fatal: without the page, the browser's own "can't
  // connect" error shows, which is what the worker did before.
  self.skipWaiting();
  event.waitUntil(keepOfflinePage().catch(() => {}));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter(
              (key) =>
                RETIRED_CACHE_PREFIXES.some((prefix) => key.startsWith(prefix)) ||
                (key.startsWith(CACHE_PREFIX) && key !== CACHE)
            )
            .map((key) => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  );
});

// A share from the phone's share sheet (manifest.webmanifest `share_target`,
// the POST form, so a picture from the camera roll can come in). The worker
// is the only thing that can take it: the page may be locked, and the API
// needs the session's token. So the files wait in their own cache, never the
// asset cache, and the page is opened at `/` with the text in the query and
// `share_files` naming how many wait; shared-intake.js takes them into
// Capture after the unlock and empties the cache.
const SHARE_CACHE = "tessellate-share-inbox";
const SHARE_PATH = "/share-target";
const SHARE_FILE_LIMIT = 10;

async function takeShare(request) {
  const form = await request.formData();
  const query = new URLSearchParams();
  for (const key of ["share_title", "share_text", "share_url"]) {
    const value = String(form.get(key) || "").trim();
    if (value) query.set(key, value);
  }
  const files = form.getAll("share_files").filter((file) => file && typeof file !== "string" && file.size);
  await caches.delete(SHARE_CACHE);
  if (files.length) {
    const cache = await caches.open(SHARE_CACHE);
    const kept = files.slice(0, SHARE_FILE_LIMIT);
    await Promise.all(
      kept.map((file, index) =>
        cache.put(
          `/share-inbox/${index}`,
          new Response(file, {
            headers: { "Content-Type": file.type || "application/octet-stream", "X-Share-Name": encodeURIComponent(file.name || `shared-${index}`) },
          })
        )
      )
    );
    query.set("share_files", String(kept.length));
  }
  if (![...query.keys()].length) query.set("share_text", "");
  return Response.redirect(`/?${query.toString()}`, 303);
}

//: **The lazy code is kept before it is wanted.** A file fetched only on first use is not here when the server goes
//: away, so the page, idle and long after boot, sends the list it already holds (offline-keep.js) and the files are
//: fetched a few at a time, skipping what is held. An older stamp of the same path goes, so a path has one entry.
//: A failed fetch ends the run: the server is gone, and the next load carries on.
const KEEP_AT_ONCE = 4;

async function keepFiles(paths) {
  const cache = await caches.open(CACHE);
  const held = new Set((await cache.keys()).map((request) => request.url));
  const queue = paths.map((path) => new URL(path, self.location.origin)).filter((url) => cacheable(url) && !held.has(url.href));
  let gone = false;
  const next = async () => {
    for (let url; !gone && (url = queue.shift()); ) {
      try {
        const response = await fetch(url.href, { priority: "low" });
        if (!storable(response)) continue;
        for (const old of await cache.keys(url.href, { ignoreSearch: true })) await cache.delete(old);
        await cache.put(url.href, response);
      } catch {
        gone = true;
      }
    }
  };
  await Promise.all(Array.from({ length: KEEP_AT_ONCE }, next));
}

self.addEventListener("message", (event) => {
  if (event.data?.type === "keep" && Array.isArray(event.data.urls)) event.waitUntil(keepFiles(event.data.urls));
});

//: **A bundle's one request, answered from the kept files** when the network cannot. `/bundle.js?f=a.js,b.js&h=…`
//: names which files run together (lazy-entries.js `lazyBundleRuns`), so it is joined here as routes_bundle.py joins
//: it. Only when `h`, the hash of the files' stamps as `lazyBundleRuns` makes it, matches what is held: a missing
//: or different file is a failed request, never a short bundle.
async function keptBundle(url) {
  const cache = await caches.open(CACHE);
  const hits = [];
  const stamps = [];
  for (const name of (url.searchParams.get("f") || "").split(",")) {
    const [key] = (await cache.keys(new URL(`/js/${name}`, url.origin).href, { ignoreSearch: true })).slice(-1);
    if (!key) return Response.error();
    stamps.push(new URL(key.url).search);
    hits.push(await cache.match(key));
  }
  let hash = 0;
  for (const c of stamps.join()) hash = (Math.imul(hash, 31) + c.charCodeAt(0)) | 0;
  if ((hash >>> 0).toString(36) !== url.searchParams.get("h")) return Response.error();
  const texts = await Promise.all(hits.map((hit) => hit.text()));
  return new Response(texts.join("\n;\n"), { headers: { "Content-Type": "application/javascript" } });
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method === "POST" && new URL(request.url).pathname === SHARE_PATH && new URL(request.url).origin === self.location.origin) {
    event.respondWith(takeShare(request).catch(() => Response.redirect("/", 303)));
    return;
  }
  if (request.method !== "GET") return;

  // A top-level page load: network-first. If the server answers, the worker
  // is invisible (the share target's `/?share_text=` included). If it cannot
  // be reached, the offline page, never the app.
  if (request.mode === "navigate" && request.destination === "document") {
    event.respondWith(
      fetch(request).catch(async () => {
        const cache = await caches.open(CACHE);
        return (
          (await cache.match(new URL(OFFLINE_PATH, self.location.origin).href)) ||
          Response.error()
        );
      })
    );
    return;
  }

  // A ranged request is a partial body; it is not stored whole.
  if (request.headers.has("range")) return;
  const url = new URL(request.url);
  if (url.origin === self.location.origin && url.pathname === "/bundle.js") {
    event.respondWith(fetch(request).catch(() => keptBundle(url)));
    return;
  }
  //: A worker's own `importScripts` names its helpers with no stamp: the kept copy, when the server is gone.
  if (url.origin === self.location.origin && /^\/js\/[\w-]+-worker\.js$/.test(url.pathname) && !url.search) {
    event.respondWith(
      fetch(request).catch(async () => (await (await caches.open(CACHE)).match(url.href, { ignoreSearch: true })) || Response.error())
    );
    return;
  }
  if (!cacheable(url)) return;

  event.respondWith(
    caches.open(CACHE).then(async (cache) => {
      const hit = await cache.match(url.href);
      if (hit) return hit;
      const response = await fetch(request);
      if (storable(response)) event.waitUntil(cache.put(url.href, response.clone()));
      return response;
    })
  );
});

// A due reminder's notification (TIMELINE_PLAN 11 row 4, WORLD_CLASS_PLAN
// decision 69). The page shows it through this worker (reminder-notify.js) so
// it outlives the tab and carries Done and Snooze. The worker does
// the act itself, with the token the page put in the notification's data: one
// the server minted for that reminder and those two actions, good for a day
// (`core/reminder_token.py`), never the session's own, so a press works after
// the tab is closed and nothing in the notification store opens the notebook;
// a refused one (expired, or the notebook was locked) opens the app instead.
// Snooze's length is the server's (Settings, `snooze_minutes`). Nothing here
// runs on a timer: with no push server, the page's own timer is what fires.

async function appWindows() {
  const all = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
  return all.filter((page) => new URL(page.url).origin === self.location.origin);
}

async function actOnReminder(data, action) {
  const response = await fetch(`/reminders/${data.id}/notification-act`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token: data.token || "", action, tz_offset_minutes: Number(data.tz) || 0 }),
  });
  if (!response.ok) throw new Error(`reminder ${action}: ${response.status}`);
  const { entry_id } = await response.json().catch(() => ({}));
  for (const page of await appWindows()) page.postMessage({ type: "reminders-changed", entry_id });
}

//: The reminder the notification is about, in its list (its own address when the app is shut).
async function openReminder(id) {
  const [page] = await appWindows();
  if (page) {
    await page.focus();
    page.postMessage({ type: "reminders-open", id });
    return;
  }
  await self.clients.openWindow(Number.isInteger(id) ? `/#/reminders/${id}` : "/#/reminders");
}

self.addEventListener("notificationclick", (event) => {
  const data = event.notification.data || {};
  const action = event.action;
  event.notification.close();
  if ((action === "done" || action === "snooze") && Number.isInteger(data.id)) {
    event.waitUntil(actOnReminder(data, action).catch(() => openReminder(data.id)));
    return;
  }
  event.waitUntil(openReminder(data.id));
});
