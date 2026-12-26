(() => {
  // palette-utility.js: the palette's small tools from typed words: a timer of the length named, the templates,
  // and the worked answer row ("15% of 80", "days until christmas"). Split out of app-palette.js (LEDGER L624, the
  // 800-line bar); the appPalette bundle loads it before that file, which reads its two names through `PaletteKit`.
  const kit = window.PaletteKit;
  //: app-palette.js's text folding, reached at run time (that file loads after this one).
  const paletteText = (text) => kit.paletteText(text);
  //: "timer 10 minutes", "25 min timer", "countdown 90s": a length read from
  //: the words, minutes when no unit is given.
  const PALETTE_TIMER = /^(?:start (?:a )?)?(?:timer|countdown)(?: for)? (\d+(?:\.\d+)?) ?([a-z]*)$|^(\d+(?:\.\d+)?) ?([a-z]*) (?:timer|countdown)$/;
  const PALETTE_UNITS = { h: 60, hr: 60, hrs: 60, hour: 60, hours: 60, s: 1 / 60, sec: 1 / 60, secs: 1 / 60, second: 1 / 60, seconds: 1 / 60 };

  //: The small tools' rows built from what was typed (UI_MODERNISATION
  //: utilities rows 2 and 4): a timer of the length named, and the templates
  //: (Settings, Templates) for "insert template" or "template meeting".
  function utilityPaletteRows(lowered) {
    //: The worked answer leads (Utilities row 1): "15% of 240" is 36 before any command.
    const worked = paletteUtilityAnswer(lowered);
    const rows = worked ? [worked] : [];
    const timer = lowered.match(PALETTE_TIMER);
    if (timer) {
      const amount = Number(timer[1] || timer[3]);
      const unit = timer[2] || timer[4] || "m";
      const minutes = amount * (PALETTE_UNITS[unit] || (/^m/.test(unit) ? 1 : 0));
      if (minutes > 0) {
        rows.push({
          group: "Do it",
          label: `ph:timer Start a timer: ${amount} ${PALETTE_UNITS[unit] === 60 ? "hour" : PALETTE_UNITS[unit] ? "second" : "minute"}${amount === 1 ? "" : "s"}`,
          about: "Starts it and opens the Clock.",
          run: () => ensureModule("utilities").then(() => {
            startUtilityTimer(minutes);
            openClockPanel("timer");
          }),
        });
      }
    }
    //: B55: the clipper lived only in Settings, Import & export. Typing clip, clipper
    //: or bookmarklet finds it, and the row opens it with the bookmark in view.
    if (/\b(?:clip(?:per)?|bookmarklet)\b/.test(lowered)) {
      rows.push({
        group: "Do it",
        label: "ph:bookmark-simple Web clipper",
        about: "Keep a page from your browser as a note: drag the bookmark to your bookmarks bar, then press it on the page.",
        run: () => openSettingsModal("data", "web-clip-box"),
      });
    }
    const asked = lowered.match(/^(?:insert )?(?:a )?(?:templates?|snippets?)\b ?(.*)$/);
    if (asked) {
      //: Before note-templates.js has loaded this is its stand-in's promise:
      //: the rows come on the redraw it ends with.
      const catalogue = templateCatalogue();
      if (catalogue instanceof Promise) {
        catalogue.then(() => typeof finderState !== "undefined" && finderState.refresh?.()).catch(() => {});
        return rows;
      }
      const { builtin, custom } = catalogue;
      const caught = { ...paletteCaught };
      for (const template of [...custom, ...builtin].filter((t) => t.name.toLowerCase().includes(asked[1].trim())).slice(0, 10)) {
        rows.push({
          group: "Insert a template",
          label: `ph:file-dashed Insert template: ${template.name}`,
          about: template.description || "From Settings, Templates; it goes in where the cursor was.",
          run: () => ensureModule("utilities").then(() => insertTemplate(template, caught)),
        });
      }
    }
    return rows;
  }

  //: Words with a number in them, or a share, a root or a clock said in words: the
  //: rest never reach the server. The answer itself is the chat's `calculate` tool
  //: (`/utilities/work`), so the palette and the chat cannot disagree (CHAT_PLAN decision 47).
  const PALETTE_WORKABLE = /\d|\b(?:half|third|quarter|sqrt|cbrt|noon|midnight|christmas|time is it|days? until|days? till)\b|[√∛]/;
  //: Each phrase asked once a palette session: its answer, null for none, or the promise in flight.
  const paletteWorked = new Map();

  //: Asked once the words settle (ux-auditor 2026-12-05: 16 requests for 19 keys, and the row flickered between each).
  const PALETTE_WORK_WAIT = 150;
  let paletteWorkTimer = 0;
  let paletteWorkedLast = null;
  function paletteUtilityAnswer(lowered) {
    const asked = lowered.trim();
    if (!asked || asked.length > 120 || !PALETTE_WORKABLE.test(asked) || PALETTE_TIMER.test(asked)) {
      paletteWorkedLast = null;
      return null;
    }
    const got = paletteWorked.get(asked);
    if (got === undefined) {
      clearTimeout(paletteWorkTimer);
      paletteWorkTimer = setTimeout(() => {
        if ($("finder-input").value.trim().toLowerCase() !== asked || paletteWorked.has(asked)) return;
        paletteWorked.set(asked, apiJson(`/utilities/work?q=${encodeURIComponent(asked)}`)
          .then((reply) => {
            paletteWorked.set(asked, reply && reply.answer ? reply : null);
            if ($("finder-input").value.trim().toLowerCase() === asked && typeof finderState !== "undefined") finderState.refresh?.();
          })
          .catch(() => paletteWorked.set(asked, null)));
      }, PALETTE_WORK_WAIT);
    }
    //: While the new words are asked, the last answer holds the row so nothing under it jumps; Enter on it waits for the new one.
    if (got === undefined || got instanceof Promise) return paletteWorkedLast && paletteAnswerRow(paletteWorkedLast, asked, true);
    paletteWorkedLast = got;
    return got && paletteAnswerRow(got, asked, false);
  }
  function paletteAnswerRow(got, asked, pending) {
    const answer = got.answer.replace(/\.$/, "");
    //: "Read as" only when it is not the words typed; the preview says what Enter does.
    const readAs = paletteText(got.read_as) === paletteText(asked) ? "" : `Read as ${got.read_as}.`;
    return { group: "Answer", label: `ph:calculator ${got.answer.replace(/\.$/, "")}`, about: readAs, why: readAs ? `${answer}. ${readAs}` : answer,
      run: () => {
        const now = paletteWorked.get(asked);
        if (pending && !(now && now.answer)) return toast("Still working that out.");
        copyToClipboard((pending ? now : got).answer.replace(/\.$/, "")).then((ok) => ok && toast(voiceLine("done", "Copied the answer")));
      } };
  }
  Object.assign(kit, { utilityPaletteRows, paletteWorked });
})();
