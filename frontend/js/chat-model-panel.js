// chat-model-panel.js: model spec and health, response modes, persona, usage, context meter, turn count. A classic script sharing the page globals, split out of chat.js (L-world-class-770); loaded right after it.

// What the backend says about the model in use. Fetched when the Models
// screen is drawn rather than polled: none of it changes while the app runs.
//: **The context window, per model, set by hand.**
//:
//: Asked for (INBOX 77): "the window itself should be manageable by the user
//: and auto when set ... a `num_ctx` preference per model in Settings, Models
//: with Auto (the model file's value) or a number, sent on every request; the
//: badge shows 'used / window'". The badge half shipped first; this is the
//: window half.
//:
//: The box edits whichever chat model is selected and the app stores one entry
//: per model (`model_context_windows` in preferences), so switching models
//: switches what the box says rather than carrying one machine-wide number
//: across a 4k model and a 32k one. Empty is auto, which is stored as the
//: absence of a number: `usable_context` in provider.py then reads the window
//: from the model file or the server's catalog exactly as it always has.
//:
//: **Saved on change and on blur, not on a Save button**, because this screen
//: has no Save button and every other control on it writes as you touch it. A
//: number box fires `change` when it is committed (Enter, or focus leaving),
//: which is the event that means "I meant that", and `input` would PUT once
//: per keystroke while somebody types 16384.
let modelContextModel = "";

//: Stand-in: the spec list, window box and health note live in the lazy model-spec.js.
function renderModelSpec(modelName) {
  return lazyScript("/js/model-spec.js").then(() => renderModelSpec.run(modelName));
}

// Both pickers for the response preset: the Chat toolbar's and the Notes
// quick-ask box's. Two controls, one stored preference, the quick-ask box
// always obeyed the saved mode and simply had no way to set it, so this is a
// second way in rather than a second setting. Listed rather than found by
// class so a stray `.small-select` can never join by accident.
const RESPONSE_MODE_SELECTS = ["response-mode-select", "ask-mode-select"];

// The response presets, fetched once. Served by /chat/modes rather than
// listed here so adding a fourth is a change to `ai/presets.py` alone (§11).
//: Read once, painted again when either picker's surface is built (Ask's is on Notes; L-world-class-875).
const loadResponseModes = (() => {
  let body = null;
  const paint = () => {
    const selects = RESPONSE_MODE_SELECTS.map((id) => document.getElementById(id)).filter(Boolean);
    if (!selects.length || !body || !body.modes) return;
    const active = body.modes.find((m) => m.id === body.active);
    for (const select of selects) {
      select.replaceChildren();
      for (const mode of body.modes) {
        const option = document.createElement("option");
        option.value = mode.id;
        option.textContent = mode.label;
        option.title = mode.description;
        if (mode.id === body.active) option.selected = true;
        select.appendChild(option);
      }
      if (active) select.title = active.description;
    }
    personaOptions.pill();
  };
  onSurface("chat", paint);
  //: The Ask box's picker is built with the notes surface: painted only with Chat's, it opened an
  //: empty list on a session that had not opened Chat (menus.js at 1440).
  onSurface("notes", paint);
  return async () => {
    body = await apiJson("/chat/modes", { silent: true }).catch(() => null);
    paint();
  };
})();

// Picking in one picker moves the other. Without this the two would drift
// apart the moment either was touched, and the one you weren't looking at
// would be lying about what the next answer will do.
async function setResponseMode(chosen) {
  for (const id of RESPONSE_MODE_SELECTS) {
    const select = $(id);
    if (!select) continue;
    select.value = chosen;
    const option = select.selectedOptions[0];
    select.title = (option && option.title) || "";
  }
  personaOptions.pill();
  // Changing the picker changes the default too, otherwise someone who works
  // in Quick would re-pick it on every reload. The *request* still carries the
  // mode per turn, so this is "remember what I chose" rather than a second
  // setting that can disagree with the dropdown.
  await apiJson("/preferences", {
    method: "PUT",
    body: JSON.stringify({ response_mode: chosen }),
  }).catch(() => {});
}

//: A persona's mark into its holder: the generated face for every persona
//: but the app's own voice, which keeps the app's emblem. Shared by the
//: persona rows in Settings and the chat's persona picker, so the two
//: cannot draw one persona two ways.
function fillPersonaMark(holder, name, size = 20) {
  if (!holder) return;
  //: Nothing to draw a face from (no name yet): the app's own animated mark,
  //: never an empty box (the owner: "the default for no avatar selected
  //: should be the animated app logo everywhere").
  if (!name) {
    renderEmblem(holder, size, { animate: true });
    return;
  }
  //: Atlas has a face of its own now (`atlasMark`, avatars.js): the logo's
  //: ring of linked notes orbiting a globe in the accent colour. `nameMark`
  //: draws it for the assistant's name. The chat's reply label keeps the
  //: live logo, so the app's mark and Atlas's face both stay in the app.
  //: The faces arrive after the page (`afterCharacters`, lazy-entries.js).
  const seed = name === aiNameNow() ? "Atlas" : name;
  //: A face is drawn in a task of its own and cut up in the next (`nameMark` part "draw", as `paintUserMarks`): in
  //: the caller's task, the pill's mark was 64 ms at 4x inside Chat's idle build (L-general-1627). A cached face skips the draw.
  const fill = () => holder.replaceChildren(nameMark(seed, size));
  afterCharacters(() => (seed === "Atlas" ? fill() : setTimeout(() => (nameMark(seed, size, "draw"), setTimeout(fill)))), () => plainHead(holder, name));
}

