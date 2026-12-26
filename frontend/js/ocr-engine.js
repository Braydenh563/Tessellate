// The local readers' one control (INBOX 443 (3), the owner: "using
// tesseract and how it operates in the ocr workspace is still annoying to use
// and manage").
//
// Measured before this existed: the engine's state was a tooltip on a disabled
// dropdown option, "Install the OCR extra in Settings, Optional extras" (a
// section that is named Packages now), with no install button in the
// workspace, no language choice anywhere, and a Packages row that showed a
// green tick for the Python half alone. This draws one status line, from the
// one status the server computes (`GET /ocr-readers` → `engine`, see
// core/ocr.py's `engine_status`), in the two places a person looks:
//
//  * the OCR workspace (`#ocr-engine`, mounted by library.js): can it read,
//    which language, and when it cannot, one Install button that follows the
//    install to the end;
//  * Tesseract's Packages row (settings-packages.js `renderExtras`): which engine
//    reads new pictures and Tesseract's language only, because that row already owns Install,
//    Reinstall, Remove and the progress bar, and a second set would be the
//    duplicate this was told not to build.
//
// A lazy piece (lazy-entries.js `LAZY_MODULES.ocrEngine`, entry point `ocrEngineMount`):
// the boot scripts only carry the stand-in.

(() => {
  const ocrEngineHosts = new Set();
  let ocrEngineLatest = null;
  let ocrEngineTimer = null;
  //: One install at a time, process-wide, like the server's: `running` follows
  //: `GET /extras`, `failed` is the sentence to show until the next try.
  //: `extra` is which one: "rapidocr", or "ocr" (Tesseract, started in Packages).
  const ocrEngineInstall = { running: false, step: "", failed: "", extra: "rapidocr" };
  const OCR_ENGINE_EXTRAS = {
    ocr: { name: "Tesseract" },
    rapidocr: { name: "RapidOCR" },
  };
  //: The size is the Packages row's own, through the status (`rapidocr_size`), never typed here.
  const ocrEngineAsk = (engine) =>
    `Install RapidOCR?\n\nIt is downloaded from PyPI (${engine?.rapidocr_size || "size not known"}), with no other program to install. It reads ${engine?.rapidocr_reads || "print and neat handwriting"} in pictures on this computer, and nothing is sent anywhere. No restart is needed.`;

  //: Mount the status line into `host` and keep it current. `readers` is the
  //: `/ocr-readers` answer when the caller already has it (the workspace asked
  //: just before); without it this asks. `settings` draws the Packages row's
  //: smaller version. `onChange` runs after something here changed the engine
  //: (an install finished, a language was chosen).
  async function ocrEngineMount(host, { readers = null, settings = false, popover = false, onChange = null, onPaint = null, onLeave = null } = {}) {
    if (!host) return null;
    host._ocrEngine = { settings, popover, onChange, onPaint, onLeave };
    host.classList.add("ocr-engine");
    ocrEngineHosts.add(host);
    if (readers && readers.engine) {
      ocrEngineLatest = readers;
    } else {
      ocrEngineLatest = await apiJson("/ocr-readers", { silent: true }).catch(() => ocrEngineLatest);
      //: The last answer, with the server still looking: painted now, and again when it has looked.
      if (ocrEngineLatest?.checking) {
        apiJson("/ocr-readers?settled=1", { silent: true }).then((now) => ((ocrEngineLatest = now), ocrEnginePaintAll())).catch(() => {});
      }
    }
    ocrEnginePaintAll();
    //: An install started in Settings, or before this window was opened, is
    //: still running: pick it up rather than offering a second Install button.
    if (!settings && !ocrEngineInstall.running) {
      const body = await apiJson("/extras?sizes=false", { silent: true }).catch(() => null);
      if (body && body.running && OCR_ENGINE_EXTRAS[body.installing]) {
        ocrEngineInstall.extra = body.installing;
        ocrEngineInstall.running = true;
        ocrEngineInstall.failed = "";
        ocrEngineFollow();
      }
    }
    return ocrEngineLatest;
  }

  function ocrEnginePaintAll() {
    for (const host of [...ocrEngineHosts]) {
      if (!host.isConnected) {
        ocrEngineHosts.delete(host);
        continue;
      }
      ocrEnginePaint(host);
      host._ocrEngine?.onPaint?.({ installing: ocrEngineInstall.running });
    }
  }

  function ocrEngineLanguageName(engine) {
    const code = engine?.language || "";
    if (!code) return "";
    const known = (engine.languages || []).find((l) => l.code === code);
    return known ? known.name : code;
  }

  function ocrEnginePaint(host) {
    const readers = ocrEngineLatest;
    const engine = readers?.engine;
    const opts = host._ocrEngine || {};
    //: While an install runs the line is kept and only its step text is swapped
    //: (INBOX 1776): rebuilding it every 1.2 s tick restarted the bar's
    //: animation and replaced the chip under the pointer. Measured, the host
    //: stayed 44px, but 16 of 16 ticks replaced the bar; now none do.
    const installingNow = ocrEngineInstall.running ? ocrEngineInstall.extra : "";
    const keptDetail = host.querySelector(".ocr-engine-detail");
    if (installingNow && host._ocrInstalling === installingNow && keptDetail) {
      keptDetail.textContent = ocrEngineInstall.step || "Starting…";
      return;
    }
    host._ocrInstalling = "";
    host.replaceChildren();
    if (!engine || !Object.keys(engine).length) {
      host.hidden = true;
      return;
    }
    //: The Packages row already says "Not installed" and offers Install; this
    //: adds only what it could not say, so a missing Tesseract paints nothing there.
    if (opts.settings && !engine.tesseract) {
      host.hidden = true;
      return;
    }
    host.hidden = false;
    const line = document.createElement("div");
    line.className = "ocr-engine-line";

    if (ocrEngineInstall.running) {
      const installing = `Installing ${OCR_ENGINE_EXTRAS[ocrEngineInstall.extra].name}`;
      line.appendChild(
        opts.popover
          ? ocrEngineStatusLine(installing, "is-busy")
          : chip(`ph:spin ${installing}`, "item-label ocr-engine-chip")
      );
      const step = document.createElement("span");
      step.className = "muted ocr-engine-detail";
      step.textContent = ocrEngineInstall.step || "Starting…";
      const bar = document.createElement("progress");
      bar.className = "task-progress ocr-engine-progress";
      line.append(step, bar);
      host.appendChild(line);
      host._ocrInstalling = ocrEngineInstall.extra;
      return;
    }

    if (engine.ready) {
      //: **In the workspace this is a popover now** (INBOX 717): the state is a
      //: dot on the reader button and a quiet line here, not a filled badge in a
      //: row of its own, and Manage is a row of the tool row's ⋯ menu.
      const version = engine.engine === "tesseract" && engine.version ? ` ${engine.version}` : "";
      const ready = `${engine.engine_name}${version} is ready`;
      if (opts.popover) line.appendChild(ocrEngineStatusLine(ready, "is-ok"));
      else if (!opts.settings) line.appendChild(chip(`ph:check-circle ${ready}`, "item-label is-ok ocr-engine-chip"));
      if (opts.settings && engine.rapidocr) line.appendChild(ocrEngineChoice(engine, opts));
      //: The language is Tesseract's; RapidOCR finds the language of a page itself.
      if (engine.tesseract) line.appendChild(ocrEngineLanguagePicker(engine, opts));
      host.appendChild(line);
      if (engine.tesseract && engine.language_note) {
        const note = document.createElement("p");
        note.className = "muted ocr-engine-note";
        note.textContent = engine.language_note;
        host.appendChild(note);
      }
      return;
    }

    //: Not ready: what is wrong, what still reads, and the one action. **RapidOCR alone is offered**
    //: (the owner, 2026-12-22, L-general-3390: no Tesseract to go and find); Tesseract's install is
    //: its Packages row's. Turned off or damaged, it is not a download, so the way is that row.
    const ai = readers.vision ? readers.vision_model : "";
    const install = engine.fix === "install";
    const words = ai ? engine.reason.replace(/\.$/, "") : "Nothing can read pages yet";
    line.appendChild(
      opts.popover ? ocrEngineStatusLine(words, "is-warn") : chip(`ph:warning ${words}`, "item-label is-warn ocr-engine-chip")
    );
    const detail = document.createElement("span");
    detail.className = "muted ocr-engine-detail";
    const size = engine.rapidocr_size ? ` (${engine.rapidocr_size}, no other program)` : "";
    const how = install ? `Install RapidOCR${size} to read on this computer` : `${engine.reason} Open its row in Packages`;
    detail.textContent = ai ? `${shortModelName(ai)} reads pages until then. ${how}.` : `${how}, or start an AI model in Settings.`;
    line.append(
      detail,
      install
        ? smallButton(
            ocrEngineInstall.failed ? "ph:arrow-clockwise Try again" : "ph:download-simple Install RapidOCR",
            "Install RapidOCR on this computer",
            () => ocrEngineStartInstall(),
            false
          )
        : smallButton("ph:package Open Packages", "Open RapidOCR in Packages", () => (host._ocrEngine?.onLeave?.(), revealFeature("extra-row", "rapidocr")), false)
    );
    host.appendChild(line);
    ocrEnginePaintFailure(host);
  }

  function ocrEnginePaintFailure(host) {
    if (!ocrEngineInstall.failed) return;
    const failed = document.createElement("p");
    failed.className = "ocr-engine-note is-error";
    failed.setAttribute("role", "alert");
    failed.textContent = `${ocrEngineInstall.failed} The install log is in Settings, Packages.`;
    host.appendChild(failed);
  }

  //: The popover's state, the reader button's dot repeated beside its words: a
  //: quiet line, the size of a status rather than of a control.
  function ocrEngineStatusLine(words, state) {
    const line = document.createElement("p");
    line.className = "ocr-engine-status";
    const dot = document.createElement("span");
    dot.className = `ocr-engine-dot ${state}`;
    dot.setAttribute("aria-hidden", "true");
    const text = document.createElement("span");
    text.textContent = words;
    line.append(dot, text);
    return line;
  }

  //: Which engine reads a picture by itself, shown only where both can (Tesseract's row in Packages).
  function ocrEngineChoice(engine, opts) {
    const wrap = document.createElement("label");
    wrap.className = "ocr-engine-lang-wrap";
    const label = document.createElement("span");
    label.className = "muted ocr-engine-lang-label";
    label.textContent = "New pictures are read with";
    const select = document.createElement("select");
    select.className = "ocr-engine-lang ocr-engine-choice";
    select.setAttribute("aria-label", "Reader for new pictures");
    for (const [value, name] of [["", OCR_ENGINE_EXTRAS.rapidocr.name], ["tesseract", OCR_ENGINE_EXTRAS.ocr.name]]) {
      select.append(Object.assign(document.createElement("option"), { value, textContent: name }));
    }
    select.value = engine.prefer === "tesseract" ? "tesseract" : "";
    const choose = async (value) => {
      const status = await apiJson("/ocr/engine", { method: "POST", body: JSON.stringify({ engine: value }) });
      if (ocrEngineLatest) ocrEngineLatest.engine = status;
      opts.onChange?.(status);
      ocrEnginePaintAll();
      return status;
    };
    const before = select.value;
    select.addEventListener("change", async () => {
      const after = select.value;
      select.disabled = true;
      try {
        const status = await choose(after);
        offerUndo("Reader for new pictures", `${status.engine_name} reads new pictures from now on.`, () => choose(before), () => choose(after));
      } catch (error) {
        toast(error.message || "That reader could not be chosen.", true);
        ocrEnginePaintAll();
      }
    });
    wrap.append(label, select);
    return wrap;
  }

  function ocrEngineLanguagePicker(engine, opts) {
    const wrap = document.createElement("label");
    //: In the popover the label stands over its select, the dock menu's own
    //: section recipe: "Reads in [Default]" side by side sat its words off the
    //: select's centre line (INBOX 717's screenshot).
    wrap.className = opts.popover ? "ocr-engine-lang-wrap is-stacked" : "ocr-engine-lang-wrap";
    const label = document.createElement("span");
    label.className = opts.popover ? "dock-menu-label ocr-engine-lang-label" : "muted ocr-engine-lang-label";
    label.textContent = "Tesseract reads in";
    const select = document.createElement("select");
    select.className = "ocr-engine-lang";
    select.setAttribute("aria-label", "Language Tesseract reads in");
    select.title =
      "Tesseract's reading language";
    const options = [{ code: "", name: "Default" }, ...(engine.languages || [])];
    //: A saved combination such as "eng+deu" is not one pack, so it has no row
    //: of its own in the list; show it rather than silently showing "Default".
    if (engine.language && !options.some((o) => o.code === engine.language)) {
      options.push({ code: engine.language, name: engine.language });
    }
    for (const option of options) {
      const row = document.createElement("option");
      row.value = option.code;
      row.textContent = option.name;
      select.appendChild(row);
    }
    select.value = engine.language || "";
    select.addEventListener("change", async () => {
      select.disabled = true;
      try {
        const status = await apiJson("/ocr/language", {
          method: "POST",
          body: JSON.stringify({ language: select.value }),
        });
        if (ocrEngineLatest) ocrEngineLatest.engine = status;
        const name = ocrEngineLanguageName(status);
        toast(
          name
            ? `Tesseract reads in ${name} from now on. Read a page again to use it.`
            : "Tesseract is back to its default language. Read a page again to use it."
        );
        opts.onChange?.(status);
      } catch (error) {
        toast(error.message || "That language could not be set.", true);
      }
      ocrEnginePaintAll();
    });
    wrap.append(label, select);
    return wrap;
  }

  async function ocrEngineStartInstall(extra = "rapidocr") {
    const ok = await confirmDialog(ocrEngineAsk(ocrEngineLatest?.engine));
    if (!ok) return;
    ocrEngineInstall.failed = "";
    ocrEngineInstall.extra = extra;
    const result = await apiJson(`/extras/${extra}/install`, { method: "POST" }).catch((error) => ({
      started: false,
      message: error.message,
    }));
    if (!result.started) {
      ocrEngineInstall.failed = result.message || "The install could not start.";
      ocrEnginePaintAll();
      return;
    }
    ocrEngineInstall.running = true;
    ocrEngineInstall.step = "Starting…";
    ocrEnginePaintAll();
    ocrEngineFollow();
  }

  //: Follow the install to its end, from `GET /extras` (the one source the
  //: Packages panel reads too), then ask the engine again: the server's own
  //: answer, never the installer's exit code, decides whether it worked.
  async function ocrEngineFollow() {
    clearTimeout(ocrEngineTimer);
    const body = await apiJson("/extras?sizes=false", { silent: true }).catch(() => null);
    if (body && body.running && body.installing === ocrEngineInstall.extra) {
      ocrEngineInstall.step = body.step || "Installing…";
      ocrEnginePaintAll();
      ocrEngineTimer = setTimeout(ocrEngineFollow, 1200);
      return;
    }
    ocrEngineInstall.running = false;
    ocrEngineLatest = await apiJson("/ocr-readers?settled=1", { silent: true }).catch(() => ocrEngineLatest);
    const rapid = ocrEngineInstall.extra === "rapidocr";
    if (ocrEngineLatest?.engine?.[rapid ? "rapidocr" : "tesseract"]) {
      ocrEngineInstall.failed = "";
      toast(`${OCR_ENGINE_EXTRAS[ocrEngineInstall.extra].name} is ready.`);
    } else {
      ocrEngineInstall.failed = (body?.step || ocrEngineLatest?.engine?.reason || "The install did not finish.").trim();
    }
    ocrEnginePaintAll();
    for (const host of ocrEngineHosts) host._ocrEngine?.onChange?.(ocrEngineLatest?.engine);
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { ocrEngineMount });
})();
