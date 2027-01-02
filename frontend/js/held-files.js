// held-files.js: a picture or file put into something not saved yet, kept on this device until it is (L-general-3340).
// Staged files lived in the tab's memory alone (the owner's rule: nothing goes to the Library before the note is
// saved or the message sent), so a reload or a crash of the tab lost them. Each is a row in this browser's
// IndexedDB now, put back when the page is.
//
// **Sealed, or not written.** With sign-in on, name and bytes are sealed (AES-GCM) with a key derived from the
// vault's (`GET /kept-words/file-key`), held in memory and dropped at a lock. No key, no copy: the file stays in the
// tab and the person is told. With sign-in off nothing in the notebook is sealed, and neither is this.
//
// A **slot** is one box's files: `capture`, `card` (the capture card), `quick`, `chat`, `agent` (the command palette), and `uploads` (files on their
// way to a box that uploads at once: a document, a board, a reminder). Lazy (`LAZY_MODULES.heldFiles`); fetched soon
// after boot, and at once when `heldFilesWaiting` says there is something to put back.

(() => {
  const DB = "heldFiles";
  const WAITING = "heldFilesWaiting";
  const DAY_MS = 86400000;
  const names = new WeakMap(); // a File to its key, for the lists that hold bare Files
  const mine = new Map(); // slot -> Set of the keys this window put in or took back: only those are ever removed
  const by = `w-${Math.random().toString(36).slice(2, 10)}`; // this window, for `uploads` still on their way
  let ring = null; // the server's last answer about keys
  //: Over plain http from another device the browser gives a page no `crypto.subtle`. Files stay in the window there.
  //: Words do not (typed when a tab is locked, or a draft kept): they are sealed with this library's AES-GCM, so the page
  //: can be loaded afresh, which alone takes the notes out of its memory (L-general-7650).
  const TAB_SEAL = "/vendor/noble-ciphers/noble-gcm.min.js";
  let stale = false; // the space changed since: asked again, and the old answer serves only while the server is gone
  let chain = Promise.resolve();
  let order = 0;
  const stranded = new Map(); // "slot:key" -> [slot, key, file]: in this tab only, written once a key is to be had
  const unwritten = new Map(); // the same, of every file whose turn to be written has not come
  const locks = new Map(); // "slot:key" -> the lock it is under: a private space's own ("space"), or the vault's
  const takers = new Map(); // slot -> what puts its files back in the box
  const lockOf = new WeakMap(); // a File to the lock of the space its holder named, not the one on screen

  navigator.locks?.request?.(`held-files-${by}`, () => new Promise(() => {})).catch(() => {});

  //: The notebook's own lock. The same card asking one thing (`lock-prompt`: a private space's password) locks nothing.
  //: The desk's window has no such card: it says so on its body (desk-companion.js `probe`).
  function locked() {
    const card = document.getElementById("lock-overlay")?.classList;
    return card ? !card.contains("hidden") && !card.contains("lock-prompt") : document.body.dataset.locked === "1";
  }
  const isPrivate = (id) => Boolean(spacesCache.find((space) => space.id === id)?.is_private);
  //: The lock of the space open now, as kept-words.js has it; null while the spaces are not known.
  const lockHere = () => (spacesCache.length ? (isPrivate(activeSpaceId()) ? "space" : "vault") : null);
  const inTurn = (job) => (chain = chain.then(job, job).catch(() => null));

  function run(mode, act) {
    return new Promise((resolve, reject) => {
      const open = indexedDB.open(DB, 1);
      open.onupgradeneeded = () => open.result.createObjectStore("held", { keyPath: "id" });
      open.onerror = () => reject(open.error);
      open.onsuccess = () => {
        const tx = open.result.transaction("held", mode, { durability: "strict" }); // on the disk before it is called kept: a power cut
        const request = act(tx.objectStore("held"));
        tx.oncomplete = () => { open.result.close(); resolve(request?.result); };
        tx.onerror = tx.onabort = () => { open.result.close(); reject(tx.error); };
      };
    });
  }

  // --- sealing -----------------------------------------------------------------

  //: The keys as the server has them now; with the server gone, the ones it gave last.
  async function keys() {
    let told;
    try {
      told = await apiJson("/kept-words/file-key", { silent: true });
    } catch (error) {
      if (!(error instanceof TypeError)) ring = null; // answered, and no: locked
      return ring;
    }
    stale = false;
    const open = async (text) => {
      if (!text || !crypto.subtle) return null;
      return crypto.subtle.importKey("raw", toBytes(text), "AES-GCM", false, ["encrypt", "decrypt"]);
    };
    const held = { needed: told.needed, use: told.use, notebook: told.notebook, vault: await open(told.vault), space: await open(told.space), older: [] };
    //: From before the vault was given a new key: they open what was sealed with them, and seal nothing.
    for (const one of told.older || []) held.older.push({ vault: await open(one.vault), space: await open(one.space) });
    //: Ready before a lock, for then the key is gone: `tab`, the keys as the library in place of the browser's reads them.
    if (!crypto.subtle && told.needed && (await lazyScript(TAB_SEAL))) {
      const bytes = (one) => ({ vault: one.vault && toBytes(one.vault), space: one.space && toBytes(one.space) });
      held.tab = [told, ...(told.older || [])].map(bytes);
    }
    //: Locked while they were on their way: not kept. The lock screen fading after an unlock is no lock (there is a
    //: sign-in): taken for one, the keys were thrown away and the words typed before the lock stayed sealed, unsaid.
    return (ring = locked() && !prefs.get("token", null) ? null : held);
  }

  //: To seal with: the ones in memory while they serve, so a file is written before a slow or absent server answers.
  const sealing = () => (ring?.needed && !stale && ring[ring.use] ? ring : keys());

  //: Opened with whichever of `held`'s keys for that lock fits, or null.
  async function decrypted(held, scope, { iv, box }) {
    for (const key of [held?.[scope], ...(held?.older || []).map((one) => one[scope])]) {
      const plain = key && (await crypto.subtle.decrypt({ name: "AES-GCM", iv }, key, box).catch(() => null));
      if (plain) return plain;
    }
    return null; // shut, or another notebook's
  }

  //: One file as it is stored. Null when it has to be sealed and cannot be. `lock`: the one of the space it was put in,
  //: which the person may have left since.
  async function pack(file, held, lock = null) {
    const about = { name: file.name, type: file.type, at: file.lastModified };
    if (!held) return null;
    if (!held.needed) return { about, data: new Blob([file], { type: file.type }) };
    const use = lock || held.use, key = held[use];
    if (!key) return null;
    const seal = async (bytes) => {
      const iv = crypto.getRandomValues(new Uint8Array(12));
      return { iv, box: await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, bytes) };
    };
    return { scope: use, about: await seal(new TextEncoder().encode(JSON.stringify(about))), data: await seal(await file.arrayBuffer()) };
  }

  //: The file back, or null while its key is not to be had.
  async function unpack(row, held) {
    if (!row.scope) return new File([row.data], row.about.name, { type: row.about.type, lastModified: row.about.at });
    const [about, data] = [await decrypted(held, row.scope, row.about), await decrypted(held, row.scope, row.data)];
    if (!about || !data) return null;
    const { name, type, at } = JSON.parse(new TextDecoder().decode(about));
    return new File([data], name, { type, lastModified: at });
  }

  const toText = (bytes) => {
    let out = "";
    for (let at = 0; at < bytes.length; at += 32768) out += String.fromCharCode(...bytes.subarray(at, at + 32768));
    return btoa(out);
  };
  const toBytes = (text) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0));

  //: Words sealed the same way (kept-words.js, the outbox): `{ scope, iv, box }`, or null when they have to be sealed
  //: and cannot be. With sign-in off nothing is: `{ scope: "", text }`. `scope`: the lock of the space they were typed
  //: in, which the person may have left since.
  async function sealWords(text, scope = null) {
    //: Asked again for a lock the ring lacks: fetched before the private unlock, it has no private key.
    const held = scope ? (ring?.[scope] ? ring : await keys()) : await sealing();
    if (!held) return null;
    if (!held.needed) return { scope: "", text };
    const use = scope || held.use, key = held[use], bare = held.tab?.[0][use];
    //: Plain http has no crypto.subtle.
    return bare ? tabSealed(bare, use, text) : key ? sealWith(key, use, text) : null;
  }

  //: The seal for a tab that is being locked under it (vault-unlock.js `leaveTyped`): bound now to the keys in memory,
  //: which go as soon as the lock screen is up. Null when there are none: then nothing can be sealed here.
  //: `scope`: the lock the words are under already, where they are sealed again.
  function sealer(scope = null) {
    const held = ring, use = scope || lockHere() || held?.use, key = held?.[use], bare = held?.tab?.[0][use];
    if (bare) return async (text) => tabSealed(bare, use, text);
    return key ? (text) => sealWith(key, use, text) : null;
  }

  function tabSealed(key, use, text) {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    return { scope: use, iv: toText(iv), box: toText(window.tabSeal.seal(key, iv, new TextEncoder().encode(text))) };
  }

  //: `decrypted`, with the library's keys.
  function tabOpened(held, scope, { iv, box }) {
    for (const one of held?.tab || []) {
      try {
        if (one[scope]) return window.tabSeal.open(one[scope], iv, box);
      } catch {
        /* sealed with an older key: the next one */
      }
    }
    return null;
  }

  async function sealWith(key, use, text) {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const box = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, new TextEncoder().encode(text));
    return { scope: use, iv: toText(iv), box: toText(new Uint8Array(box)) };
  }

  //: The words again, or null while their key is not to be had.
  async function unsealWords(sealed) {
    if (!sealed.scope) return sealed.text;
    const shut = { iv: toBytes(sealed.iv), box: toBytes(sealed.box) };
    //: The keys in memory first; then the server's, which may have a newer one.
    const opened = async (held) => tabOpened(held, sealed.scope, shut) || decrypted(held, sealed.scope, shut);
    const plain = (ring && (await opened(ring))) || (await opened(await keys()));
    return plain && new TextDecoder().decode(plain);
  }

  // --- a box's files -------------------------------------------------------------

  function keyOf(item) {
    if (item.key) return item.key;
    if (!names.has(item.file)) names.set(item.file, `f-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`);
    return names.get(item.file);
  }

  const had = (slot) => mine.get(slot) || mine.set(slot, new Set()).get(slot);

  //: What a box holds now, `[{ file, key? }]`: called wherever the box redraws its files. A new one is written, one
  //: this window kept and the box no longer has is removed. `("uploads", file, send)` is `heldFileSend`.
  function heldFilesKeep(slot, items, send, lock) {
    if (send) return heldFileSend(items, send, lock);
    if (locked()) return chain;
    const held = had(slot);
    const now = new Map(items.filter((item) => item.file).map((item) => [keyOf(item), item.file]));
    for (const key of [...held]) {
      if (now.has(key)) continue;
      held.delete(key);
      for (const map of [stranded, unwritten, locks]) map.delete(`${slot}:${key}`);
      inTurn(() => run("readwrite", (store) => store.delete(`${slot}:${key}`)));
    }
    for (const [key, file] of now) {
      if (held.has(key)) continue;
      held.add(key);
      unwritten.set(`${slot}:${key}`, [slot, key, file]);
      locks.set(`${slot}:${key}`, lockOf.get(file) || lockHere());
      inTurn(() => write(slot, key, file));
    }
    return chain;
  }

  async function write(slot, key, file) {
    const id = `${slot}:${key}`;
    if (!unwritten.has(id)) return; // taken out again before its turn came
    let why = "";
    try {
      const lock = locks.get(id);
      const packed = await pack(file, lock && ring?.[lock] ? ring : await sealing(), lock);
      if (packed) {
        prefs.set(WAITING, "1");
        await run("readwrite", (store) => store.put({ id, slot, key, by, order: (order += 1), when: Date.now(), ...packed }));
        stranded.delete(id);
        unwritten.delete(id);
        locks.set(id, packed.scope || "");
        return;
      }
      why = crypto.subtle ? "the notebook is locked or not answering" : "this address is not a secure one";
    } catch {
      why = "this browser has no room for it";
    }
    const told = stranded.has(id) || (slot === "sketch" && sketch.told);
    if (slot === "sketch") sketch.told = true; // a new copy at every pause: said once
    stranded.set(id, [slot, key, file]);
    if (!told && slot !== "uploads") toast(`“${file.name}” is only in this window for now: ${why}. Save before you close or reload.`, "info");
  }

  //: The server is back, or the notebook open: what is only in this tab is written after all. The keys are asked
  //: for whether or not anything waits: a first paste with the server gone has none otherwise.
  function retry() {
    if (locked()) return;
    if (!ring) inTurn(keys);
    for (const [slot, key, file] of stranded.values()) inTurn(() => write(slot, key, file));
  }

  //: A slot's files from the last page, `[{ key, file }]` in the order they were added. `shut` counts the ones whose
  //: key is not here (the vault or the private spaces are shut) or that are a private space's, seen from an ordinary
  //: one: they stay where they are. `take` puts them in the box,
  //: in the same breath as they become this window's: a redraw in between would remove them as dropped.
  function heldFilesBack(slot, take) {
    takers.set(slot, take);
    return inTurn(async () => {
      const rows = ((await run("readonly", (store) => store.getAll())) || []).filter((row) => row.slot === slot && !had(slot).has(row.key));
      const back = Object.assign([], { shut: 0 });
      const kept = [...unwritten.values()].filter(([of, key]) => of === slot && !had(slot).has(key)); // left before it was written
      if (!rows.length && !kept.length) return back;
      const open = await keys();
      for (const row of rows.sort((a, b) => a.when - b.when || a.order - b.order)) {
        const file = row.scope === "space" && open?.use !== "space" ? null : await unpack(row, open);
        if (!file) {
          back.shut += 1;
          continue;
        }
        names.set(file, row.key);
        locks.set(row.id, row.scope || "");
        back.push({ key: row.key, file, when: row.when, by: row.by });
        //: Kept before sign-in was turned on: sealed from here on.
        if (!row.scope && open?.needed) {
          const sealed = await pack(file, open);
          if (sealed) await run("readwrite", (store) => store.put({ ...row, ...sealed }));
        }
      }
      if (open?.use === "space") for (const [, key, file] of kept) back.push({ key, file, when: Date.now(), by });
      for (const { key } of back) had(slot).add(key);
      if (back.length) take(back);
      return back;
    });
  }

  //: Out of a private space: the files put in there leave the boxes with its words (kept-words.js) and wait where they
  //: are sealed. They stayed in the tray, and the next space's note was saved with them (L-general-5505). Before the
  //: boxes are emptied for the next space (space-swap.js), which would have thrown the chat's away.
  function left() {
    if (locked() || lockHere() !== "space" || ring?.needed === false) return;
    for (const [slot, held] of mine) {
      if (slot === "uploads") continue; // on its way to where it was put
      const keysLeft = new Set([...held].filter((key) => locks.get(`${slot}:${key}`) === "space"));
      if (!keysLeft.size) continue;
      for (const key of keysLeft) held.delete(key);
      const goes = (item) => keysLeft.has(keyOf(item));
      const keep = (list) => list.filter((item) => !goes(item) || void (item.objectUrl && URL.revokeObjectURL(item.objectUrl)));
      if (slot === "capture") {
        captureStagedImages = keep(captureStagedImages);
        captureStagedFiles = captureStagedFiles.filter((file) => !goes({ file }));
        renderCaptureFiles();
      } else if (slot === "chat") {
        attachedImages = keep(attachedImages);
        attachedDocuments = keep(attachedDocuments);
        renderImageAttachments();
        renderDocumentAttachments();
      } else document.dispatchEvent(new CustomEvent("files-away", { detail: { slot, goes } }));
    }
  }

  // --- a board's changes ------------------------------------------------------------

  //: What waits for the app on a board (whiteboard-instances.js) rests in the same store: a sealed row a change, and
  //: one a picture it names. Each is one window's, by the name (`by`) that window holds a lock on while it is open.
  //: A private draft typed with the server gone is one too (note-edit-kept.js).
  const NOT_FILES = ["board", "board-file", "draft"];
  const rows = {
    by,
    read: async (slot) => (await run("readonly", (store) => store.getAll(IDBKeyRange.bound(`${slot}:`, `${slot}:\uffff`)))) || [],
    //: One transaction: all of it, or none.
    write: (put, gone = []) => run("readwrite", (store) => {
      for (const id of gone) store.delete(id);
      for (const row of put) store.put(row);
    }),
    //: `then` once the window of that name is gone, and in one window alone. Over plain http there are no locks: at once.
    freed: (name, then) => (navigator.locks?.request ? navigator.locks.request(`held-files-${name}`, then) : Promise.resolve().then(then)),
    locks: Boolean(navigator.locks?.request),
    notebook: () => ring?.notebook ?? null,
    needed: () => Boolean(ring?.needed),
    has: (lock) => Boolean(ring && (ring.needed === false || sealer(lock))),
  };
  //: Something waits and no board has been opened: the boards' own code sends it, whatever page is open.
  async function boardBack() {
    if (window.wbInstances) return;
    if (sessionStorage.getItem("wb-outbox")) return void ensureModule("boards"); // a page from before kept them on its tab
    const names = new Set((await rows.read("board")).map((row) => row.by));
    for (const name of names) if (name !== by) rows.freed(name, () => {}).then(() => ensureModule("boards"));
  }

  // --- a box that uploads at once --------------------------------------------------

  //: Send a file that goes up the moment it is put in, holding it until it is there: a reload, a crash or a server
  //: that is gone in between offers it again (`offerUnfinished`) instead of losing it.
  async function heldFileSend(file, send, lock) {
    heldFileHold(file, lock);
    try {
      const answer = await send();
      heldFileLetGo(file);
      return answer;
    } catch (error) {
      if (error?.status && error.status < 500) heldFileLetGo(file); // read and refused: it would be again
      throw error;
    }
  }
  const sending = new Set();
  //: Held with no upload under way: a board's picture, waiting for the server on that tab.
  function heldFileHold(file, lock) {
    if (lock) lockOf.set(file, lock);
    sending.add(file);
    heldFilesKeep("uploads", [...sending].map((one) => ({ file: one })));
  }
  function heldFileLetGo(file) {
    if (sending.delete(file)) heldFilesKeep("uploads", [...sending].map((one) => ({ file: one })));
  }

  //: What a page that closed left in a slot. Another window's is its own while it is open (its lock says so).
  async function leftBehind(slot) {
    const open = new Set(((await navigator.locks?.query?.())?.held || []).map((lock) => lock.name));
    let left = [];
    await heldFilesBack(slot, (rows) => {
      for (const row of rows) if (open.has(`held-files-${row.by}`)) had(slot).delete(row.key);
      left = rows.filter((row) => had(slot).has(row.key));
    });
    return left;
  }

  //: Uploads the last page never finished.
  async function offerUnfinished() {
    const left = await leftBehind("uploads");
    for (const { file } of left) sending.add(file);
    if (!left.length) return;
    const what = left.length === 1 ? `“${left[0].file.name}”` : `${left.length} files`;
    toastAction(`${what} did not finish uploading before the page closed.`, "Put in Library", () => sendUnfinished(left), {
      sticky: true,
      also: { label: "Discard", run: () => left.forEach(({ file }) => heldFileLetGo(file)) },
    });
  }

  const sendUnfinished = async (left) => (await ensureModule("libraryAdd")) && addLibraryFiles(left.map(({ file }) => file));

  // --- a sketch being drawn --------------------------------------------------------

  //: The quick sketch's page while it is not saved (sketch-pad.js `keepSoon`), and those a closed page left.
  const sketch = {
    now: null,
    waiting: [],
    hold: (...also) => heldFilesKeep("sketch", [...sketch.waiting, ...also, sketch.now].filter(Boolean).map((file) => ({ file }))),
    //: The new copy is written before the last one goes, so there is always one.
    keep(file) {
      const last = sketch.now;
      sketch.now = file;
      sketch.hold(last);
      return sketch.hold();
    },
    async take() {
      sketch.waiting.push(...(await leftBehind("sketch")).map(({ file }) => file));
      return (sketch.now = sketch.waiting.pop() || null);
    },
    async offer() {
      sketch.waiting.push(...(await leftBehind("sketch")).map(({ file }) => file));
      if (!sketch.waiting.length || window.SketchPad?.isOpen()) return;
      toastAction("A sketch was not saved before the page closed.", "Carry on", () => openSketch(), {
        sticky: true,
        also: { label: "Discard", run: () => ((sketch.waiting = []), sketch.hold()) },
      });
    },
  };

  // --- the page's start --------------------------------------------------------------

  const NAMED = /!\[([^\]\n]{0,200})\]\(staged:([^)\n]{1,120})\)\n?/g;

  async function captureBack() {
    const rows = await heldFilesBack("capture", (back) => {
      for (const { key, file } of back) {
        if (!key.startsWith("img-")) captureStagedFiles.push(file);
        else if (!captureStagedImages.some((image) => image.key === key)) captureStagedImages.push({ key, file, objectUrl: URL.createObjectURL(file), name: file.name });
      }
    });
    return rows?.shut || 0;
  }

  //: The Capture box against what came back: a picture whose bytes are really gone is taken out of the words and named.
  function settleCapture(shut) {
    const box = document.getElementById("entry-content");
    if (!box) return;
    const gone = [];
    const text = box.value.replace(NAMED, (line, name, key) => {
      if (shut || captureStagedImages.some((image) => image.key === key)) return line;
      gone.push(name || "a picture");
      return "";
    });
    if (gone.length) {
      box.value = text;
      box.dispatchEvent(new Event("input", { bubbles: true }));
      toast(`${gone.map((name) => `“${name}”`).join(", ")} could not be brought back, so ${gone.length === 1 ? "its line was" : "their lines were"} taken out of your draft.`);
    }
    //: The pictures its words name can be drawn now, which takes the editor over the plain box: without it they read as addresses.
    const surface = noteSurfaceIfAny(box);
    if (surface) surface.view.dispatch({ userEvent: "redraw" });
    else if (captureStagedImages.length) mountNoteSurfaceNow(box).catch(() => {});
    $("entry-attachment-chips").chipsSig = null;
    renderCaptureFiles();
  }

  async function chatBack() {
    const rows = await heldFilesBack("chat", (back) => {
      for (const { key, file } of back) {
        if (isImageFile(file)) attachedImages.push({ key, file, objectUrl: URL.createObjectURL(file), name: file.name });
        else attachedDocuments.push({ key, file, name: file.name });
      }
    });
    if (!rows?.length) return;
    onSurface("chat", () => {
      renderImageAttachments();
      renderDocumentAttachments();
    });
  }

  let shutLast = 0;
  let restoring = null;
  //: Everything the last page held, back where it was; again after an unlock. Safe to call twice.
  function heldFilesRestore() {
    if (locked() || typeof captureStagedImages === "undefined") return Promise.resolve(); // the desk's window has none of these boxes
    if (restoring) return restoring.then(heldFilesRestore); // the words came back while the files did: settled after both
    return (restoring = (async () => {
      if (prefs.has(WAITING) || unwritten.size) {
        shutLast = await captureBack();
        await chatBack();
        for (const slot of ["card", "quick"]) if (takers.has(slot)) await heldFilesBack(slot, takers.get(slot));
        await offerUnfinished();
        await sketch.offer();
        document.dispatchEvent(new CustomEvent("held-files-back"));
        await sweep();
      }
      retry();
      boardBack().catch(() => {});
      onSurface("notes", () => settleCapture(shutLast));
    })().finally(() => { restoring = null; }));
  }

  //: A picture whose words were deleted leaves a row nothing names; a day is long enough to undo that.
  async function sweep() {
    const rows = ((await inTurn(() => run("readonly", (store) => store.getAll()))) || []).filter((row) => !NOT_FILES.includes(row.slot));
    if (!rows.length) return prefs.remove(WAITING);
    if (window.keepWords?.waiting?.("captureDraft")) return;
    const box = [document.getElementById("entry-content")?.value, window.keepWords?.read?.("captureDraft"), prefs.get("captureDraft", "")].join(" ");
    for (const row of rows) {
      if (row.slot !== "capture" || !row.key.startsWith("img-") || Date.now() - row.when < DAY_MS || box.includes(row.key)) continue;
      had("capture").delete(row.key);
      await inTurn(() => run("readwrite", (store) => store.delete(row.id)));
    }
  }

  //: The outbox's files go through the same seal (quick-note-files.js `put`): `{images: [{key, file}], files}` in,
  //: `null` when they have to be sealed and cannot be.
  async function heldFilesPack({ images = [], files = [] }, lock = null) {
    const open = lock && !ring?.[lock] ? await keys() : await sealing();
    const out = { images: [], files: [] };
    for (const { key, file } of images) out.images.push({ key, held: await pack(file, open, lock) });
    for (const file of files) out.files.push({ held: await pack(file, open, lock) });
    return [...out.images, ...out.files].every((item) => item.held) ? out : null;
  }

  //: Back again; `null` while the key is not here. Rows from before the seal hold the files themselves.
  async function heldFilesUnpack(stored) {
    if (!stored) return { images: [], files: [] };
    const open = await keys();
    const file = async (item) => (item instanceof Blob ? item : item.held ? unpack(item.held, open) : item.file);
    const images = await Promise.all((stored.images || []).map(async (item) => ({ key: item.key, file: await file(item) })));
    const files = await Promise.all((stored.files || []).map(file));
    return images.every((image) => image.file) && files.every(Boolean) ? { images, files } : null;
  }

  document.addEventListener("server-back", retry);
  window.addEventListener("online", retry);
  document.addEventListener("typed-words-back", () => heldFilesRestore());
  //: The lock screen came or went (phone-shell.js watches it): the key leaves memory, or the files come back.
  document.addEventListener("lockscreen", () => (locked() ? (ring = null) : heldFilesRestore()));

  //: Another space, or the private ones shut: the key to seal with is asked for again (a file put into a private space
  //: was sealed with the vault's key, the one the last space used).
  //: In a private one, what was put in there is back in its box.
  document.addEventListener("spacechange", () => {
    stale = true;
    inTurn(keys);
    if (lockHere() === "space") heldFilesRestore();
  });
  //: Everything was deleted: no row of any window brings a word or a picture of it back.
  function erase() {
    for (const map of [stranded, unwritten, locks]) map.clear();
    prefs.remove(WAITING);
    return inTurn(() => run("readwrite", (store) => store.clear()));
  }

  document.addEventListener("spaceleave", left);
  //: Opened: the ring in hand was fetched with them shut and has no private key.
  document.addEventListener("private-spaces-open", () => {
    stale = true;
    inTurn(keys);
    heldFilesRestore();
  });
  document.addEventListener("private-spaces-closed", () => {
    for (const one of ring ? [ring, ...ring.older, ...(ring.tab || [])] : []) one.space = null;
    stale = true;
    inTurn(keys);
  });

  //: One name on the page: the rest hang off it, read once `ensureModule("heldFiles")` has answered.
  Object.assign(heldFilesKeep, { locked, back: heldFilesBack, hold: heldFileHold, letGo: heldFileLetGo, restore: heldFilesRestore, pack: heldFilesPack, unpack: heldFilesUnpack, seal: sealWords, unseal: unsealWords, scope: async () => (await sealing())?.use });
  Object.assign(heldFilesKeep, { sketch, sealer, rows, waiting: () => prefs.set(WAITING, "1"), here: lockHere, erase, onlyHere: () => stranded.size > 0 });
  window.heldFilesKeep = heldFilesKeep;
  heldFilesRestore();
})();
