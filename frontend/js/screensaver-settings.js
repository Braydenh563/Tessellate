// screensaver-settings.js: Settings, Appearance, Screensaver (L-general-3386, L-general-4650). Every control is named after
// its key in the record (`#screensaver-wait` is `wait`) and goes through `screensaverDo`, as every other way in does; a
// change made elsewhere (Chat, the palette) comes back here by `screensaver-changed`. The scenes are the one list
// (screensaver-list.js): a grid of pictures, each drawn once and small, under a preview that is the scene itself. The
// preview is the only one that runs, and only while it is on the screen. Fetched when the Account pane is built.
(() => {
  const group = $("screensaver-group");
  const box = $("screensaver-preview");
  const grid = $("screensaver-scene");
  const control = (key) => $(`screensaver-${key}`);
  const GROUPS = {
    full: ["Full scenes", "Places with their own weather, hour and season."],
    light: ["Light scenes", "Bright, for a room in daylight."],
    saver: ["Battery savers", "Mostly black, and drawn once a second or less."],
  };
  const sceneOf = (id) => screensaverScenes.find((scene) => scene.id === id);
  const picks = () => [...grid.querySelectorAll("[role=radio]")];
  let drawn = null;
  let inView = true;
  let onScreen = true; // any of the group, not only the preview
  let powered = ""; // "", "plugged" or "battery" (screensaverDo("battery"))

  // --- the grid -----------------------------------------------------------------
  function build() {
    for (const [kind, [name, about]] of Object.entries(GROUPS)) {
      const part = Object.assign(document.createElement("div"), { className: "screensaver-kind" });
      part.setAttribute("role", "group");
      part.setAttribute("aria-label", name);
      const says = Object.assign(document.createElement("p"), { className: "muted", textContent: about });
      says.prepend(Object.assign(document.createElement("strong"), { textContent: name }), " ");
      const row = Object.assign(document.createElement("div"), { className: "screensaver-grid" });
      for (const scene of screensaverScenes.filter((one) => one.group === kind)) {
        const pick = Object.assign(document.createElement("button"), { type: "button", className: "screensaver-pick-card", title: scene.about });
        pick.dataset.scene = scene.id;
        pick.setAttribute("role", "radio");
        pick.append(Object.assign(document.createElement("canvas"), { width: 320, height: 180 }), Object.assign(document.createElement("span"), { textContent: scene.name }));
        pick.addEventListener("click", () => screensaverDo("set", { scene: scene.id }));
        row.append(pick);
        const tick = document.createElement("label");
        tick.append(Object.assign(document.createElement("input"), { type: "checkbox", value: scene.id }), scene.name);
        control("mix").append(tick);
      }
      part.append(says, row);
      grid.append(part);
    }
    for (const saver of screensaverScenes.filter((one) => one.group === "saver")) control("saverScene").add(new Option(saver.name, saver.id));
  }
  //: Left and right go along the scenes; up and down to the one above or below, whichever group it is in.
  function arrows(event) {
    const all = picks();
    const at = all.indexOf(document.activeElement);
    if (at < 0) return;
    const spot = (el) => { const { left, top, width } = el.getBoundingClientRect(); return [left + width / 2, top]; };
    const [x, y] = spot(all[at]);
    const beyond = (way) => all.map((el) => [el, ...spot(el)]).filter(([, , top]) => (top - y) * way > 4)
      .sort((a, b) => (a[2] - b[2]) * way || Math.abs(a[1] - x) - Math.abs(b[1] - x))[0]?.[0];
    const to = {
      ArrowRight: () => all[(at + 1) % all.length], ArrowLeft: () => all.at(at - 1),
      ArrowDown: () => beyond(1), ArrowUp: () => beyond(-1), Home: () => all[0], End: () => all.at(-1),
    }[event.key];
    if (!to) return;
    event.preventDefault();
    const next = to();
    next?.focus();
    next?.click();
  }

  // --- the pictures ---------------------------------------------------------------
  //: The places' are files (`screensaverDo("card")`), each at a good hour, and wait for nothing; the savers' are drawn
  //: after them, one after another, and cost nothing. The postcard last: it is a copy of the first place's.
  const HOURS = { home: "dusk", lake: "dawn", deep: "day", tiles: "day", relief: "day" };
  let drawing = false;
  async function pictures() {
    if (drawing) return;
    drawing = true;
    try {
      const turnOf = ({ dataset }) => (dataset.scene === "still" ? 2 : sceneOf(dataset.scene).group === "saver" ? 1 : 0);
      let card = picks().find((pick) => turnOf(pick) === 0 && pick.firstChild.dataset.done)?.firstChild || null;
      for (const pick of [...picks()].sort((a, b) => turnOf(a) - turnOf(b))) {
        if (!group.open || !onScreen || document.hidden) return;
        const canvas = pick.firstChild;
        if (canvas.dataset.done) continue;
        const { id, group: kind } = sceneOf(pick.dataset.scene);
        const hour = HOURS[id] || "night";
        const filed = kind !== "saver" && (await screensaverDo("card", { canvas, id, hour }));
        if (!filed) {
          await screensaverDo("fetch", id);
          if (kind === "saver") screensaverPaint.savers.small[id](canvas.getContext("2d"), canvas.width, canvas.height, card);
          else await screensaverScene.picture(canvas, id, { hour });
        }
        if (kind !== "saver") card ??= canvas;
        canvas.dataset.done = "1";
        if (!filed) await new Promise((go) => setTimeout(go, 60));
      }
    } finally {
      drawing = false;
    }
  }

  // --- the preview ----------------------------------------------------------------
  let turn = 0;
  async function preview(rec) {
    const mine = (turn += 1);
    clear();
    if (!group.open) return;
    if (sceneOf(rec.scene).group !== "saver") box.style.backgroundImage = `url(/img/scenes/${rec.scene}-${HOURS[rec.scene] || "night"}.webp)`;
    screensaverDo("loading", { layer: box, id: rec.scene });
    await screensaverDo("fetch", rec.scene);
    //: The arrow keys held down: only the one they stop at is started.
    await new Promise((go) => setTimeout(go, 160));
    if (mine !== turn || !group.open || !box.isConnected) return;
    const layer = Object.assign(document.createElement("div"), { className: "screensaver" });
    box.append(layer);
    drawn = screensaverScene(layer, rec, { preview: true });
    if (!inView) drawn.wake(false);
    box.setAttribute("aria-label", `Preview: ${sceneOf(rec.scene).name}`);
    const { ready } = drawn;
    pictures();
    await ready;
    if (mine === turn) box.querySelector(":scope > .screensaver-loading")?.remove();
  }
  function clear() {
    drawn?.stop();
    drawn = null;
    box.replaceChildren();
    box.style.backgroundImage = "";
  }

  // --- the controls ---------------------------------------------------------------
  const PLAIN = ["on", "wait", "where", "lock", "time", "logo", "dim", "hour", "who", "colours", "moves", "sky", "year", "face", "size", "saver", "saverScene", "shuffle", "each"];
  function fill(rec) {
    for (const key of PLAIN) {
      const el = control(key);
      if (el.type === "checkbox") el.checked = rec[key];
      else {
        //: A number of minutes said in Chat that the list does not have.
        if (el.tagName === "SELECT" && ![...el.options].some((one) => one.value === String(rec[key]))) el.add(new Option(`${rec[key]} minutes`, rec[key]));
        el.value = String(rec[key]);
      }
    }
    for (const pick of picks()) {
      const is = pick.dataset.scene === rec.scene;
      pick.setAttribute("aria-checked", String(is));
      pick.tabIndex = is ? 0 : -1;
    }
  }
  function paint(rec, canLock, ticked) {
    fill(rec);
    const scene = sceneOf(rec.scene);
    //: What a start shows when it is not the one chosen here: the battery comes first, then the shuffle (`sceneNow`).
    const saves = powered === "battery" && rec.saver && scene.group !== "saver";
    const instead = saves ? ` On battery now, so a start shows ${sceneOf(rec.saverScene).name}.` : rec.shuffle ? ` Shuffle is on, so what you see is one of the ${ticked.length} ticked below.` : "";
    control("name").textContent = scene.name;
    control("says").textContent = `${scene.about}${instead}`;
    //: A choice is shown while something that may come up has it.
    const live = rec.shuffle ? ticked.map(sceneOf) : [scene];
    for (const row of group.querySelectorAll("[data-own]")) row.classList.toggle("hidden", !live.some((one) => one.own.includes(row.dataset.own)));
    control("logo-row").classList.toggle("hidden", live.every((one) => one.id === "logo"));
    control("time-row").classList.toggle("hidden", live.every((one) => one.id === "clock"));
    control("size-row").classList.toggle("hidden", !rec.time);
    control("behind").classList.toggle("hidden", !scene.behind || (bgArtOn() && bgArtStyle() === scene.id));
    control("colours").querySelector("[value=night]").hidden = live.every((one) => !one.own.includes("hour"));
    for (const id of ["mix", "each-row"]) control(id).classList.toggle("hidden", !rec.shuffle);
    //: Dimmed, it keeps the scene it has: a change later than that is never seen.
    control("each-says").textContent = rec.each && rec.dim && rec.each >= rec.dim ? `It dims after ${rec.dim === 1 ? "1 minute" : `${rec.dim} minutes`}, before it would change.` : "While it runs, until it dims.";
    for (const tick of control("mix").querySelectorAll("input")) tick.checked = ticked.includes(tick.value);
    for (const key of ["wait", "where"]) control(key).disabled = !rec.on;
    control("lock-row").classList.toggle("hidden", !canLock);
    control("saver").disabled = !powered;
    control("saverScene").disabled = !powered || !rec.saver;
    if (!powered) control("saver-says").textContent = "This browser does not say when it is on battery, so nothing changes by itself. You can pick a battery saver above.";
    //: Reset switches itself off; the focus goes to its neighbour, not to the page.
    if (!prefs.has("screensaver") && document.activeElement === control("reset")) control("start").focus({ preventScroll: true });
    control("reset").disabled = !prefs.has("screensaver");
  }

  let last = "";
  async function draw() {
    const [rec, canLock] = [await screensaverDo("read"), await screensaverDo("canLock")];
    if (!grid.firstChild) build();
    powered = await screensaverDo("battery");
    paint(rec, canLock, await screensaverDo("ticked", rec));
    //: What is not in the picture (the wait, the lock) leaves the preview as it is.
    const looks = JSON.stringify([group.open, rec.scene, rec.hour, rec.who, rec.colours, rec.moves, rec.sky, rec.year, rec.face, rec.size, rec.time, rec.logo]);
    if (looks === last && drawn) return;
    last = looks; //: before the wait: a change back while the pictures are still being drawn is a change too
    await preview(rec);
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
  for (const key of PLAIN) {
    const el = control(key);
    el.addEventListener("change", () => {
      if (el.type === "number") return minutes(key, el);
      set(key, el);
    });
  }
  //: At least one stays ticked: none would be a shuffle of nothing.
  control("mix").addEventListener("change", (event) => {
    const on = [...control("mix").querySelectorAll("input:checked")].map((one) => one.value);
    if (on.length) return void screensaverDo("set", { mix: on.join(" ") });
    event.target.checked = true;
    toast("The shuffle needs at least one scene.");
  });
  grid.addEventListener("keydown", arrows);
  control("start").addEventListener("click", () => screensaverDo("start"));
  control("behind").addEventListener("click", async () => {
    const { scene } = await screensaverDo("read");
    const { name } = sceneOf(scene);
    const going = toastProgress(`Loading ${name}…`);
    const there = ({ detail }) => {
      if (detail === scene) return;
      document.removeEventListener("bg-art-loading", there);
      if (detail) going.drop(); // another was chosen meanwhile
      else going.done(`${name} is behind the app now. More choices: Appearance, Animated background.`);
    };
    document.addEventListener("bg-art-loading", there);
    renderBgStyleGrid.choose(scene);
    draw();
  });
  //: The choices by the words the question asks them in; each can be kept.
  const RESET_GROUPS = [
    ["Turned on, and when it starts", ["on", "wait", "where", "lock"]],
    ["Scene", ["scene"]],
    ["Shuffle", ["shuffle", "each", "mix"]],
    ["How the scene looks", ["hour", "who", "colours", "moves", "sky", "year", "face", "size"]],
    ["Time and logo", ["time", "logo"]],
    ["Dimming and battery", ["dim", "saver", "saverScene"]],
  ];
  async function resetScreensaver() {
    const [now, usual] = [await screensaverDo("read"), await screensaverDo("usual")];
    const changed = (key) => String(now[key]) !== String(usual[key]);
    const items = RESET_GROUPS.filter(([, keys]) => keys.some(changed)).map(([label]) => ({ key: label, label }));
    const picked = await askReset("Reset the screensaver", items, { same: "The screensaver is already on its defaults." });
    if (!picked) return;
    const keys = RESET_GROUPS.filter(([label]) => picked.includes(label)).flatMap(([, own]) => own);
    const { was } = await screensaverDo("set", Object.fromEntries(keys.map((key) => [key, usual[key]])));
    const back = Object.fromEntries(keys.map((key) => [key, was[key]]));
    toast("The screensaver is reset.", false, { action: ["Undo", () => screensaverDo("set", back)] });
  }
  control("reset").addEventListener("click", resetScreensaver);
  group.addEventListener("toggle", draw);
  //: The pictures are drawn while any of the group is in sight, and never wait on the preview.
  //: The last report of a batch is the current one (L-ui-modernisation-6701).
  new IntersectionObserver((told) => {
    onScreen = told.at(-1).isIntersecting;
    group.classList.toggle("is-resting", !onScreen);
    if (onScreen) pictures();
  }).observe(group);
  //: Settings closed, or the preview scrolled away: it rests.
  new IntersectionObserver((told) => {
    inView = told.at(-1).isIntersecting;
    box.classList.toggle("is-resting", !inView);
    drawn?.wake(inView && !document.hidden);
  }).observe(box);
  document.addEventListener("visibilitychange", () => drawn?.wake(inView && !document.hidden));
  document.addEventListener("screensaver-changed", draw);
  //: The scene itself over the page: the companion is one, and only one place may run.
  document.addEventListener("screensaver-shown", ({ detail }) => {
    last = "";
    if (!detail) return void draw();
    turn += 1;
    clear();
  });
  draw();
})();
