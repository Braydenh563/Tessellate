// screensaver-settings.js: Settings, Account, Screensaver (L-general-3386). Every control is named after its key in the
// record (`#screensaver-wait` is `wait`) and goes through `screensaverDo`, as every other way in does; a change made
// elsewhere (Chat, the palette) comes back here by `screensaver-changed`. The preview is the scene itself, drawn small
// and still, only while the group is open. Fetched when the Account pane is built.
(() => {
  const group = $("screensaver-group");
  const box = $("screensaver-preview");
  const control = (key) => $(`screensaver-${key}`);
  const SAYS = {
    home: "A room where the companion walks about, reads, rests and looks out.",
    still: "The same room with the companion standing. Nothing moves.",
    sky: "Your notes as stars, their links as lines. No titles or names.",
    clock: "The time, large. It shifts a little each minute.",
  };
  let drawn = null;
  let inView = true;

  function paint(rec, canLock) {
    for (const [key, value] of Object.entries(rec)) {
      const el = control(key);
      if (el.type === "checkbox") el.checked = value;
      else {
        //: A number of minutes said in Chat that the list does not have.
        if (el.tagName === "SELECT" && ![...el.options].some((one) => one.value === String(value))) el.add(new Option(`${value} minutes`, value));
        el.value = String(value);
      }
    }
    $("screensaver-scene-says").textContent = SAYS[rec.scene];
    group.querySelectorAll("[data-scenes]").forEach((row) => row.classList.toggle("hidden", !row.dataset.scenes.split(" ").includes(rec.scene)));
    for (const key of ["wait", "where"]) control(key).disabled = !rec.on;
    $("screensaver-lock-row").classList.toggle("hidden", !canLock);
    $("screensaver-keys").textContent = shortcutHint("screensaver") || "its shortcut";
    //: Reset switches itself off; the focus goes to its neighbour, not to the page.
    if (!prefs.has("screensaver") && document.activeElement === $("screensaver-reset")) $("screensaver-start").focus({ preventScroll: true });
    $("screensaver-reset").disabled = !prefs.has("screensaver");
  }

  async function draw() {
    const [rec, canLock] = [await screensaverDo("read"), await screensaverDo("canLock")];
    paint(rec, canLock);
    drawn?.stop();
    drawn = null;
    box.replaceChildren();
    if (!group.open) return;
    await screensaverScene.ready(rec);
    const layer = document.createElement("div");
    layer.className = "screensaver";
    box.replaceChildren(layer);
    drawn?.stop();
    drawn = screensaverScene(layer, rec, { preview: true });
    if (!inView) drawn.wake(false);
    box.setAttribute("aria-label", `Preview: ${control("scene").selectedOptions[0].textContent}`);
  }

  function set(key, el) {
    const value = el.type === "checkbox" ? el.checked : /^\d+$/.test(el.value) ? Number(el.value) : el.value;
    screensaverDo("set", { [key]: value });
  }

  //: Past an end of the wait, the end itself, and said; no number at all leaves what was chosen.
  async function minutes(key, el) {
    const said = Math.round(Number(el.value));
    const is = el.value.trim() ? Math.min(60, Math.max(1, said)) : (await screensaverDo("read"))[key];
    if (is !== said || !el.value.trim()) toast("The screensaver can wait 1 to 60 minutes.");
    el.value = String(is);
    set(key, el);
  }
  for (const key of ["on", "scene", "wait", "where", "lock", "time", "dim", "hour", "who", "colours", "moves"]) {
    const el = control(key);
    el.addEventListener("change", () => {
      if (el.type === "number") return minutes(key, el);
      set(key, el);
    });
  }
  $("screensaver-start").addEventListener("click", () => screensaverDo("start"));
  $("screensaver-reset").addEventListener("click", async () => {
    const was = await screensaverDo("reset");
    toast("The screensaver is back to its defaults.", false, { action: ["Undo", () => screensaverDo("set", was)] });
  });
  group.addEventListener("toggle", draw);
  //: Settings closed, or the group scrolled away: its minute timer rests too.
  new IntersectionObserver(([seen]) => {
    inView = seen.isIntersecting;
    drawn?.wake(inView && !document.hidden);
  }).observe(box);
  document.addEventListener("screensaver-changed", draw);
  draw();
})();
