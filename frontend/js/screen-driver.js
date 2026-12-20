(() => {
  // screen-driver.js: the agent takes the person to places in the app
  // (L-chat-990, CHAT_PLAN "Agent drives the screen"). Loaded by chat.js the
  // first time a tool result carries `client.screen` (`find_on_screen`).
  //
  // It moves and points, through the same two calls a person's click on a
  // Tools and features row makes (`switchTab`, `revealFeature`); it never
  // presses, types or submits, so there is no selector here for a model to
  // fill in. While it runs a frame rings the window and a bar says who is
  // driving. The person always wins: Stop, Escape, or any click, key or wheel
  // of theirs ends the walk before the next step, and the frame comes down in
  // a `finally`, whatever a step did. Each step ends as one audit row.
  const STEP_MS = 1600;
  //: A step that never settles (a bundle that will not load) is dropped, not waited on.
  const HANG_MS = 8000;
  const MOST = 6;
  const KEY = /^[\w:-]{1,60}$/;
  let run = null;

  //: Exactly one of `tab` or `reveal`, both names the catalogue wrote; anything else is not a step.
  const sound = (step) => step && typeof step.name === "string" && step.name.length <= 120 && [step.tab, step.reveal].filter((key) => typeof key === "string" && KEY.test(key)).length === 1;

  function build() {
    const frame = document.createElement("div");
    frame.className = "drive-frame";
    frame.setAttribute("aria-hidden", "true");
    const bar = document.createElement("div");
    bar.className = "drive-bar";
    bar.setAttribute("role", "status");
    const text = document.createElement("span");
    text.className = "drive-bar-text";
    const stop = smallButton("ph:stop Stop", "Stop, or press Escape", () => end("stopped"), false);
    stop.classList.add("drive-stop");
    bar.append(text, stop);
    document.body.append(frame, bar);
    return { frame, bar, text };
  }

  function end(why) {
    if (!run || run.ended) return;
    run.ended = why;
    run.wake?.();
    run.cut?.();
  }

  //: Asked of the page each time, never remembered: the lock can come at any moment of a step.
  const locked = () => !$("lock-overlay")?.classList.contains("hidden");

  //: The person's own input, never the page's: a reveal opens menus with synthetic clicks.
  //: Escape is not swallowed (L-chat-1012): it ends the walk and goes on to close the top layer too, so one press
  //: takes down a modal the walk opened as well as the frame.
  function theirs(event) {
    if (!run || !event.isTrusted) return;
    end("stopped");
  }
  const WATCHED = ["pointerdown", "keydown", "wheel", "touchstart"];

  const pause = (mine, ms) => new Promise((resolve) => {
    const timer = setTimeout(resolve, ms);
    mine.wake = () => { clearTimeout(timer); resolve(); };
  });

  async function land(step) {
    if (locked()) return false;
    if (step.tab) {
      if (!document.querySelector(`[data-tab="${CSS.escape(step.tab)}"]`)) return false;
      await switchTab(step.tab);
      return true;
    }
    return (await revealFeature(step.reveal)) !== false;
  }

  async function driveScreen(steps, walk) {
    steps = (Array.isArray(steps) ? steps : []).filter(sound).slice(0, MOST);
    if (!steps.length) return;
    await lazyScript("/css/screen-driver-lazy.css");
    //: A walk already running ends first; looped, so three calls in a row take turns and never share `run`.
    while (run) {
      end("stopped");
      await run.done;
    }
    const mine = (run = { ended: "", wake: null, cut: null });
    let finished;
    mine.done = new Promise((resolve) => (finished = resolve));
    const outcomes = steps.map(() => "stopped");
    const from = location.hash;
    const ui = build();
    //: A step already running when the app locks is let go of, not waited for (L-chat-1012): the walk ends at once.
    const onLock = () => end("locked");
    //: Watched on the overlay itself, so the lock code (app.js) carries nothing for the walk.
    const lockWatch = new MutationObserver(() => locked() && onLock());
    lockWatch.observe($("lock-overlay"), { attributes: true, attributeFilter: ["class"] });
    WATCHED.forEach((type) => window.addEventListener(type, theirs, { capture: true, passive: type !== "keydown" }));
    try {
      for (const [at, step] of steps.entries()) {
        //: A locked app shows nothing: the walk ends there.
        if (mine.ended || locked()) break;
        ui.text.textContent = `Atlas is showing you ${step.name}`;
        const landed = await Promise.race([land(step).catch(() => false), new Promise((resolve) => setTimeout(() => resolve(false), HANG_MS)), new Promise((resolve) => (mine.cut = () => resolve(false)))]);
        mine.cut = null;
        if (mine.ended) break;
        outcomes[at] = landed ? "shown" : "missing";
        report(walk, step, outcomes[at]);
        await pause(mine, STEP_MS);
      }
    } finally {
      //: Steps never reached end as stopped, each its own row.
      steps.forEach((step, at) => outcomes[at] === "stopped" && report(walk, step, "stopped"));
      WATCHED.forEach((type) => window.removeEventListener(type, theirs, { capture: true }));
      lockWatch.disconnect();
      ui.frame.remove();
      ui.bar.remove();
      run = null;
      finished();
    }
    const missing = steps.filter((_, at) => outcomes[at] === "missing").map((step) => step.name);
    if (missing.length) toast(`${missing.join(", ")} is not on screen here.`, "info");
    //: Undo takes the person back to where the walk found them.
    const last = steps.filter((_, at) => outcomes[at] === "shown").pop();
    //: One audit row a step, as it ends; `keepalive` lets a closed page still report.
    function report(id, step, outcome) {
      if (id) api("/screen-acts/steps", { method: "POST", keepalive: true, body: JSON.stringify({ walk: id, steps: [{ name: step.name, outcome }] }) }).catch(() => {});
    }
    if (last && location.hash !== from) pushUndo(`Walk to ${last.name}`, () => (location.hash = from), () => land(last));
  }

  chatOpenActTarget.screen = driveScreen;
})();
