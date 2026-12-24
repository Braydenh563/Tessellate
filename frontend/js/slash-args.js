// The "/" popup's argument helper (L-chat-854). Once a command is chosen, a strip over the chat box offers its example values as
// tappable chips and one line saying how the command will read what is typed. The words come from `GET /chat/commands/args`
// (`ai/slash_args.py`); a command with no entry there shows nothing. The strip sits above the box's row, so the Send button
// is never covered. Loaded by the `slashArgs` bundle (lazy-entries.js) the first time a command that takes words is chosen.
(() => {
  let data = null;
  const state = { box: null, name: "", strip: null, off: null };

  const readOf = (spec, arg) => {
    const typed = arg.trim();
    if (!typed) return spec.empty;
    if (spec.kind === "number" && !/^\d+$/.test(typed)) return "Say a number, like 5.";
    return spec.reading.replace("{arg}", typed);
  };

  function close() {
    state.strip?.remove();
    state.off?.();
    Object.assign(state, { strip: null, name: "", off: null });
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
      button.className = "chip chip-interactive slash-args-chip";
      button.dataset.value = chip.value;
      //: A tag and a category wear the marks they have everywhere else; the word for the kind is in the name read out.
      const words = Object.assign(document.createElement("span"), { className: "ph-text", textContent: `${chip.hint === "tag" ? "#" : ""}${chip.value}` });
      button.append(...(chip.hint === "category" ? [categoryMark(chip.value)] : []), words);
      button.title = `Use ${chip.value}${chip.hint ? ` (${chip.hint})` : ""}`;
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
    Object.assign(state, { box, name });
    state.strip = build(spec);
    state.strip.classList.toggle("slash-args-inset", Boolean(box.closest(".command-palette-bar")));
    (box.parentElement || box).before(state.strip);
    const onInput = () => paint();
    box.addEventListener("input", onInput);
    box.addEventListener("keydown", keys, true);
    state.strip.addEventListener("keydown", keys);
    state.off = () => {
      box.removeEventListener("input", onInput);
      box.removeEventListener("keydown", keys, true);
    };
    paint();
  }

  ensureModule.slashArgs = chatSlashArgs;
})();
