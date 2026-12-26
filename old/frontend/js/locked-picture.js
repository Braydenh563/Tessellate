// locked-picture.js: the "Locked picture" tile a readable note shows in place of a picture the vault has
// sealed (L-general-790). Lazy: media.js fetches it on the first own `/media/` picture that fails to load while
// the vault is not known to be open. Classic script, wrapped; reads only shared globals (`vaultOpen`,
// `setLabel`, `lazyScript`, `ensureVaultOpen`).

//: A failed load is not a locked picture: a 404, a network error and a corrupt file fail the same way. So the
//: tile is swapped in only when the server says the bytes are sealed (423, or the 409 "Unlock first." a
//: picture only a locked private note uses answers), asked once per address. A picture that fails before the
//: vault's state is known waits for it, then is judged. Whatever opens the vault (the tile, Settings, private
//: spaces, the lock screen) sets `vaultOpen`, which announces `vaultstate`; every tile goes back to its
//: picture then, so a vault opened elsewhere does not leave a tile behind. `lockedPictureHolds` is the one
//: question the other failure handlers (media.js, the Notes list) ask before they say "deleted".
(() => {
  const LOCKED_PICTURE_LABEL = "ph:lock-key Locked picture, unlock to see it";
  const probes = new Map();
  const tiles = new Map();
  const judged = new WeakMap();
  const sheet = lazyScript("/css/locked-picture-lazy.css");

  //: Once per address: a ranged GET (the media route answers GET only), one byte if it is served.
  function isSealed(src) {
    if (!probes.has(src)) {
      probes.set(
        src,
        //: Through the door (tests/test_no_bare_fetch.py): quiet, and a 401 is this probe's answer, not a lockout.
        //: A served byte is not sealed; a refusal says so by its status and detail.
        api(src, { silent: true, ownsAuthErrors: true, headers: { Range: "bytes=0-0" } })
          .then(() => false)
          .catch((err) => err.status === 423 || (err.status === 409 && err.detail === "Unlock first."))
      );
    }
    return probes.get(src);
  }

  function reload(img) {
    img.src = img.getAttribute("src");
  }

  function restore(tile) {
    const { img, hidden, stop } = tiles.get(tile) || {};
    tiles.delete(tile);
    stop?.();
    if (!img || !tile.isConnected) return;
    //: media.js hides a failed thumbnail with this class; the picture it hid is loading again.
    if (!hidden) img.classList.remove("hidden");
    tile.replaceWith(img);
    reload(img);
  }

  function lockedPictureTile(img) {
    const tile = document.createElement("button");
    tile.type = "button";
    //: The picture's own classes ride along, so the slot's size rules (a thumbnail's square) still apply.
    tile.className = `locked-picture ${[...img.classList].filter((name) => name !== "hidden").join(" ")}`.trim();
    setLabel(tile, LOCKED_PICTURE_LABEL);
    tile.title = "Locked picture, unlock to see it";
    tile.addEventListener("click", async () => {
      if (await ensureVaultOpen()) restore(tile);
    });
    tiles.set(tile, { img, hidden: img.classList.contains("hidden") });
    return tile;
  }

  //: The state is known the next time it changes; a state that never comes is not waited for (the probe is
  //: the authority either way).
  function stateKnown() {
    return new Promise((resolve) => {
      const done = () => (document.removeEventListener("vaultstate", done), resolve());
      document.addEventListener("vaultstate", done);
      setTimeout(done, 4000);
    });
  }

  async function judge(img, src) {
    const asked = vaultOpen;
    if (asked === null) await stateKnown();
    //: Opened while it waited: the picture can load now.
    if (vaultOpen === true) return asked === null ? (reload(img), true) : false;
    //: The sheet first, so the tile never shows unstyled for a moment.
    const [sealed] = await Promise.all([isSealed(src), sheet]);
    if (!img.isConnected || img.getAttribute("src") !== src) return true;
    if (vaultOpen === true) return sealed && (reload(img), true);
    if (!sealed) return false;
    const tile = lockedPictureTile(img);
    img.replaceWith(tile);
    //: A slot too narrow for two lines of words (a thumbnail, a narrow card) gets the lock alone; measured in
    //: place, then followed as the slot resizes (the shared observer; between 160 and 200 the form holds, so
    //: a slot that shrinks to fit the tile does not flip it back and forth).
    const room = tile.parentElement?.clientWidth;
    if (tile.offsetWidth < 160 || (room && room < 160)) tile.dataset.compact = "";
    const slot = tile.parentElement;
    const job = {
      read: () => slot.clientWidth,
      write: (width) => {
        if (!tile.isConnected) return observeSize.stop(slot, job);
        if (width < 160) tile.dataset.compact = "";
        else if (width >= 200) delete tile.dataset.compact;
      },
    };
    tiles.get(tile).stop = () => observeSize.stop(slot, job);
    observeSize(slot, job);
    return true;
  }

  //: True when this picture is a sealed one the tile (or its reload) now owns; false when it is plainly
  //: missing and the caller's own "deleted" handling should go on. One answer per failure, shared by callers.
  function lockedPictureHolds(img) {
    const src = img.getAttribute("src") || "";
    if (!src.startsWith("/media/") || vaultOpen === true) return Promise.resolve(false);
    if (!judged.has(img) || judged.get(img).src !== src) judged.set(img, { src, answer: judge(img, src) });
    return judged.get(img).answer;
  }

  //: The lightbox's one `<img>` stays where it is (it pages through every picture); its own message says
  //: the picture is sealed rather than deleted, and the picture loads when the vault opens.
  async function lockedPictureLightbox(lb, src) {
    if (vaultOpen === true || !(await isSealed(src))) return;
    lb.broken.textContent = "Locked picture, unlock to see it.";
    const reopened = () => {
      if (lb.img.getAttribute("src") !== src) return document.removeEventListener("vaultstate", reopened);
      if (vaultOpen !== true) return;
      document.removeEventListener("vaultstate", reopened);
      lb.img.classList.remove("hidden");
      lb.broken.classList.add("hidden");
      reload(lb.img);
    };
    document.addEventListener("vaultstate", reopened);
  }

  document.addEventListener("vaultstate", () => {
    if (vaultOpen !== true) return;
    probes.clear();
    for (const tile of [...tiles.keys()]) restore(tile);
  });

  Object.assign(window, { lockedPictureHolds, lockedPictureLightbox });
})();
