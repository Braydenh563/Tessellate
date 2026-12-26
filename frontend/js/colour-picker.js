// colour-picker.js: the one way to choose a colour (L-ui-modernisation-8501), a lazy bundle (`colourPicker`,
// lazy-entries.js) with one global, `ColourPicker`. Every `input[type="color"]` opens it from the one delegated
// listener at boot, the field staying the value holder; the board and the sketch pad pass their own rows as `extras`.
//
// Top to bottom: what is being set; `extras.top`; the app's swatches; the last eight colours used anywhere;
// `extras.palettes`; a saturation and brightness area with a hue slider, hex and R G B; the screen's eyedropper and
// `extras.tools`; `extras.bottom`; and, only while the colour would not read, one line saying so with a shade that does.

(() => {
  "use strict";
  //: The twelve category hues (each reads on both themes) with ink, two greys and white, as two rows of eight.
  const SWATCHES = {
    ink: "#1f2430", grey: "#8a8f98", silver: "#d0d4dc", white: "#ffffff",
    red: "#da5252", orange: "#ba6d36", amber: "#9e7c17", lime: "#6d8a14",
    green: "#15952b", teal: "#159172", cyan: "#178ca3", blue: "#387fe3",
    indigo: "#6a74ea", violet: "#9b63e9", magenta: "#d332e2", pink: "#ce5591",
  };
  const RECENT_KEY = "colour-recent";
  const RECENT_MAX = 8;
  //: A card in each theme (`--card` over `--page`) and the ink written on each: what `judge` is measured against.
  const CARD = { light: "#ffffff", dark: "#1d212e" };
  const INK = { light: "#1f2430", dark: "#e7e9ee" };

  // --- The arithmetic (node runs it: tests/test_colour_picker_8501.py) -----------------------

  const hex2 = (r, g, b) => `#${[r, g, b].map((n) => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, "0")).join("")}`;

  //: Any CSS colour as `#rrggbb`, or null: the canvas reads it the way the browser paints it, names included.
  function hexOf(colour) {
    const text = String(colour || "").trim().toLowerCase();
    if (hexRgb.six(text)) return text;
    if (/^#[0-9a-f]{3}$/.test(text)) return `#${[...text.slice(1)].map((c) => c + c).join("")}`;
    if (!text || text === "transparent" || text === "none") return null;
    const m = /^rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)(?:[\s,/]+([\d.]+%?))?\s*\)$/.exec(text);
    if (m) return m[4] !== undefined && parseFloat(m[4]) === 0 ? null : hex2(Number(m[1]), Number(m[2]), Number(m[3]));
    const ctx = (hexOf.ctx ||= document.createElement("canvas").getContext("2d"));
    ctx.fillStyle = "#000001";
    ctx.fillStyle = text;
    return ctx.fillStyle === "#000001" ? null : hexOf(ctx.fillStyle);
  }

  //: What a person may paste, as `{hex, alpha}` (alpha null when the text carries none) or null: #rgb, #rgba,
  //: #rrggbb, #rrggbbaa (the # optional), rgb()/rgba() and hsl()/hsla() in the comma or the space form, three bare
  //: numbers, and any name the browser knows.
  function parse(text) {
    const t = String(text || "").trim().toLowerCase();
    if (!t) return null;
    const two = (n) => Math.round(n * 100) / 100;
    const hexForm = /^#?([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/.exec(t);
    if (hexForm) {
      const h = hexForm[1].length <= 4 ? [...hexForm[1]].map((c) => c + c).join("") : hexForm[1];
      return { hex: `#${h.slice(0, 6)}`, alpha: h.length === 8 ? two(parseInt(h.slice(6), 16) / 255) : null };
    }
    const call = /^(rgba?|hsla?)\(\s*([^)]*?)\s*\)$/.exec(t);
    const bare = /^\d+(?:\.\d+)?[\s,]+\d+(?:\.\d+)?[\s,]+\d+(?:\.\d+)?$/.test(t);
    if (call || bare) {
      const parts = (call ? call[2] : t).split(/[\s,/]+/).filter(Boolean);
      const num = (p, scale) => (p.endsWith("%") ? (parseFloat(p) / 100) * scale : parseFloat(p));
      if (parts.length < 3 || parts.length > 4 || parts.slice(0, 3).some((p) => !Number.isFinite(parseFloat(p)))) return null;
      let alpha = null;
      if (parts[3] !== undefined) {
        alpha = num(parts[3], 1);
        if (!Number.isFinite(alpha)) return null;
        alpha = two(Math.max(0, Math.min(1, alpha)));
      }
      if (call && call[1].startsWith("hsl")) {
        const h = (((parseFloat(parts[0]) % 360) + 360) % 360) / 60;
        const s = Math.max(0, Math.min(1, num(parts[1], 1)));
        const l = Math.max(0, Math.min(1, num(parts[2], 1)));
        const c = (1 - Math.abs(2 * l - 1)) * s;
        const x = c * (1 - Math.abs((h % 2) - 1));
        const [r, g, b] = [[c, x, 0], [x, c, 0], [0, c, x], [0, x, c], [x, 0, c], [c, 0, x]][Math.min(5, Math.floor(h))];
        const m = l - c / 2;
        return { hex: hex2((r + m) * 255, (g + m) * 255, (b + m) * 255), alpha };
      }
      return { hex: hex2(num(parts[0], 255), num(parts[1], 255), num(parts[2], 255)), alpha };
    }
    const named = hexOf(t);
    return named ? { hex: named, alpha: null } : null;
  }

  function toHsv(colour) {
    const [r, g, b] = colour.slice(1).match(/../g).map((p) => parseInt(p, 16) / 255);
    const max = Math.max(r, g, b);
    const span = max - Math.min(r, g, b);
    let hue = 0;
    if (span) hue = max === r ? ((g - b) / span + 6) % 6 : max === g ? (b - r) / span + 2 : (r - g) / span + 4;
    return { h: hue * 60, s: max ? span / max : 0, v: max };
  }

  function fromHsv({ h, s, v }) {
    const at = (n) => {
      const k = (n + h / 60) % 6;
      return 255 * (v - v * s * Math.max(0, Math.min(k, 4 - k, 1)));
    };
    return hex2(at(5), at(3), at(1));
  }

  //: **Would it read** (`judge: {kind, mode, on}`): `kind` "words" wants 4.5:1 and "mark" 3:1; `mode` "both" checks
  //: light and dark, else the one showing; `on` is the ground, one hex or one a mode (a card by default, or the ink
  //: written on it for `kind: "page"`, which is read as words). Returns null when it reads, else the failing modes,
  //: the worst ratio and the nearest shade that reads everywhere asked (or in the failing mode shown, when no one
  //: shade can read in both).
  function judged(colour, judge, showing = document.documentElement.dataset.mode === "dark" ? "dark" : "light") {
    const min = judge.kind === "mark" ? 3 : 4.5;
    const modes = judge.mode === "both" ? ["light", "dark"] : [showing];
    const ground = (m) => (typeof judge.on === "string" ? judge.on : judge.on?.[m]) || (judge.kind === "page" ? INK[m] : CARD[m]);
    const failing = modes.filter((m) => hexRatio(colour, ground(m)) < min);
    if (!failing.length) return null;
    const passes = (hex, list) => list.every((m) => hexRatio(hex, ground(m)) >= min);
    let shade = readableTone(colour, modes.map(ground), min);
    if (!passes(shade, modes)) shade = failing.includes(showing) ? readableTone(colour, [ground(showing)], min) : null;
    if (shade && !passes(shade, [showing])) shade = null;
    return { modes: failing, min, ratio: Math.min(...failing.map((m) => hexRatio(colour, ground(m)))), shade };
  }

  // --- Recent, shared by the whole app -------------------------------------------------------

  function recent() {
    try {
      const list = prefs.json(RECENT_KEY, null) || prefs.json("wb-recent-colours", []);
      return Array.isArray(list) ? list.filter(hexRgb.six).slice(0, RECENT_MAX) : [];
    } catch {
      return [];
    }
  }

  function remember(colour) {
    const hex = hexOf(colour);
    if (!hex) return;
    try {
      prefs.set(RECENT_KEY, JSON.stringify([hex, ...recent().filter((c) => c !== hex)].slice(0, RECENT_MAX)));
      prefs.remove("wb-recent-colours");
    } catch {
      /* a private window: the row starts empty next time */
    }
  }

  // --- The popover ---------------------------------------------------------------------------

  const el = (tag, className, words) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (words) node.textContent = words;
    return node;
  };

  function button(icon, words, title, run) {
    const node = el("button", "ghost small");
    node.type = "button";
    node.title = title;
    const glyph = el("i", `ph ph-${icon} ph-lead`);
    glyph.setAttribute("aria-hidden", "true");
    node.append(glyph, el("span", "", words));
    node.addEventListener("click", run);
    return node;
  }

  //: The popover standing open, or null: one at a time, however many fields there are.
  let session = null;

  const onPhone = () => matchMedia("(max-width: 599.98px)").matches;

  //: **A phone's sheet is a step Back can take.** Opening it pushes a history entry (the router's state kept), so Back
  //: closes the picker alone, not Settings or the sheet under it; closing it any other way steps back off. The router
  //: asks here first (router-overlays.js) and does nothing with a step this answers true to.
  let swallowPop = false;
  function tookBack() {
    const ours = swallowPop || Boolean(session?.entry);
    swallowPop = false;
    if (session) session.entry = false;
    return ours;
  }

  //: A tap above the sheet lands on its backdrop, whose events are the popover's own: it closes the picker alone.
  function onOutside(e) {
    if (e.target !== e.currentTarget) return;
    const r = e.currentTarget.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) closeActionMenus();
  }

  //: Tab goes round inside: the page under an open picker is not somewhere to walk to.
  function onTab(e) {
    e.stopPropagation();
    const stops = [...session.menu.querySelectorAll('button, input, select, a[href], [tabindex="0"]')]
      .filter((n) => n.tabIndex >= 0 && !n.disabled && n.checkVisibility({ visibilityProperty: true }));
    if (document.activeElement !== (e.shiftKey ? stops[0] : stops.at(-1))) return;
    e.preventDefault();
    (e.shiftKey ? stops.at(-1) : stops[0]).focus();
  }

  //: The foot: the line about reading, and on a phone (the stylesheet hides them elsewhere) Cancel and Done.
  function footOf(warn, named) {
    const foot = el("div", "colour-foot");
    const ends = el("div", "colour-ends");
    const end = (words, className, run) => {
      const b = el("button", className, words);
      b.type = "button";
      b.addEventListener("click", run);
      ends.append(b);
    };
    end("Cancel", "ghost small colour-cancel", () => {
      session?.revert();
      closeActionMenus();
    });
    //: Named swatches alone choose on the press: there is nothing left for Done to keep.
    if (!named) end("Done", "small colour-done", () => closeActionMenus());
    foot.append(...[warn, ends].filter(Boolean));
    return foot;
  }

  //: On a phone the sheet leaves what is being coloured in view where the page can scroll to it.
  function clearOf(menu, opener) {
    if (!opener) return;
    const room = menu.getBoundingClientRect().top - 8;
    const under = opener.getBoundingClientRect().bottom - room;
    if (under <= 0) return;
    for (let box = opener.parentElement; box; box = box.parentElement) {
      if (box.scrollHeight <= box.clientHeight || !/auto|scroll/.test(getComputedStyle(box).overflowY)) continue;
      box.scrollTop += under;
      return;
    }
  }

  function shell(id) {
    let menu = document.getElementById(id);
    if (menu) return menu;
    menu = el("div", "action-menu colour-picker hidden");
    menu.id = id;
    menu.setAttribute("role", "dialog");
    //: In the top layer, so it stands over a modal sheet and no ancestor's transform or clip can move it.
    menu.popover = "manual";
    menu.addEventListener("keydown", onKey);
    menu.addEventListener("click", onOutside);
    //: Hidden by anything (a pick, outside, Escape, another menu): settle and put it away.
    new MutationObserver(() => {
      if (menu.classList.contains("hidden")) end(menu);
    }).observe(menu, { attributes: true, attributeFilter: ["class"] });
    return menu;
  }

  function onKey(e) {
    if (!session) return;
    if (e.key === "Tab") return onTab(e);
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      if (session.opts.onEscape?.()) return;
      session.revert();
      closeActionMenus();
    } else if (e.key === "Enter" && e.target.matches?.(".colour-area, .colour-hue")) {
      e.preventDefault();
      closeActionMenus();
    }
  }

  function end(menu) {
    if (!session || session.menu !== menu) return;
    const was = session;
    session = null;
    was.settle();
    if (menu.matches(":popover-open")) menu.hidePopover();
    if (was.entry) {
      swallowPop = true;
      history.back();
    }
    was.opener?.classList.remove("colour-open");
    if (was.opener && was.opener.type === "color") was.opener.removeAttribute("aria-expanded");
    was.opts.onClose?.();
  }

  function place() {
    if (!session) return;
    const { menu, opener, keepAt } = session;
    if (onPhone()) return;
    if (keepAt) {
      //: The same corner, pulled back inside the window if the rows made the panel taller.
      const box = menu.getBoundingClientRect();
      menu.style.left = `${Math.round(Math.max(8, Math.min(keepAt.left, window.innerWidth - 8 - box.width)))}px`;
      menu.style.top = `${Math.round(Math.max(8, Math.min(keepAt.top, window.innerHeight - 8 - box.height)))}px`;
    } else {
      placeEscapedMenu(menu, opener);
      //: Too tall for either side of its opener: cover the opener rather than hide rows behind a scroll.
      if (menu.scrollHeight > menu.clientHeight + 1) {
        menu.style.maxHeight = `${window.innerHeight - 16}px`;
        const { top, height } = menu.getBoundingClientRect();
        menu.style.top = `${Math.round(Math.max(8, Math.min(top, window.innerHeight - 8 - height)))}px`;
      }
    }
  }

  //: The colour in hand: `value` (#rrggbb) and where the thumb is, what was last previewed and what was last saved.
  function handOver(opts) {
    const opening = hexOf(opts.value) || "#000000";
    const at = { opening, value: opening, settled: opening, sent: opening, frame: 0, hsv: toHsv(opening), paint: () => {} };
    at.send = () => {
      cancelAnimationFrame(at.frame);
      at.frame = 0;
      if (at.sent !== at.value) opts.onInput?.((at.sent = at.value));
    };
    at.settle = () => {
      at.send();
      if (at.settled === at.value) return;
      at.settled = at.value;
      opts.onChange?.(at.value);
      remember(at.value);
    };
    //: A new colour from anywhere: painted now, previewed on the next frame.
    at.set = (colour, from = null, thumb = null) => {
      const hex = hexOf(colour);
      if (!hex) return;
      at.value = hex;
      //: A grey has no hue of its own, nor black a saturation: keep the ones the thumb is on.
      const next = thumb || toHsv(hex);
      at.hsv = thumb || (next.s && next.v ? next : { h: at.hsv.h, s: next.v ? next.s : at.hsv.s, v: next.v });
      at.paint(from);
      if (!at.frame) at.frame = requestAnimationFrame(at.send);
    };
    at.setHsv = (next) => at.set(fromHsv(next), null, next);
    //: Escape: the opening colour back, previewed and (if a change was saved on the way) saved again.
    at.revert = () => {
      at.set(opening);
      cancelAnimationFrame(at.frame);
      at.frame = 0;
      if (at.sent !== opening || at.settled !== opening) {
        opts.onInput?.(opening);
        if (at.settled !== opening) opts.onChange?.(opening);
        opts.onRevert?.();
      }
      at.sent = at.settled = at.value = opening;
    };
    return at;
  }

  const section = (words) => el("p", "colour-section", words);

  //: The named swatches (the app's, or the asker's), the recent ones and the asker's own palettes.
  function namedRows(at, opts, swatches) {
    const extras = opts.extras || {};
    const palette = opts.palette || SWATCHES;
    const keyFor = (hex) => Object.keys(palette).find((k) => palette[k] === hex) || null;
    const pick = (hex) => {
      //: Named swatches alone (text highlight): the answer is the name, not a hex.
      if (opts.only) return closeActionMenus(), opts.only(keyFor(hex));
      at.set(hex);
      at.settle();
      remember(hex);
      closeActionMenus();
    };
    const rowOf = (label, map, chosen) => swatches({ label, value: chosen, palette: map, none: null, onChoose: (key) => pick(map[key]) });
    const colours = rowOf("Colours", palette, keyFor(at.value));
    const rows = [section("Colours"), colours];
    if (opts.none) {
      const none = el("button", "ghost small colour-none", opts.none.label);
      none.type = "button";
      none.addEventListener("click", () => {
        opts.none.run();
        at.sent = at.settled = at.value;
        closeActionMenus();
      });
      rows.push(none);
    }
    const used = recent();
    if (used.length) {
      const row = rowOf("Recent colours", Object.fromEntries(used.map((c) => [c, c])), used.includes(at.value) ? at.value : null);
      row.classList.add("colour-recent");
      rows.push(section("Recent"), row);
    }
    if (extras.palettes) rows.push(extras.palettes(pick, at.value));
    return { colours, rows };
  }

  const MOVES = { ArrowLeft: ["s", -1], ArrowRight: ["s", 1], ArrowDown: ["v", -1], ArrowUp: ["v", 1] };

  //: The saturation and brightness area: a drag or the arrows (1%, Shift 10%).
  function areaOf(at) {
    const area = el("div", "colour-area");
    area.tabIndex = 0;
    area.setAttribute("role", "slider");
    area.setAttribute("aria-label", "Saturation and brightness");
    area.setAttribute("aria-valuemin", "0");
    area.setAttribute("aria-valuemax", "100");
    const thumb = el("span", "colour-thumb");
    area.append(thumb);
    const moveTo = (e) => {
      const r = area.getBoundingClientRect();
      const share = (n, size) => Math.max(0, Math.min(1, n / (size || 1)));
      at.setHsv({ h: at.hsv.h, s: share(e.clientX - r.left, r.width), v: 1 - share(e.clientY - r.top, r.height) });
    };
    area.addEventListener("pointerdown", (e) => {
      if (e.button) return;
      e.preventDefault();
      area.focus();
      area.setPointerCapture?.(e.pointerId);
      moveTo(e);
      area.addEventListener("pointermove", moveTo);
      area.addEventListener("lostpointercapture", () => {
        area.removeEventListener("pointermove", moveTo);
        at.settle();
      }, { once: true });
    });
    area.addEventListener("keydown", (e) => {
      if (!MOVES[e.key]) return;
      e.preventDefault();
      e.stopPropagation();
      const [side, way] = MOVES[e.key];
      const step = way * (e.shiftKey ? 0.1 : 0.01);
      at.setHsv({ ...at.hsv, [side]: Math.max(0, Math.min(1, at.hsv[side] + step)) });
    });
    area.addEventListener("keyup", (e) => MOVES[e.key] && at.settle());
    return { area, thumb };
  }

  function hueOf(at) {
    const hue = el("input", "colour-hue");
    Object.assign(hue, { type: "range", min: "0", max: "359" });
    hue.setAttribute("aria-label", "Hue");
    hue.addEventListener("input", () => at.setHsv({ ...at.hsv, h: Number(hue.value) }));
    hue.addEventListener("change", at.settle);
    return hue;
  }

  //: The hex box (it takes a paste) and the R, G and B boxes.
  function fieldsOf(at, opts) {
    const fields = el("div", "colour-fields");
    const box = (word, full, extra) => {
      const label = el("label", `colour-field ${extra}`);
      const field = el("input");
      field.setAttribute("aria-label", full);
      label.append(el("span", "colour-label", word), field);
      return { label, field };
    };
    const code = box("Hex", "Hex", "colour-hex");
    Object.assign(code.field, { type: "text", placeholder: "#3355ff", spellcheck: false, autocomplete: "off" });
    code.field.title = "Paste #rgb, #rrggbb, rgb() or hsl()";
    code.field.setAttribute("aria-description", "Paste #rgb, #rrggbb, #rrggbbaa, rgb() or hsl()");
    const channels = [box("R", "Red", "colour-num"), box("G", "Green", "colour-num"), box("B", "Blue", "colour-num")];
    for (const channel of channels) Object.assign(channel.field, { type: "number", min: "0", max: "255", step: "1" });
    const hint = el("p", "muted empty-line colour-hint hidden", "Not a colour. Try #3355ff, rgb(51 85 255) or hsl(228 100% 60%).");
    hint.setAttribute("role", "status");
    fields.append(code.label, ...channels.map((c) => c.label), hint);

    code.field.addEventListener("change", () => {
      const parsed = parse(code.field.value);
      if (!parsed) {
        code.field.setAttribute("aria-invalid", "true");
        hint.classList.remove("hidden");
        return;
      }
      at.set(parsed.hex);
      at.settle();
      if (parsed.alpha != null) opts.onAlpha?.(parsed.alpha);
    });
    //: A paste is complete when it lands: no Enter needed.
    code.field.addEventListener("paste", () => setTimeout(() => code.field.dispatchEvent(new Event("change")), 0));
    for (const channel of channels) {
      channel.field.addEventListener("change", () => {
        //: A blank or non-number box puts the colour back; it is not 0.
        const raw = channels.map((c) => c.field.value.trim());
        if (raw.some((v) => v === "" || !Number.isFinite(Number(v)))) return at.paint();
        at.set(hex2(...raw.map(Number)));
        at.settle();
      });
    }
    //: Shows the colour in the boxes, leaving alone the one being typed in.
    const show = (from) => {
      if (from !== code.field) code.field.value = at.value;
      code.field.removeAttribute("aria-invalid");
      hint.classList.add("hidden");
      if (from?.matches?.(".colour-num input")) return;
      at.value.slice(1).match(/../g).forEach((pair, i) => (channels[i].field.value = String(parseInt(pair, 16))));
    };
    return { fields, show };
  }

  //: The line about reading keeps its place while it has nothing to say, so a drag never moves the area under it.
  function judgeOf(at, judge, back) {
    if (!judge) return { warn: null, show: () => {} };
    const warn = el("div", "notice notice-warn colour-judge");
    warn.setAttribute("role", "status");
    const words = el("span");
    const use = el("button", "ghost small");
    use.type = "button";
    use.addEventListener("click", () => {
      at.set(use.dataset.tone);
      at.settle();
      back.focus();
    });
    warn.append(words, use);
    const show = () => {
      const bad = judged(at.value, judge);
      warn.classList.toggle("colour-judge-quiet", !bad);
      if (!bad) return;
      const what = judge.kind === "mark" ? "This mark" : judge.kind === "page" ? "Words on it" : "Words in it";
      words.textContent = `${what} would read at ${bad.ratio.toFixed(1)}:1 in ${bad.modes.join(" and ")} mode, under ${bad.min}:1.`;
      use.classList.toggle("hidden", !bad.shade);
      if (bad.shade) {
        use.dataset.tone = bad.shade;
        use.textContent = `Use ${bad.shade}`;
      }
    };
    return { warn, show };
  }

  //: "From screen" where the browser has a dropper, then the asker's own tools.
  function toolsOf(at, extra = []) {
    const tools = el("div", "colour-actions");
    if ("EyeDropper" in window) {
      tools.append(button("eyedropper", "From screen", "Take any colour on the screen", async () => {
        try {
          const picked = await new window.EyeDropper().open();
          at.set(picked.sRGBHex);
          at.settle();
        } catch {
          /* cancelled with Escape: nothing to take */
        }
      }));
    }
    tools.append(...extra);
    return tools.childElementCount ? tools : null;
  }

  //: Puts the filled popover on screen, over whatever holds its opener.
  function reveal(menu, opener) {
    closeActionMenus();
    const host = opener?.closest("dialog, .modal-overlay, #sketch-overlay") || document.body;
    if (menu.parentElement !== host) host.appendChild(menu);
    window._menuOpenedAt = performance.now();
    menu._escapedOpener = opener;
    menu.classList.add("action-menu-escaped");
    menu.classList.remove("hidden");
    menu.showPopover();
    //: A sheet is not anchored: scrolling what is under it closes nothing (menus.js).
    menu._inSheet = onPhone();
    if (menu._inSheet) clearOf(menu, opener);
    opener?.classList.add("colour-open");
    if (opener && opener.type !== "color") opener.setAttribute("aria-expanded", "true");
  }

  //: `open(opener, {title, value, onInput, onChange, onRevert, palette, extras, judge, none, onAlpha, keepAt, id,
  //: className, onClose, onEscape, only})`. `only(name)`: just the named `palette` swatches, no custom colour.
  //: `onInput` is the preview, at most once a frame; `onChange` once when a gesture
  //: settles (a drag, a key held, a box, a swatch): one Undo step, one write.
  async function open(opener, opts) {
    if (typeof swatchPicker !== "function" && !(await ensureModule("categories"))) return null;
    //: The Back hook is in that bundle, which boot only loads a few seconds in.
    if (onPhone()) await ensureModule("quickNote");
    const id = opts.id || "colour-picker";
    //: One picker taking another's place keeps its history entry.
    let entry = Boolean(session?.entry);
    if (session) {
      session.entry = false;
      const old = session.menu;
      end(old);
      old.classList.add("hidden");
    }
    const menu = shell(id);
    menu.className = `action-menu colour-picker hidden ${opts.className || ""}`;
    menu.setAttribute("aria-label", opts.name || opts.title || "Colour");
    const extras = opts.extras || {};
    const at = handOver(opts);

    const chip = el("span", "colour-chip");
    chip.setAttribute("aria-hidden", "true");
    const titleWords = el("span", "", opts.title || "Colour");
    const head = el("p", "colour-head");
    head.id = `${id}-head`;
    head.append(chip, titleWords);

    //: `swatchPicker` is handed down from here, where its bundle was just made sure of.
    const named = namedRows(at, opts, swatchPicker);
    const { area, thumb } = areaOf(at);
    const hue = hueOf(at);
    const boxes = fieldsOf(at, opts);
    const reading = judgeOf(at, opts.judge, area);
    at.paint = (from) => {
      const { value, hsv } = at;
      chip.style.setProperty("--swatch", value);
      area.style.backgroundColor = fromHsv({ h: hsv.h, s: 1, v: 1 });
      thumb.style.left = `${hsv.s * 100}%`;
      thumb.style.top = `${(1 - hsv.v) * 100}%`;
      thumb.style.setProperty("--swatch", value);
      const [s, v] = [hsv.s, hsv.v].map((n) => Math.round(n * 100));
      area.setAttribute("aria-valuenow", String(s));
      area.setAttribute("aria-valuetext", `Saturation ${s}%, brightness ${v}%, ${value}`);
      hue.value = String(Math.round(hsv.h) % 360);
      boxes.show(from);
      for (const radio of menu.querySelectorAll('button[role="radio"]')) {
        radio.setAttribute("aria-checked", String(radio.style.getPropertyValue("--swatch") === value));
      }
      reading.show();
    };

    const rows = [head, ...(extras.top || []), ...named.rows, section("Custom"), area, hue, boxes.fields,
      toolsOf(at, extras.tools), ...(extras.bottom || []), footOf(reading.warn)];
    menu.replaceChildren(...(opts.only ? [head, named.colours, footOf(null, true)] : rows.filter(Boolean)));
    reveal(menu, opener);
    if (!entry && menu._inSheet) {
      history.pushState({ ...history.state, colour: 1 }, "");
      entry = true;
    }
    session = { menu, opener, opts, entry, settle: at.settle, revert: at.revert, keepAt: opts.keepAt || null };
    at.paint();
    place();
    (named.colours.querySelector('[tabindex="0"]') || area).focus({ preventScroll: true });
    return { menu, set: (c) => { at.set(c); at.settle(); }, place, title: (words) => (titleWords.textContent = words) };
  }

  //: A colour field as an asker: it keeps the value, and its own `input` and `change` handlers save it. A row may hang
  //: `colourJudge` on its field, and `colourSnapshot()` returning how to put a stored choice back (Escape: a field
  //: with no colour chosen shows a stand-in, and writing that back would choose it). `colourOpener` is a surface's own
  //: opening (the board adds its rows).
  function forField(input, more = {}) {
    if (!more.plain && input.colourOpener) return input.colourOpener();
    const send = (name) => (value) => {
      input.value = value;
      input.dispatchEvent(new Event(name, { bubbles: true }));
    };
    return open(input, {
      title: input.getAttribute("aria-label") || "Colour",
      value: input.value,
      judge: input.colourJudge,
      onInput: send("input"),
      onChange: send("change"),
      onRevert: input.colourSnapshot?.(),
      onClose: input.colourClose,
      ...more,
    });
  }

  window.ColourPicker = { open, forField, place, tookBack, SWATCHES, parse, hexOf, judged, recent, remember, toHsv, fromHsv, button };
})();