function personaOptions() {
  // Built-ins + the user's custom personas (deduped: an edited built-in
  // is stored under the same name); the active one pre-selected.
  const select = $("persona-select");
  const custom = (prefsCache && prefsCache.personas) || [];
  const active = personaDisplayName(prefsCache && prefsCache.active_persona);
  const names = [
    ...new Set([aiNameNow(), "Coach", "Analyst", ...custom.map((p) => p.name)]),
  ];
  // name -> its prompt, so the dropdown can describe each persona on hover.
  const overrides = new Map(custom.map((p) => [p.name, p]));
  const fullPrompt = (name) => (overrides.get(name) || {}).prompt || builtinPersonas()[name] || "";
  const describe = (name) => fullPrompt(name).replace(/^([^]{199})[^]{2,}/, "$1…");
  select.replaceChildren();
  for (const name of names) {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    option.title = describe(name); // hover shows what this persona does
    if (name === active) option.selected = true;
    select.appendChild(option);
  }
  // Also surface the active persona's description on the closed select itself.
  select.title = describe(active);
  // The full prompt, not the hover excerpt: the preview panel exists precisely so
  // the instructions the model is given aren't a 200-character preview.
  //: The preview shows the text the model gets, so `{ai_name}` is filled
  //: here the way `librarian.fill_ai_name` fills it on the server.
  const showPrompt = (name) => {
    $("persona-prompt-text").textContent =
      fullPrompt(name).replaceAll("{ai_name}", aiNameNow()) || "This persona adds no instructions of its own.";
  };
  showPrompt(active);
  personaOptions.pill();
  select.onchange = () => {
    select.title = describe(select.value);
    showPrompt(select.value);
    personaOptions.pill();
  };
}

//: **The persona and length pill** (the owner, 2026-12-13: "quick button dropdown to select a persona or
//: response style??"). One `kebabMenu` in the composer bar, beside the model picker: its opener shows the
//: persona's mark, name and the length ("Atlas · Normal"); its rows are two headed sets of radio rows. A row
//: sets the hidden select that holds that state and fires its change, so the preference, the greeting redraw,
//: the persona peek and the Ask box's length picker each keep their one path. Drawn again on every change.
//: Neither set waits for a model: with none, a persona opens and closes a composed answer in its voice
//: (`chat_service_composed._in_persona`) and the length cuts or extends it (`composer_tone.fit`).
//: A property of `personaOptions`, not a global of its own (`tests/test_global_scope_ratchet.py`).
personaOptions.pill = function chatVoicePill() {
  //: Not `$`: for the unbuilt Chat page's id it builds the whole page, 103 ms at 4x inside the Notes build's idle slot (L-general-653); Chat's own build paints again (`onSurface("chat", paint)`).
  //: All three are Chat's; `$` for the selects ran before the slot's check and built Chat at boot all the same (L-general-1627: 52 ms at 4x).
  const [slot, persona, length] = ["chat-voice-slot", "persona-select", "response-mode-select"].map((id) => document.getElementById(id));
  if (!slot || !persona || !length || !persona.options.length) return;
  const pick = (select, value) => () => {
    if (select.value === value) return;
    select.value = value;
    select.dispatchEvent(new Event("change", { bubbles: true }));
  };
  const lengthOption = length.selectedOptions[0];
  const named = `${persona.value}${lengthOption ? ` · ${lengthOption.textContent}` : ""}`;
  //: Read again as the menu opens: the model can come or go after it was drawn.
  const personaHeading = () => (aiIsOff(true) ? "Persona: its voice only, with no model" : "Persona");
  const items = [
    { heading: personaHeading(), group: "persona" },
    ...[...persona.options].map((option) => ({
      label: option.value,
      radio: true,
      current: option.value === persona.value,
      group: "persona",
      title: option.title,
      lead: () => {
        const mark = document.createElement("span");
        mark.className = "persona-mark";
        mark.setAttribute("aria-hidden", "true");
        fillPersonaMark(mark, option.value, 18);
        return mark;
      },
      run: pick(persona, option.value),
    })),
    { heading: "Answer length", group: "length" },
    ...[...length.options].map((option) => ({
      label: option.textContent,
      radio: true,
      current: option.value === length.value,
      group: "length",
      title: option.title,
      run: pick(length, option.value),
    })),
  ];
  const hadFocus = slot.contains(document.activeElement);
  //: Rows are built on the first press (the Library card's recipe): a persona mark per row was 42 to 91 ms at 4x in the idle slot (L-general-653).
  const wrap = kebabMenu([], "Persona and answer length");
  const opener = wrap.querySelector(":scope > button");
  opener.id = "chat-voice-pill";
  opener.classList.remove("icon-only", "kebab-opener");
  opener.classList.add("chat-voice-pill");
  const mark = document.createElement("span");
  mark.className = "persona-mark";
  mark.setAttribute("aria-hidden", "true");
  //: The face is 160 elements of Chat's first frame (L-general-8150): before the first visit it waits for the page to be up,
  //: in a holder of its own size. A pill built again on a page seen before has it at once.
  const face = () => mark.isConnected && fillPersonaMark(mark, persona.value, 18);
  if (revealTab.firsts.get("chat") === true) fillPersonaMark(mark, persona.value, 18);
  else revealTab.onFirst("chat", () => pageArrives.after(face));
  const words = document.createElement("span");
  words.className = "chat-voice-words";
  words.textContent = named;
  const caret = document.createElement("i");
  //: The select recipe's caret, which turns while its menu is open: this one stayed pointing down (the owner, 2026-12-13).
  caret.className = "ph ph-caret-down select-caret";
  caret.setAttribute("aria-hidden", "true");
  opener.replaceChildren(mark, words, caret);
  opener.setAttribute("aria-label", `Persona and answer length: ${named.replace(" · ", ", ")}`);
  //: The whole name where the words are cut (a narrow dock, a long persona name).
  opener.title = named.replace(" · ", ", ");
  opener.setAttribute("aria-description", "Who answers, and how long the answers are");
  //: At a phone's width the pill sits in the options panel, so the gear says who is answering (L-chat-787).
  const gear = $("chat-dock-more-btn");
  if (gear) gear.title = `Chat options: answering as ${persona.value}`;
  //: The menu is held here: open, it is moved out of the wrap, and a second press wrote its rows into the pill (the owner, 2026-12-22).
  const menu = wrap.lastChild;
  wrap.addEventListener("click", () => {
    if (!menu.firstChild) kebabMenu.rows(menu, items);
    menu.querySelector(".menu-heading").textContent = personaHeading();
  }, true);
  slot.replaceChildren(wrap);
  if (hadFocus) opener.focus();
};

