// reply-kit.js, part 3: the calculator's panes (Work out, Equation, the keypad, the history and Units). Shares the ReplyKit object with reply-kit.js.
(() => {
  const Kit = window.ReplyKit;


  function replyCalcWorkPane(input, actions) {
    const pane = document.createElement("div");
    pane.className = "calc-pane";
    const box = document.createElement("input");
    box.type = "text";
    box.className = "calc-input";
    box.setAttribute("aria-label", "A sum, a percentage or a conversion");
    box.placeholder = "12 * (3 + 4), 15% of 80, 5 km to miles";
    box.autocomplete = "off";
    box.spellcheck = false;
    box.value = input;
    //: **Standard or Scientific** (INBOX 1579): two choices in view, remembered with the angle unit and the memory in this browser's prefs. Scientific adds the function keys and reads sums with trig, logs, powers, roots, a factorial, pi and e (`calcTex.sci`, no `eval`); anything it does not read as a sum (a percentage of, a conversion, a date) still goes to the app's own reader.
    const saved = prefs.json("calc-sci", {});
    const mode = { on: saved.on === true, angle: saved.angle === "rad" ? "rad" : "deg", memory: Number.isFinite(saved.memory) ? saved.memory : 0 };
    const keep = () => prefs.setJSON("calc-sci", mode);
    //: **One head row** (INBOX 1584): the kind at the start, the angle unit beside it in Scientific only, the memory's value at the end. The angle unit's words shorten to Deg and Rad below 26rem (a third element of a choice) so the row stays one row at 390.
    const head = document.createElement("div");
    head.className = "calc-head";
    const kind = Kit.replyCalc.seg("Calculator kind", [["standard", "Standard"], ["scientific", "Scientific"]], mode.on ? "scientific" : "standard", (value) => setMode(value === "scientific"));
    const angle = Kit.replyCalc.seg("Angle unit", [["deg", "Degrees", "Deg"], ["rad", "Radians", "Rad"]], mode.angle, (value) => {
      mode.angle = value;
      keep();
      angle.sync(value);
      rerun();
    });
    const memory = document.createElement("span");
    memory.className = "muted calc-memory";
    memory.setAttribute("role", "status");
    head.append(kind.seg, angle.seg, memory);
    //: **The sum as typeset maths, as it is typed** (INBOX 1579): × ÷ − and raised powers drawn by the document renderer, under the field. The field keeps the raw text, which is what is edited and read aloud, so this is hidden from a screen reader.
    const typeset = document.createElement("div");
    typeset.className = "calc-typeset";
    typeset.setAttribute("aria-hidden", "true");
    const paint = () => {
      const tex = Kit.calcTex.live(box.value);
      let drawn = null;
      //: `docMathRender` is in this bundle (documents-math.js, listed before this file), never a guard.
      if (tex) {
        try {
          drawn = docMathRender(tex, false);
        } catch {
          drawn = null;
        }
      }
      typeset.replaceChildren(...(drawn ? [drawn] : []));
    };
    box.addEventListener("input", paint);
    paint();
    const out = Kit.replyCalcResult();
    //: Restoring puts the sum back in the box (a preview, not a keep), in the kind it was worked out in; Copy writes the figure.
    const history = replyCalcHistory("work", {
      label: (row) => `${row.input} = ${Kit.calcFigure(row.answer, false)}`,
      copy: (row) => Kit.calcFigure(row.answer, true),
      restore: (row) => {
        if (row.sci && !mode.on) setMode(true);
        box.value = row.input;
        box.dispatchEvent(new Event("input"));
        box.focus();
      },
    });
    let timer = 0;
    let asked = 0;
    //: The result on show, for the action row.
    let last = null;
    //: A sum read by the scientific reader, in the server's shape (`answer` "sin(30) is 0.5."); null when the text is not a sum at all, which the app's reader then takes.
    const sciRead = (text) => {
      try {
        const got = Kit.calcTex.sci.evaluate(text, { angle: mode.angle });
        return { answer: `${text.trim()} is ${Kit.calcTex.sci.format(got.value)}.`, read_as: got.angled ? `angles in ${mode.angle === "deg" ? "degrees" : "radians"}` : "" };
      } catch (error) {
        if (error.sci) return error.notMath ? null : { error: error.message };
        throw error;
      }
    };
    const rerun = () => {
      if (!box.value.trim()) return;
      clearTimeout(timer);
      run(false);
    };
    const showMemory = () => {
      memory.textContent = mode.on && mode.memory ? `Memory ${Kit.calcTex.sci.format(mode.memory)}` : "";
    };
    //: MC clears, MR types the stored number, M+ and M− add or take away the value of what is in the box.
    const onKey = (act) => {
      if (act === "mc") mode.memory = 0;
      else if (act === "mr") return String(mode.memory);
      else if (act === "m+" || act === "m-") {
        const got = sciRead(box.value);
        const value = got && !got.error ? Kit.calcTex.sci.evaluate(box.value, { angle: mode.angle }).value : null;
        if (value === null) {
          toast("Work out a sum first, then store it.", "info");
          return false;
        }
        mode.memory = Number((mode.memory + (act === "m+" ? value : -value)).toPrecision(12));
      } else return undefined;
      keep();
      showMemory();
      return false;
    };
    actions.provide("work", actions.result(() => last, { what: "the result", needs: "a result", first: "Work out a sum first." }));
    const run = async (final, fill) => {
      const mine = ++asked;
      clearTimeout(out._late);
      //: **No error while a sum is being typed** (INBOX 1579, "55*9+" showed "That is not a sum"): a sum that ends in a sign or an open bracket is unfinished, not wrong, so the preview waits for the next key; any other error waits for a pause (about 800 ms with the key delay), or Enter, which says the sum is unfinished.
      if (!final && Kit.calcTex.pending(box.value)) {
        Kit.replyCalcShow(out, null);
        last = null;
        return actions.sync();
      }
      try {
        const got = (mode.on && sciRead(box.value)) || (await Kit.replyCalcWork(box.value));
        if (mine !== asked) return;
        if (final && got?.error && Kit.calcTex.pending(box.value)) got.error = "That sum is not finished. Add what comes after the last sign.";
        if (!final && got?.error) {
          Kit.replyCalcShow(out, null);
          last = null;
          actions.sync();
          out._late = setTimeout(() => mine === asked && Kit.replyCalcShow(out, got, { final }), 550);
          return;
        }
        Kit.replyCalcShow(out, got, { final, now: final });
        last = got?.answer && !got.error ? { input: box.value.trim(), answer: got.answer } : null;
        actions.sync();
        if (final && last) history.record({ key: last.input, input: last.input, answer: last.answer, ...(mode.on ? { sci: true } : {}) });
        //: The = key leaves the figure in the box, a calculator's carry-on (L-general-436: it did nothing you could see); Enter keeps the sum.
        if (fill && last) box.value = replyCalcPlain(last.answer) ?? box.value;
      } catch (error) {
        if (mine !== asked) return;
        Kit.replyCalcShow(out, { error: error.message }, { final, now: final });
        last = null;
        actions.sync();
      }
    };
    box.addEventListener("input", () => {
      clearTimeout(timer);
      clearTimeout(out._late);
      timer = setTimeout(() => run(false), 250);
    });
    box.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") return;
      event.preventDefault();
      clearTimeout(timer);
      run(true);
    });
    const equals = () => (clearTimeout(timer), run(true, true));
    const keys = replyCalcKeypad(box, equals);
    const sciKeys = replyCalcKeypad(box, equals, { keys: Kit.replyCalc.sciKeys, names: Kit.replyCalc.sciNames, label: "Scientific keys", extra: "calc-keys-sci", onKey });
    const setMode = (on) => {
      mode.on = on;
      keep();
      sciKeys.classList.toggle("hidden", !on);
      //: Scientific lays the function keys beside the digits when the card is wide enough (reply-kit-lazy.css, `.is-sci`), so its card is no taller than Standard's.
      pane.classList.toggle("is-sci", on);
      angle.seg.classList.toggle("hidden", !on);
      kind.sync(on ? "scientific" : "standard");
      showMemory();
      box.placeholder = on ? "sin(30), 2 * pi, sqrt(16), 5!" : "12 * (3 + 4), 15% of 80, 5 km to miles";
      rerun();
    };
    setMode(mode.on);
    pane.append(box, typeset, head, out, sciKeys, keys, history.el);
    if (input) run(true);
    return pane;
  }

  //: **The Equation tab** (INBOX 1527): the pane the editor is built into the
  //: first time the tab opens (its library is the heavy part), with the value
  //: of an equation made of numbers under the field, worked out by the same
  //: reader as Work out. `mount()` builds it, or puts focus back in it.
  function replyCalcEquation(target, close, actions) {
    const pane = document.createElement("div");
    pane.className = "calc-pane calc-equation";
    const note = Kit.replyCalcResult();
    note.classList.add("hidden");
    let editor = null;
    let loading = null;
    let timer = 0;
    let asked = 0;
    //: The history (INBOX 1541): an equation is kept when it is copied or inserted, and a moment after the last change (not for the one the editor opened with).
    let history = null;
    let settle = 0;
    let changed = false;
    const keep = (auto = false) => {
      const row = editor?.entry();
      if (row) history?.record(row, auto);
    };
    //: The action row's Copy and Insert are the editor's own (it knows the display mode, the equation being edited and the box).
    actions.provide("equation", {
      what: "the equation",
      needs: "an equation",
      first: "Type an equation first.",
      copyTitle: "Copy the equation, between dollar signs",
      insertTitle: "Write the equation into the text (Ctrl+Enter)",
      ready: () => Boolean(editor?.ready()),
      label: () => editor?.label || "Insert",
      copy: () => (keep(), editor.copy()),
      insert: () => (keep(), editor.insert()),
    });
    const onTex = (tex) => {
      actions.sync();
      clearTimeout(settle);
      if (changed) settle = setTimeout(() => keep(true), 2500);
      changed = true;
      clearTimeout(timer);
      const sum = Kit.calcTex.toSum(tex);
      const mine = ++asked;
      if (!sum) return note.classList.add("hidden");
      timer = setTimeout(async () => {
        let got = null;
        try {
          got = await Kit.replyCalcWork(sum);
        } catch {
          got = null;
        }
        if (mine !== asked) return;
        if (!got?.answer || got.error) return note.classList.add("hidden");
        Kit.replyCalcShow(note, { answer: got.answer }, { final: true });
        note.querySelector(".calc-figure").textContent = `= ${Kit.calcFigure(got.answer, true)}`;
        note.classList.remove("hidden");
      }, 250);
    };
    const say = (words) => {
      const line = document.createElement("p");
      line.className = "muted calc-note";
      line.textContent = words;
      pane.replaceChildren(line);
    };
    const mount = ({ focus = true } = {}) => {
      if (editor) return focus ? editor.focus() : undefined;
      if (!loading) {
        say("Loading the equation editor.");
        loading = ensureModule("mathEditor")
          .then((ok) => {
            //: Its rows are drawn by the editor's own tile face, so this waits for the editor to be loaded.
            history = ok
              ? replyCalcHistory("equation", {
                  label: (row) => mathEditorTileFace({ sample: row.tex }),
                  copy: (row) => mathEditorOutput(row.tex, row.display),
                  restore: (row) => editor?.load(row),
                })
              : null;
            editor = ok && typeof mathEditorMount === "function" ? mathEditorMount({ host: pane, target, done: close, note, onTex, focus, log: history?.el }) : null;
            changed = false;
            if (!editor) throw new Error("not loaded");
          })
          .catch(() => {
            loading = null;
            say("The equation editor could not load. Open this tab again to retry.");
          });
      }
      return loading;
    };
    return { pane, mount };
  }

  //: An answer's figure when it is a bare number ("1,234.5" reads 1234.5), else null: a figure with a unit or a date stays out of the box.
  function replyCalcPlain(answer) {
    const figure = Kit.calcFigure(answer, true).replace(/,/g, "");
    return /^-?\d*\.?\d+(?:e[-+]?\d+)?$/i.test(figure) ? figure : null;
  }

  //: What a key does to the box: `clear` empties it, `back` deletes the selection or the character before the caret, `paren` is the one bracket key (a close after a number while one is open, else an open), anything else is typed at the caret.
  function replyCalcEdit(box, act) {
    const start = box.selectionStart ?? box.value.length;
    const end = box.selectionEnd ?? box.value.length;
    if (act === "clear") return void (box.value = "");
    if (act === "back") return void box.setRangeText("", start === end ? Math.max(0, start - 1) : start, end, "end");
    let text = act;
    if (act === "paren") {
      const before = box.value.slice(0, start);
      const open = (before.match(/\(/g) || []).length - (before.match(/\)/g) || []).length;
      text = open > 0 && /[\w.)%!]\s*$/.test(before) ? ")" : "(";
    }
    box.setRangeText(text, start, end, "end");
  }

  //: The keypad: one Tab stop (a roving `tabindex`), the arrows walk its four
  //: columns, Home and End its row; each key says what it does to a screen
  //: reader ("Times", not the icon's name).
  function replyCalcKeypad(box, equals, { keys: layout = Kit.REPLY_CALC_KEYS, names = Kit.REPLY_CALC_NAMES, label = "Keypad", extra = "", onKey = null } = {}) {
    const pad = document.createElement("div");
    pad.className = `key-grid calc-keys ${extra}`.trim();
    pad.setAttribute("role", "group");
    pad.setAttribute("aria-label", label);
    const keys = layout.map(([face, act], i) => {
      const key = document.createElement("button");
      key.type = "button";
      // A key of a `.key-grid`: the quiet inset fill, operators tinted, and `=` the grid's one filled key (the dialog's own is Insert, in the foot).
      key.className = `calc-key${/^[-+*/%]$/.test(act) ? " is-op" : ""}${act === "equals" ? " is-equals" : ""}`;
      setLabel(key, face);
      key.tabIndex = i === 0 ? 0 : -1;
      if (names[act]) key.setAttribute("aria-label", names[act]);
      key.addEventListener("click", () => {
        if (act === "equals") return equals();
        //: A key with its own work (the memory) answers `false` when it typed nothing, or the text to type instead.
        const handled = onKey ? onKey(act) : undefined;
        if (handled === false) return;
        const text = typeof handled === "string" ? handled : act;
        replyCalcEdit(box, text);
        box.dispatchEvent(new Event("input"));
      });
      pad.appendChild(key);
      return key;
    });
    pad.addEventListener("keydown", (event) => {
      const at = keys.indexOf(document.activeElement);
      if (at < 0) return;
      const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 4, ArrowUp: -4 }[event.key];
      let next = step === undefined ? -1 : at + step;
      if (event.key === "Home") next = at - (at % 4);
      if (event.key === "End") next = at - (at % 4) + 3;
      if (next < 0 || next >= keys.length) return;
      event.preventDefault();
      keys[at].tabIndex = -1;
      keys[next].tabIndex = 0;
      keys[next].focus();
    });
    return pad;
  }

  //: **A tab's history** (INBOX 1541, the owner: "calculation, conversion and equation history ... an easy way to copy the answers ... if the user clicks on a history thing, they will be reentered in the fields ... clear or edit the history"). A bar under the pane, "History" with its count and Clear, closed until opened (kept per browser) so the keypad keeps its room; the rows newest first, each a button that puts it back in the fields (`restore`), then Copy (`copy` says what), Edit (the same, and the next keep replaces that row instead of adding one) and Remove. Clear and Remove can be undone from the toast. `record(row, auto)` adds a row; `auto` is a row kept after a pause (Units, the Equation), which replaces the last one made within eight seconds so typing does not fill the list.
  function replyCalcHistory(tab, { label, copy, restore }) {
    let list = Kit.replyCalc.load(tab);
    let replacing = "";
    let editing = false;
    let lastKey = "";
    let lastAt = 0;
    let open = prefs.bool("calc-history-open", false);
    const el = document.createElement("div");
    el.className = "calc-log";
    const bar = document.createElement("div");
    bar.className = "calc-log-bar";
    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "ghost small disclosure-row calc-log-toggle";
    const count = document.createElement("span");
    count.className = "calc-log-count";
    const note = document.createElement("span");
    note.className = "muted calc-log-note";
    const clear = smallButton("Clear", "Clear the history", () => {
      const before = list;
      set([]);
      toastAction("History cleared.", "Undo", () => set(before), { ms: 10000, record: false });
    });
    clear.classList.add("quiet");
    const rows = document.createElement("ul");
    rows.className = "calc-history";
    rows.id = `calc-history-${tab}-${Kit.replyCalc.opened}`;
    rows.setAttribute("aria-label", "Earlier answers");
    toggle.setAttribute("aria-controls", rows.id);
    //: The one disclosure row (DESIGN.md): the caret first, History, its count as a muted badge, and Clear at the end of the same line as the quiet text action.
    const caret = document.createElement("i");
    caret.className = "ph ph-caret-down contents-caret";
    caret.setAttribute("aria-hidden", "true");
    toggle.append(caret, "History", count);
    bar.append(toggle, clear);
    el.append(bar, note, rows);
    const set = (next) => {
      list = next;
      if (!list.some((row) => row.key === replacing)) {
        replacing = "";
        editing = false;
      }
      Kit.replyCalc.save(tab, list);
      draw();
    };
    const row = (item) => {
      const li = document.createElement("li");
      li.classList.toggle("is-editing", editing && item.key === replacing);
      const again = document.createElement("button");
      again.type = "button";
      again.className = "ghost quiet small calc-again";
      again.replaceChildren(label(item));
      again.title = "Put this back in the fields";
      again.addEventListener("click", () => restore(item));
      const text = () => copy(item);
      const out = smallButton("ph:copy", "Copy this answer", () => navigator.clipboard?.writeText(text()).then(() => toast(voiceLine("done", "Copied")), () => toast(voiceLine("failed", "copy it"), "info")));
      const edit = smallButton("ph:pencil-simple", "Edit this one", () => {
        replacing = item.key;
        editing = true;
        restore(item);
        draw();
      });
      const drop = smallButton("ph:x", "Remove from the history", () => {
        const before = list;
        set(Kit.calcTex.log.remove(list, item.key));
        toastAction("Removed from the history.", "Undo", () => set(before), { ms: 10000, record: false });
      });
      li.append(again, out, edit, drop);
      return li;
    };
    function draw() {
      el.classList.toggle("hidden", !list.length);
      count.textContent = String(list.length);
      toggle.setAttribute("aria-expanded", String(open));
      rows.hidden = !open;
      clear.hidden = !open;
      note.textContent = editing && open ? "Editing a saved row: keeping a result replaces it." : "";
      rows.replaceChildren(...(open ? list.map(row) : []));
    }
    toggle.addEventListener("click", () => {
      open = !open;
      prefs.set("calc-history-open", open ? "1" : "0");
      draw();
      //: One setting for the dialog: the other tabs' bars follow (each one's click lands here once, and stops when it matches).
      for (const other of el.closest(".calc-card")?.querySelectorAll(".calc-log-toggle") || []) {
        if (other !== toggle && other.getAttribute("aria-expanded") !== String(open)) other.click();
      }
    });
    draw();
    return {
      el,
      record(item, auto = false) {
        const now = Date.now();
        //: A row kept after a pause replaces the last one made so, within eight seconds, and a row being edited is replaced where it stands.
        const prior = auto && lastKey && now - lastAt < 8000 ? lastKey : "";
        list = Kit.calcTex.log.add(list, item, replacing || prior);
        if (editing && auto) replacing = item.key;
        else {
          replacing = "";
          editing = false;
        }
        lastKey = auto ? item.key : "";
        lastAt = now;
        Kit.replyCalc.save(tab, list);
        draw();
      },
    };
  }

  function replyCalcConvertPane(actions) {
    const pane = document.createElement("div");
    pane.className = "calc-pane calc-convert";
    const amount = document.createElement("input");
    amount.type = "number";
    amount.step = "any";
    amount.value = "1";
    amount.className = "calc-amount";
    amount.setAttribute("aria-label", "Amount");
    const kind = document.createElement("select");
    kind.className = "small-select calc-kind";
    kind.setAttribute("aria-label", "What to convert");
    const from = document.createElement("select");
    from.className = "small-select calc-from";
    from.setAttribute("aria-label", "From");
    const to = document.createElement("select");
    to.className = "small-select calc-to";
    to.setAttribute("aria-label", "To");
    const swap = document.createElement("button");
    swap.type = "button";
    swap.className = "ghost small icon-only calc-swap";
    setLabel(swap, "ph:arrows-left-right");
    swap.setAttribute("aria-label", "Swap the two units");
    swap.title = "Swap";
    const out = Kit.replyCalcResult();
    const note = document.createElement("p");
    note.className = "muted calc-note";
    const fill = (select, names, pick) => {
      select.replaceChildren(...names.map((name) => new Option(name, name)));
      select.value = names.includes(pick) ? pick : names[0];
    };
    //: The conversion on show, for the action row (the same shape as Sum's).
    let last = null;
    actions.provide("convert", actions.result(() => last, { what: "the result", needs: "a result", first: "Pick an amount and two units first." }));
    //: Kept a moment after the last change (the conversion runs on every key); a row puts the kind, the amount and both units back.
    let seen = 0;
    let settle = 0;
    //: Nothing is kept for the conversion the pane opens with: only after a press or a change in it.
    let touched = false;
    for (const type of ["input", "change", "click"]) pane.addEventListener(type, () => (touched = true), true);
    const history = replyCalcHistory("convert", {
      label: (row) => `${row.input} = ${Kit.calcFigure(row.answer, false)}`,
      copy: (row) => Kit.calcFigure(row.answer, true),
      restore: (row) => {
        if (!Kit.replyCalc.units?.[row.kind]) return;
        kind.value = row.kind;
        fillKind();
        [from.value, to.value, amount.value] = [row.from, row.to, row.amount];
        run();
      },
    });
    const run = async () => {
      const mine = ++seen;
      clearTimeout(settle);
      last = null;
      if (!from.value || !to.value || amount.value === "") {
        Kit.replyCalcShow(out, null);
        return actions.sync();
      }
      const asked = `${amount.value} ${from.value} to ${to.value}`;
      try {
        const got = await Kit.replyCalcWork(asked);
        if (mine !== seen) return;
        Kit.replyCalcShow(out, got, { final: true });
        last = got?.answer && !got.error ? { input: asked, answer: got.answer } : null;
        if (last && touched) {
          const row = { key: asked, input: asked, answer: got.answer, kind: kind.value, amount: amount.value, from: from.value, to: to.value };
          settle = setTimeout(() => history.record(row, true), 1500);
        }
      } catch (error) {
        if (mine !== seen) return;
        Kit.replyCalcShow(out, { error: error.message }, { final: true });
      }
      actions.sync();
    };
    const fillKind = () => {
      //: A time zone takes a time of day, not a number; the type follows the kind and the figure starts at a morning.
      const zone = kind.value === "timezone";
      if (zone !== (amount.type === "time")) {
        amount.type = zone ? "time" : "number";
        amount.value = zone ? "09:00" : "1";
        amount.setAttribute("aria-label", zone ? "Time of day" : "Amount");
      }
      const names = Kit.replyCalc.units?.[kind.value] || [];
      const [one, two] = Kit.REPLY_CALC_PAIRS[kind.value] || [];
      fill(from, names, one);
      fill(to, names, two || names[1]);
      const dated = new Date(`${Kit.replyCalc.units?.rates_date}T12:00`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
      note.textContent = kind.value === "currency" ? `Rates from ${dated}, set by hand: not today's rate.` : zone ? "Today's date, read from this computer's clock." : "";
    };
    const pickKind = () => {
      fillKind();
      run();
    };
    kind.addEventListener("change", pickKind);
    for (const box of [amount, from, to]) box.addEventListener("input", run);
    swap.addEventListener("click", () => {
      [from.value, to.value] = [to.value, from.value];
      run();
    });
    const row = document.createElement("div");
    row.className = "calc-convert-row";
    row.append(amount, from, swap, to);
    pane.append(kind, row, out, note, history.el);
    (Kit.replyCalc.units ? Promise.resolve(Kit.replyCalc.units) : apiJson("/utilities/units"))
      .then((units) => {
        Kit.replyCalc.units = units;
        const kinds = Object.keys(units).filter((key) => Array.isArray(units[key]));
        kind.replaceChildren(...kinds.map((key) => new Option(key === "timezone" ? "Time zone" : key[0].toUpperCase() + key.slice(1), key)));
        kind.value = kinds.includes("length") ? "length" : kinds[0];
        pickKind();
      })
      .catch((error) => Kit.replyCalcShow(out, { error: error.message }, { final: true }));
    return pane;
  }
  Object.assign(Kit, { replyCalcConvertPane, replyCalcEquation, replyCalcWorkPane });
})();
