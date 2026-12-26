// whiteboard-format-panels.js: the board colour presets and the raw data panel, out of whiteboard-format.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right after whiteboard-format-colour-menu.js, sharing the `window.WbFormatKit` kit.

(() => {
  const kit = window.WbFormatKit;
  const { wbFmtApply, wbFmtEntries, wbFmtKind, wbFmtSketch, wbFmtState, wbFmtValue, wbFormatOpen, wbFormatSyncSoon } = kit;

  //: The presets are one menu behind a chevron at the end of the slider's line, where five buttons took a second line.
  const WB_FMT_PRESETS = [0, 25, 50, 75, 100];
  function wbFmtPresetMenu(host) {
    const slider = document.getElementById(`wb-fmt-${host.dataset.alphaFor}`);
    const word = slider.getAttribute("aria-label");
    const menu = kebabMenu(
      WB_FMT_PRESETS.filter((pct) => pct >= Number(slider.min)).map((pct) => ({
        label: `${pct}%`,
        run: () => {
          slider.value = String(pct);
          for (const type of ["input", "change"]) slider.dispatchEvent(new Event(type, { bubbles: true }));
        },
      })),
      `${word}: choose`
    );
    menu.querySelector(":scope > .action-menu")?.classList.add("value-field-list");
    const opener = menu.querySelector(":scope > button");
    opener.title = "Choose a value";
    const caret = document.createElement("i");
    caret.className = "ph ph-caret-down";
    caret.setAttribute("aria-hidden", "true");
    opener.replaceChildren(caret);
    host.replaceWith(menu);
  }
  //: Here, not in whiteboard-format.js's own hook: a board already on the page runs that hook while this file is still to come.
  onSurface("board", () => document.querySelectorAll("#wb-format span[data-alpha-for]").forEach(wbFmtPresetMenu));

  //: **Board style presets** (draw.io's Diagram style panel): with nothing selected, the Format panel's
  //: Style tab lists twelve colour schemes (fill, line, text); one press writes them across every shape,
  //: line, connector, sticky and text box on the board in one undo step. A shape with no fill stays
  //: unfilled, a text box with no background gets no background, pictures and frames are left alone.
  //: Hung on `wbFmtState` so the shared scope does not grow (test_global_scope_ratchet).
  wbFmtState.board = (() => {
    const PRESETS = [
      { name: "Blue", fill: "#dae8fc", stroke: "#6c8ebf", ink: "#1f2430" },
      { name: "Green", fill: "#d5e8d4", stroke: "#82b366", ink: "#1f2430" },
      { name: "Yellow", fill: "#fff2cc", stroke: "#d6b656", ink: "#1f2430" },
      { name: "Orange", fill: "#ffe6cc", stroke: "#d79b00", ink: "#1f2430" },
      { name: "Red", fill: "#f8cecc", stroke: "#b85450", ink: "#1f2430" },
      { name: "Purple", fill: "#e1d5e7", stroke: "#9673a6", ink: "#1f2430" },
      { name: "Teal", fill: "#d0f0ec", stroke: "#2f8f83", ink: "#1f2430" },
      { name: "Pink", fill: "#fbe4ef", stroke: "#c2538a", ink: "#1f2430" },
      { name: "Grey", fill: "#f5f5f5", stroke: "#666666", ink: "#1f2430" },
      { name: "Paper", fill: "#ffffff", stroke: "#000000", ink: "#000000" },
      { name: "Slate", fill: "#23445d", stroke: "#10202c", ink: "#ffffff" },
      { name: "Night", fill: "#1f2430", stroke: "#8a8f98", ink: "#f0f0f0" },
    ];

    //: What the preset writes into one item, from `{kind, fmt, filled, data}`; null for an item it leaves alone.
    function patchFor(preset, { kind, fmt, filled, data }) {
      if (kind === "sketch") {
        if (fmt === "shape") return { color: preset.stroke, ...(filled ? { fill: preset.fill, fillOpacity: 1 } : {}), label_color: preset.ink };
        return fmt === "line" || fmt === "arrow" || fmt === "link" ? { color: preset.stroke } : null;
      }
      if (kind !== "object" || fmt !== "text") return null;
      const sticky = data.bg && data.bg !== "transparent";
      return {
        ...(sticky ? { bg: preset.fill } : {}),
        ...(sticky && data.border_color && data.border_color !== "transparent" ? { border_color: preset.stroke } : {}),
        color: preset.ink,
      };
    }

    function describe(entry) {
      const fmt = wbFmtKind(entry);
      const data = entry.kind === "sketch" ? wbFmtSketch(entry) : entry.item.data || {};
      return { kind: entry.kind, fmt, filled: fmt === "shape" && Boolean(wbFmtValue(entry, "fill-on")), data };
    }

    async function apply(preset) {
      const entries = ["sketch", "object"]
        .flatMap((kind) => (wbState?.[WB_LIST_BY_KIND[kind]] || []).map((item) => ({ kind, id: item.id, item })))
        .filter((entry) => !wbIsLocked(entry.kind, entry.item));
      let changed = 0;
      await wbRecordGesture(async () => {
        const saves = [];
        for (const entry of entries) {
          const patch = patchFor(preset, describe(entry));
          if (!patch) continue;
          if (entry.kind === "sketch") {
            if (!wbSketchSetProps(entry.item, patch)) continue;
          } else {
            entry.item.data = { ...entry.item.data, ...patch };
          }
          saves.push({ kind: entry.kind, item: entry.item });
        }
        changed = saves.length;
        await wbSaveMany(saves);
      });
      wbScheduleRender();
      wbFormatSyncSoon();
      toast(changed ? `Board style ${preset.name} applied to ${changed} ${changed === 1 ? "item" : "items"}.` : "Nothing on the board takes a board style yet.");
    }

    //: The section shows on the Style tab when nothing is selected; its buttons are built the first time.
    function show(section, visible) {
      section.hidden = !visible;
      const list = document.getElementById("wb-board-style-list");
      if (!visible || !list || list.childElementCount) return;
      for (const preset of PRESETS) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "ghost wb-board-style-btn";
        button.title = `${preset.name}: board colours`;
        button.setAttribute("aria-label", `Board style ${preset.name}`);
        button.style.setProperty("--swatch", preset.fill);
        button.style.borderColor = preset.stroke;
        button.style.color = preset.ink;
        button.textContent = preset.name;
        button.addEventListener("click", () => apply(preset));
        list.append(button);
      }
    }

    //: The board's default style (draw.io's Set as default style): the selected item's look, kept on the
    //: board under its kind (`shape`, `link`, `text`, `pen`, `highlighter`) so the tools start new items with it.
    const FILL_KEYS = ["fill", "fillOpacity", "gradient", "fillStyle"];

    function groupOf() {
      const sketch = wbSelectedSketchOrNull();
      if (sketch) {
        //: Plain parse: the shape reader wants a drawn path (`d`), which a connector does not have.
        let data = null;
        try {
          data = JSON.parse(sketch.data);
        } catch {
          return null;
        }
        if (!data || typeof data !== "object") return null;
        const group = String(data.type || "").startsWith("link-") ? "link" : { draw: "pen", highlighter: "highlighter" }[data.shape] || "shape";
        return { group, style: wbPickStyle(data, WB_SKETCH_STYLE_KEYS) };
      }
      const object = wbSelectedTextObjectOrNull();
      return object ? { group: "text", style: wbPickStyle(object.data, WB_OBJECT_STYLE_KEYS) } : null;
    }

    async function setDefault() {
      const picked = groupOf();
      //: A sticky's unset fields read as null, which the server refuses (422, L-whiteboard-88): only the set ones are a style.
      if (picked) picked.style = Object.fromEntries(Object.entries(picked.style).filter(([, v]) => v != null));
      if (!picked || !Object.keys(picked.style).length) return toast("Select a shape, connector, text box or stroke to take its style.");
      const kept = wbBoardBackground().defaults || {};
      if (await wbSetBackground({ defaults: { ...kept, [picked.group]: picked.style } })) {
        toast(`Default ${{ shape: "shape", link: "connector", text: "text box", pen: "pen stroke", highlighter: "highlighter stroke" }[picked.group]} style set. New ones on this board start with it.`);
      }
    }

    async function clearDefault() {
      if (!wbBoardBackground().defaults) return toast("This board has no default style.");
      if (await wbSetBackground({ defaults: null })) toast("Default style cleared.");
    }

    //: `data` as a new item of `group` should start: the defaults win for a shape or a connector (the board's
    //: style is explicit), the caller's values win for a text box (a sticky's own paper). A line takes no fill.
    function withDefaults(group, data, { fillable = true } = {}) {
      //: The board's Shadow switch (Format > Board): a new shape or text box starts with a shadow, unless its style says otherwise.
      const bg = wbBoardBackground();
      const style = bg.shadow_default && (group === "shape" || group === "text") ? { shadow: true, ...bg.defaults?.[group] } : bg.defaults?.[group];
      if (!style) return data;
      const own = { ...style };
      if (!fillable) for (const key of FILL_KEYS) delete own[key];
      return group === "text" ? { ...own, ...data } : { ...data, ...own };
    }

    return { PRESETS, patchFor, apply, show, setDefault, clearDefault, withDefaults };
  })();
  //: --- end board style

  //: **Edit style as text** (draw.io's Edit Style): one item's style as JSON in the Data tab; Apply checks
  //: it and writes it in one undo step. What is not style stays out of the text and out of the write: a
  //: sketch's path, type, label, ends and properties, a text box's words. `parse` returns `{patch}` (a key
  //: taken out of the text is `null`, which the apply turns into a removal) or `{error}`.
  //: Hung on `wbFmtState` so the shared scope does not grow (test_global_scope_ratchet).
  wbFmtState.raw = (() => {
    const SKETCH_HIDDEN = /^(?:d|type|label|props|comments|library_ref|bends|waypoints|points|via|group_id|groupId|layer|locked|url|link)$|^(?:source|target)/;
    const OBJECT_KEYS = new Set([...WB_OBJECT_STYLE_KEYS, "font_family", "bold", "italic", "underline", "strike", "align", "valign", "line_height", "letter_spacing", "text_dir"]);
    const MAX_CHARS = 8000;

    const allowed = (kind, key) => (kind === "sketch" ? !SKETCH_HIDDEN.test(key) : OBJECT_KEYS.has(key));

    function show(kind, data) {
      const out = {};
      for (const [key, value] of Object.entries(data || {})) if (allowed(kind, key) && value !== undefined) out[key] = value;
      return JSON.stringify(out, null, 2);
    }

    //: Values are words, numbers, switches or one small group of those (a gradient).
    const plain = (v) => v === null || ["string", "number", "boolean"].includes(typeof v);
    const valid = (v) => plain(v) || (v && typeof v === "object" && !Array.isArray(v) && Object.values(v).every(plain));

    function parse(kind, data, text) {
      if (String(text).length > MAX_CHARS) return { error: "That is too long for a style." };
      let parsed = null;
      try {
        parsed = JSON.parse(text);
      } catch (err) {
        return { error: `Not valid JSON: ${err.message.replace(/^JSON\.parse: /, "")}` };
      }
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return { error: "The style is an object in braces, like {\"color\": \"#ff0000\"}." };
      const bad = Object.entries(parsed).find(([, v]) => !valid(v));
      if (bad) return { error: `“${bad[0]}” has to be a word, a number, a switch or one small group of those.` };
      const patch = {};
      for (const key of Object.keys(data || {})) if (allowed(kind, key)) patch[key] = null;
      for (const [key, value] of Object.entries(parsed)) if (allowed(kind, key)) patch[key] = value;
      return { patch };
    }

    function sync(entries) {
      const row = document.getElementById("wb-fmt-raw");
      if (!row || document.activeElement === row) return;
      const one = entries.length === 1 && ["sketch", "object"].includes(entries[0].kind) ? entries[0] : null;
      row.value = one ? show(one.kind, one.kind === "sketch" ? wbFmtSketch(one) : one.item.data) : "";
      row.dataset.item = one ? `${one.kind}:${one.id}` : "";
      const status = document.getElementById("wb-fmt-raw-status");
      if (status) status.textContent = "";
    }

    function apply() {
      const box = document.getElementById("wb-fmt-raw");
      const status = document.getElementById("wb-fmt-raw-status");
      const entry = wbFmtEntries().find((e) => `${e.kind}:${e.id}` === box?.dataset.item);
      if (!entry) return;
      const data = entry.kind === "sketch" ? wbFmtSketch(entry) : entry.item.data || {};
      const result = parse(entry.kind, data, box.value);
      if (result.error) {
        status.textContent = result.error;
        status.classList.add("error");
        return;
      }
      status.classList.remove("error");
      status.textContent = "";
      const patch = Object.fromEntries(Object.entries(result.patch).map(([key, value]) => [key, value === null ? undefined : value]));
      wbFmtApply("rawstyle", () => patch, "Style applied.");
    }

    //: Ctrl+E and the command: the Data tab, with the box under the caret.
    function open() {
      wbFormatOpen("data");
      const box = document.getElementById("wb-fmt-raw");
      if (box?.closest("details")) box.closest("details").open = true;
      box?.focus();
    }

    return { show, parse, sync, apply, open };
  })();
  //: --- end edit style
})();
