// names.js: what the app calls a thing, and what a manual for the program behind it would call it
// (L-general-8600). One table with both, [plain, technical]; Settings, Appearance chooses which one shows,
// and the other is then in the control's tooltip and its help card.
//
// Nothing types a name of this table a second time (tests/test_names_table.py): it is written as a token,
//   `{name:searchModels}`       the name as it stands on a label
//   `{name:searchModels|low}`   the same inside a sentence
//   `{name:pkgSpelling:Dutch}`  a name made for one of many: the word stands where the row has its %
// - in the markup, on an element of its own: `data-say="{name:searchModels}"` for its text, `data-say-title`,
//   `data-say-label` (aria-label) and `data-say-about` (aria-description), filled when the surface is built;
// - in script, `appName.fill(text)`, or `appName.say(element, text)` when the element outlives the switch.
//   A table of rows made at load gives its label as a getter, so it is read when it is shown;
// - on the server, the same token through core/names.py, which reads this file (JSON between its braces).
(() => {
  const TABLE = {
    "keepAtlas": ["Keep Atlas on this computer", "Keep Atlas on this machine"],
    "modelServer": ["Model server", "Model backend"],
    "readsAtOnce": ["How much it reads at once", "Context window"],
    "readsAtOnceShort": ["Reads at once", "Declared window"],
    "readRoom": ["What it can read at once", "The context window"],
    "compression": ["Compression", "Quantisation"],
    "backgroundModel": ["Background model", "Utility model"],
    "testModels": ["Test my models", "Model bench"],
    "withoutModel": ["Without a model", "Composer, no model"],
    "searchModels": ["Search models", "Embedding models"],
    "searchModel": ["Search model", "Embedding model"],
    "readAgain": ["Apply and read notes again", "Apply and re-index"],
    "rebuildSearch": ["Rebuilding search", "Search index rebuild"],
    "matchMeaning": ["Match by meaning", "Semantic search"],
    "tidyAuto": ["Tidy notes automatically", "Enable autonomous optimization"],
    "tidyNow": ["Tidy now", "Run optimization now"],
    "tidyRun": ["Automatic tidying", "Autonomous optimization"],
    "atlasBackground": ["Atlas, in the background", "Background pass"],
    "modelSpeed": ["Model speed", "Model latency"],
    "otherApp": ["Using your notebook from another app", "What is MCP"],
    "otherSearch": ["Use another search service", "Use another provider"],
    "savedPreviews": ["Saved previews and thumbnails", "Cached previews and thumbnails"],
    "refreshFiles": ["Refresh app files", "Clear app cache"],
    "importFolder": ["Import a whole folder", "Import a whole vault folder"],
    "speakersPackage": ["Speakers package", "Speakers bundle"],
    "copyNoteLink": ["Copy a link for a note", "Copy markdown reference"],
    "toBin": ["Move to bin", "Drop"],
    "allToBin": ["Move all to bin", "Drop all"],
    "rearrange": ["Rearrange", "Regenerate"],
    "theCursor": ["The cursor", "The caret"],
    "cursorPosition": ["Cursor position", "Caret position"],
    "putBackChange": ["Put back the compared change", "Put back the compared hunk"],
    "linkHere": ["Link it here", "Link the fence"],
    "bulletStyles": ["Bullet styles", "Dot point styles"],
    "printResolution": ["Print resolution", "Print dpi"],
    "boardSettings": ["Board settings", "Board configuration"],
    "alignTo": ["Align to this one", "Align to key object"],
    "pkgPdf": ["Read scanned PDFs", "Read scanned PDFs (pypdfium2)"],
    "pkgVoice": ["Voice notes", "Voice notes (faster-whisper)"],
    "pkgWindow": ["Desktop window", "Desktop window (pywebview)"],
    "pkgMeaning": ["Search by meaning", "Search by meaning (fastembed)"],
    "pkgImport": ["Import documents", "Import documents (markitdown)"],
    "pkgTools": ["Tool calling without Ollama", "Tool calling without Ollama (needle)"],
    "pkgRunner": ["Built-in model runner", "Built-in model runner (llama-cpp-python)"],
    "pkgSpeakers": ["Speaker labels, engine", "Speaker labels, engine (sherpa-onnx)"],
    "pkgSpeech": ["Speech detection, engine", "Speech detection, engine (onnxruntime)"],
    "pkgReads": ["Browser-like web reads", "Browser-like web reads (curl_cffi)"],
    "pkgText": ["Read text in pictures", "Read text in pictures (RapidOCR)"],
    "pkgTextOther": ["Read text in pictures another way", "Read text in pictures another way (Tesseract)"],
    "pkgPython": ["Run Python files", "Run Python files (Pyodide)"],
    "pkgLint": ["Python lint", "Python lint (Ruff)"],
    "pkgGrammar": ["A second grammar checker", "A second grammar checker (LanguageTool)"],
    "pkgTranslate": ["Translate offline", "Translate offline (Bergamot, English to Spanish)"],
    "pkgLocalModel": ["Built-in model", "Built-in model (Qwen2.5 0.5B Instruct)"],
    "pkgSpeakerModels": ["Speaker labels, models", "Speaker labels, models (pyannote and WeSpeaker)"],
    "pkgCaptions": ["Live captions, engine", "Live captions, engine (whisper.cpp)"],
    "pkgCaptionsModel": ["Live captions, model", "Live captions, model (tiny.en)"],
    "pkgVoiceEngine": ["Natural voice, engine", "Natural voice, engine (Piper)"],
    "pkgVoiceEnglish": ["Natural voice, English", "Natural voice, English (LJ Speech)"],
    "pkgSpeechModel": ["Speech detection, model", "Speech detection, model (Silero VAD)"],
    "pkgSpelling": ["% spelling", "% spelling (Hunspell)"],
    "pkgTranslateTo": ["Translate offline: %", "Translate offline: % (Bergamot)"],
    "pkgTextIn": ["Read % in pictures", "Read % in pictures (RapidOCR)"]
  };
  const KEY = "technical-names";
  const TOKEN = /\{name:(\w+(?::[^{}|]+)?)(\|low)?\}/g;
  const PARTS = { say: null, sayTitle: "title", sayLabel: "aria-label", sayAbout: "aria-description" };
  const SELECTOR = "[data-say], [data-say-title], [data-say-label], [data-say-about]";
  //: A name that starts with a name of its own keeps its capital inside a sentence.
  const low = (name) => (/^(Atlas|MCP)\b/.test(name) ? name : name[0].toLowerCase() + name.slice(1));

  //: Read when a name is first shown, not at load: this file comes before app.js, and so before prefs.js.
  let shown = null;
  const read = () => prefs.get(KEY) === "on";
  const technical = () => (shown ??= read());

  //: Both names of a key; none for a key that is not here, so a note called `{name:key}` keeps its own words.
  const pairOf = (key) => {
    const [row, word] = key.split(":");
    return Object.hasOwn(TABLE, row) ? TABLE[row].map((name) => (word ? name.replace("%", word) : name)) : null;
  };
  const appName = (key) => pairOf(key)[technical() ? 1 : 0];
  const other = (key) => pairOf(key)[technical() ? 0 : 1];
  const fill = (text, name = appName) => text.replace(TOKEN, (as, key, lower) => (!pairOf(key) ? as : lower ? low(name(key)) : name(key)));
  const keysIn = (text) => [...new Set([...(text ?? "").matchAll(TOKEN)].map((m) => m[1]).filter(pairOf))];
  const also = (keys) => `Also called ${keys.map(other).join(", ")}`;

  const pair = (key) => `${appName(key)}: also called ${other(key)}`;

  //: The words a control is described by, for a screen reader: `aria-describedby` needs an element, so each stands
  //: once in a hidden list at the end of the page. A control with a description of its own keeps it, in front.
  let described = 0;
  const ownAbout = new WeakMap();
  function describe(control, keys) {
    const own = control.dataset.sayAbout;
    if (own || control.getAttribute("aria-description")) ownAbout.set(control, own ? fill(own) : control.getAttribute("aria-description"));
    const about = ownAbout.get(control);
    const id = about ? (control.dataset.also ??= `also-own-${(described += 1)}`) : `also-${keys.join("-").replace(/\W+/g, "-")}`;
    let line = document.getElementById(id);
    if (!line) {
      let list = document.getElementById("also-called");
      if (!list) {
        list = Object.assign(document.createElement("div"), { id: "also-called", hidden: true });
        document.body.append(list);
      }
      line = Object.assign(document.createElement("span"), { id });
      list.append(line);
    }
    line.textContent = `${about ? `${about.replace(/\.$/, "")}. ` : ""}${also(keys)}`;
    const named = (control.getAttribute("aria-describedby") ?? "").split(" ").filter((one) => one && !one.startsWith("also-"));
    control.setAttribute("aria-describedby", [...named, id].join(" "));
    control.removeAttribute("aria-description");
  }

  const ownTitle = new WeakMap();
  const saidTitle = new WeakMap();
  //: Text that is read as a sentence, or drawn by the system: the name in it is not a control's own.
  const PROSE = "p, small, li, option, .muted, .help-body *";
  function dressOne(el) {
    for (const [part, attribute] of Object.entries(PARTS)) {
      const text = el.dataset[part];
      if (text == null) continue;
      if (attribute) el.setAttribute(attribute, fill(text));
      else if (el.textContent !== fill(text)) el.textContent = fill(text);
    }
    const keys = keysIn(el.dataset.say);
    if (!keys.length || el.matches(PROSE)) return;
    const holder = el.closest("button, summary, label, a, [role='menuitem']") ?? el;
    //: The holder's own title is kept in front, one it is given later included (`smallButton` names itself last).
    if (holder.dataset.sayTitle) ownTitle.set(holder, fill(holder.dataset.sayTitle));
    else if (holder.title !== saidTitle.get(holder)) ownTitle.set(holder, holder.title);
    const says = ownTitle.get(holder);
    holder.title = `${says ? `${says}. ` : ""}${also(keys)}`;
    saidTitle.set(holder, holder.title);
    const control = holder.localName === "label" ? holder.control ?? holder.querySelector("input, select") : holder;
    if (control) describe(control, keys);
  }

  Object.assign(appName, {
    KEY,
    TABLE,
    fill,
    other,
    also,
    low: (key) => low(appName(key)),
    technical,
    //: Both names of every token in a text, for a search that has to find a thing by either.
    both: (text) => keysIn(text).flatMap(pairOf).join(" "),
    //: The same for everything an element holds, itself included.
    bothIn: (root) => [root, ...root.querySelectorAll(SELECTOR)]
      .map((el) => appName.both(`${el.dataset?.say ?? ""} ${el.dataset?.sayLabel ?? ""}`)).join(" ").trim(),
    say(el, text) {
      el.dataset.say = text;
      dressOne(el);
      //: Again once its builder is done with it: a button gets its title and its description after its label.
      if (keysIn(text).length) queueMicrotask(() => dressOne(el));
      return el;
    },
    //: Any text into an element: one that names something follows the switch, the rest is plain text.
    put(el, text) {
      //: Asked first as plain text: every icon and label of a list goes through here (setLabel).
      if (!`${text}`.includes("{name:") || !keysIn(text).length) el.textContent = text;
      else appName.say(el, text);
      return el;
    },
    //: A table of commands made at load: what it says is read when it is shown, and both names find it (`words`).
    //: `says` keeps the token, for a list that puts it into a control of its own (`put`).
    live(rows) {
      for (const row of rows) {
        row.says = row.menu || row.label;
        for (const part of ["label", "menu", "title"]) {
          const text = row[part];
          if (!keysIn(text).length) continue;
          row.words = `${row.words ?? ""} ${appName.both(text)}`.trim();
          Object.defineProperty(row, part, { get: () => fill(text), enumerable: true });
        }
      }
      return rows;
    },
    dress(root = document) {
      if (root.matches?.(SELECTOR)) dressOne(root);
      for (const el of root.querySelectorAll(SELECTOR)) dressOne(el);
    },
    //: The line at the foot of a help card: a tooltip needs a pointer, the '?' opens by key and by touch.
    helpLine(panel) {
      const keys = (panel.dataset.names ?? "").split(" ").filter(Boolean);
      if (!keys.length) return;
      const line = panel.querySelector(".help-also") ?? Object.assign(document.createElement("p"), { className: "help-also muted" });
      line.textContent = `${keys.length > 1 ? keys.map(pair).join(". ") : also(keys)}.`;
      if (!line.isConnected) panel.append(line);
    },
    //: The switch, and what an imported settings file or another window's change comes in by.
    refresh() {
      const was = shown;
      shown = read();
      if (was === shown) return;
      appName.dress();
      //: The surfaces read ahead and not in the page yet, the rest of one being put in piece by piece included.
      for (const entry of SURFACES.values()) for (const part of [entry.frag, ...(entry.slice ?? []).map((one) => one.rest)]) if (part) appName.dress(part);
      document.querySelectorAll("[data-names]").forEach((panel) => panel.querySelector(".help-also") && appName.helpLine(panel));
      document.dispatchEvent(new CustomEvent("names-changed"));
    },
  });
  window.appName = appName;
})();