// You could choose a persona but never read what it told the model to do, 
// which makes the choice a guess. This shows the actual system prompt.
function togglePersonaPrompt() {
  const panel = $("persona-peek-panel");
  const showing = panel.classList.toggle("hidden");
  $("persona-peek").setAttribute("aria-expanded", !showing);
}

// A running total for the whole conversation. Per-message counts can't tell
// you when a thread has grown heavy enough to be worth starting over.
function renderChatUsage(tokens) {
  const el = $("chat-usage");
  if (!el) return;
  const total = Number(tokens) || 0;
  el.hidden = total === 0;
  el.textContent = total ? `This whole chat: ${formatTokens(total)} tokens` : "";
  renderChatTurnCount();
}

//: **The conversation-level context meter.**
//:
//: Fed from the last turn's `stats` (prompt tokens against the window the turn
//: was budgeted for: `context_tokens`, which `ollama_client` has always sent).
//: Thresholds are Odysseus's: quiet under 70%, a warning at 70, a real alarm
//: at 85, because past about 85 the next turn starts losing the oldest part of
//: its own prompt and the answer quietly gets worse with nothing on screen
//: saying why.
function renderChatContextMeter(stats) {
  const pill = $("chat-context");
  if (!pill) return;
  const used = stats && Number(stats.prompt_tokens);
  const window = stats && Number(stats.context_tokens);
  if (!used || !window) {
    pill.hidden = true;
    return;
  }
  const pct = Math.min(100, Math.round((used / window) * 100));
  pill.hidden = false;
  // INBOX 77: "text wrong ... the badge shows 'used / window'". A raw
  // percentage answered "how full", which the colour already says at a
  // glance; the two counts answer the question a percentage cannot, how
  // much room is actually left to work with.
  // The word names what the counts are of: "1.8k / 8.2k" alone was a riddle.
  pill.textContent = `Context ${compactTokens(used)} / ${compactTokens(window)}`;
  pill.classList.toggle("is-warn", pct >= 70 && pct < 85);
  pill.classList.toggle("is-danger", pct >= 85);
  const approx = stats.usage_source === "estimated" ? "about " : "";
  pill.title = `Context used: ${approx}${compactTokens(used)} of ${compactTokens(window)}`;
  pill.setAttribute("aria-description", "Open for what fills it");
  //: The popover's rows (usage-ledger.js, lazy: the boot gzip ratchet).
  ensureModule("usageLedger").then(() => renderChatContextPop(stats, used, window, pct));
}


//: How long the thread is: Compress and Fork both answer "this has got long", which a token count does not say in a unit anyone thinks in.
function renderChatTurnCount() {
  const el = $("chat-turns");
  if (!el) return;
  const turns = (chatConv && chatConv.turns && chatConv.turns.length) || 0;
  el.hidden = turns === 0;
  el.textContent = turns === 1 ? "1 exchange" : `${turns} exchanges`;
}
