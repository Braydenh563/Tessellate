// The "/" popup's argument helper (L-chat-854). Once a command is chosen, a strip over the chat box offers its example values as
// tappable chips and one line saying how the command will read what is typed. The words come from `GET /chat/commands/args`
// (`ai/slash_args.py`); a command with no entry there shows nothing. The strip sits above the box's row, so the Send button
// is never covered. Loaded by the `slashArgs` bundle (lazy-entries.js) the first time a command that takes words is chosen.
(() => {
  let data = null;
  const state = { box: null, name: "", strip: null, off: null, spec: null, at: 0, picks: [] };

  const readOf = (spec, arg) => {
    const typed = arg.trim();
    if (!typed) return spec.empty;
    if (spec.kind === "number" && !/^\d+$/.test(typed)) return "Say a number, like 5.";
    return spec.reading.replace("{arg}", typed);
  };

  function close() {
    state.strip?.remove();
    state.off?.();
    Object.assign(state, { strip: null, name: "", off: null, spec: null, at: 0, picks: [] });
  }

  function paint() {
    const { box, name, strip } = state;
    const match = box.value.match(/^\/(\S+) ([^\n]*)$/s);
    if (!match || match[1] !== name) return close();
    const spec = data[name];
    for (const chip of strip.querySelectorAll("button")) chip.setAttribute("aria-pressed", String(chip.dataset.value === match[2].trim()));
    strip.querySelector(".slash-args-line").textContent = readOf(spec, match[2]);
  }

  function choose(value) {
    state.box.value = `/${state.name} ${value}`;
    state.box.dispatchEvent(new Event("input", { bubbles: true }));
    state.box.focus();
    paint();
  }

  function build(spec) {
    const strip = document.createElement("div");
    strip.className = "slash-args";
    strip.setAttribute("role", "group");
    strip.setAttribute("aria-label", `Choices for /${state.name}`);
    for (const chip of spec.chips) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "chip-interactive slash-args-chip";
      button.dataset.value = chip.value;
      button.textContent = chip.hint ? `${chip.value} (${chip.hint})` : chip.value;
      button.title = `Use ${chip.value}`;
      //: Pressing a chip must not take the box's focus away first, or the caret is lost on a touch screen.
      button.addEventListener("mousedown", (e) => e.preventDefault());
      button.addEventListener("click", () => choose(chip.value));
      strip.appendChild(button);
    }
    const line = document.createElement("p");
    line.className = "slash-args-line muted";
    line.setAttribute("role", "status");
    strip.appendChild(line);
    return strip;
  }

  //: L-chat-1110: a command with `steps` (/list) asks one thing at a time (which kinds, which period, which word) and writes
  //: the command line as it goes. Back and Cancel are always there; the forward button says the step's skip words until a
  //: choice is made. The person still presses Send, so the line can be read and changed first.
  const quoted = (word) => (/\s/.test(word) ? `"${word.replace(/"/g, "")}"` : word);

  function stepLine() {
    const parts = [`/${state.name}`];
    state.spec.steps.forEach((step, i) => {
      const got = state.picks[i];
      if (!got || !got.length) return;
      if (step.lead) parts.push(step.lead);
      parts.push(step.multi ? got.join(" ") : step.free ? quoted(got) : got);
    });
    return `${parts.join(" ")} `;
  }

  function stepFill() {
    state.box.value = stepLine();
    state.box.dispatchEvent(new Event("input", { bubbles: true }));
    stepPaint();
  }

  function stepPick(step, value) {
    const at = state.at;
    if (step.multi) {
      const got = state.picks[at] || [];
      state.picks[at] = got.includes(value) ? got.filter((v) => v !== value) : [...got, value];
    } else state.picks[at] = state.picks[at] === value ? "" : value;
    const had = document.activeElement?.dataset?.value === value;
    stepFill();
    if (had) state.strip.querySelector(`[data-value="${CSS.escape(value)}"]`)?.focus();
  }

  function stepChips(step, body) {
    const got = state.picks[state.at] || (step.multi ? [] : "");
    if (step.free) {
      const field = document.createElement("input");
      field.type = "text";
      field.className = "slash-steps-word";
      field.value = got;
      field.setAttribute("aria-label", step.ask);
      field.addEventListener("input", () => { state.picks[state.at] = field.value.trim(); state.box.value = stepLine(); stepPaint(false); });
      field.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); stepGo(1); } });
      return body.appendChild(field);
    }
    for (const value of step.chips) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "chip-interactive slash-args-chip";
      button.dataset.value = value;
      button.textContent = value;
      button.setAttribute("aria-pressed", String(step.multi ? got.includes(value) : got === value));
      button.addEventListener("mousedown", (e) => e.preventDefault());
      button.addEventListener("click", () => stepPick(step, value));
      body.appendChild(button);
    }
  }

  function stepPaint(rebuild = true) {
    const { strip, spec, at } = state;
    const step = spec.steps[at];
    const last = at === spec.steps.length - 1;
    const got = state.picks[at];
    strip.querySelector(".slash-args-line").textContent = `Step ${at + 1} of ${spec.steps.length}: ${step.ask}`;
    if (rebuild) {
      const body = strip.querySelector(".slash-steps-body");
      body.replaceChildren();
      stepChips(step, body);
    }
    strip.querySelector(".slash-steps-back").disabled = at === 0;
    const next = strip.querySelector(".slash-steps-next");
    next.textContent = last ? "Done" : got && got.length ? "Next" : step.skip || "Next";
    next.disabled = Boolean(step.multi && !(got && got.length));
  }

  function stepGo(by) {
    const at = state.at + by;
    if (at >= state.spec.steps.length) {
      state.box.focus();
      return close();
    }
    state.at = Math.max(0, at);
    stepPaint();
    (state.strip.querySelector(".slash-steps-word, .slash-args-chip") || state.box).focus();
  }

  function stepCancel() {
    state.box.value = "";
    state.box.dispatchEvent(new Event("input", { bubbles: true }));
    state.box.focus();
    close();
  }

  function buildSteps() {
    const strip = document.createElement("div");
    strip.className = "slash-args slash-steps";
    strip.setAttribute("role", "group");
    strip.setAttribute("aria-label", `Guide for /${state.name}`);
    const line = document.createElement("p");
    line.className = "slash-args-line slash-steps-ask";
    line.setAttribute("role", "status");
    const body = document.createElement("div");
    body.className = "slash-steps-body";
    const nav = document.createElement("div");
    nav.className = "slash-steps-nav";
    for (const [cls, words, run, filled] of [["slash-steps-cancel", "Cancel", stepCancel], ["slash-steps-back", "Back", () => stepGo(-1)], ["slash-steps-next", "Next", () => stepGo(1), true]]) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `${filled ? "" : "ghost "}small ${cls}`;
      button.textContent = words;
      button.addEventListener("mousedown", (e) => e.preventDefault());
      button.addEventListener("click", run);
      nav.appendChild(button);
    }
    strip.append(line, body, nav);
    return strip;
  }

  //: Escape closes it from the box or a chip; Up from the box and Left/Right among the chips are the keyboard's way in.
  function keys(e) {
    const chips = [...state.strip.querySelectorAll("button")];
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      state.box.focus();
      return close();
    }
    const at = chips.indexOf(document.activeElement);
    if (e.target === state.box && e.key === "ArrowUp" && chips.length && !e.shiftKey) {
      e.preventDefault();
      chips[0].focus();
    } else if (at !== -1 && (e.key === "ArrowRight" || e.key === "ArrowLeft")) {
      e.preventDefault();
      chips[(at + (e.key === "ArrowRight" ? 1 : chips.length - 1)) % chips.length].focus();
    } else if (at !== -1 && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
      e.preventDefault();
      state.box.focus();
    }
  }

  async function chatSlashArgs(boxId, name) {
    close();
    const box = document.getElementById(boxId);
    if (!box) return;
    try {
      data = (await apiJson("/chat/commands/args")).args || {};
    } catch {
      return;
    }
    const spec = data[name];
    if (!spec || box.value !== `/${name} `) return;
    Object.assign(state, { box, name, spec, at: 0, picks: [] });
    state.strip = spec.steps ? buildSteps() : build(spec);
    (box.parentElement || box).before(state.strip);
    const onInput = () => (spec.steps ? !box.value.startsWith(`/${name}`) && close() : paint());
    box.addEventListener("input", onInput);
    box.addEventListener("keydown", keys, true);
    state.strip.addEventListener("keydown", keys);
    state.off = () => {
      box.removeEventListener("input", onInput);
      box.removeEventListener("keydown", keys, true);
    };
    if (spec.steps) stepPaint();
    else paint();
  }

  ensureModule.slashArgs = chatSlashArgs;
})();
