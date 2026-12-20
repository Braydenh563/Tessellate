// whiteboard-interchange-timeline.js: a Mermaid `timeline` read onto a board (L-whiteboard-150), out of whiteboard-interchange.js (size cap).
// Classic script, wrapped; loads after whiteboard-interchange.js, names whiteboard.js functions at run time only.

(() => {
  //: **A Mermaid `timeline` as text**: `title X`, `section Name`, then one line
  //: per period, `2002 : LinkedIn` or `2004 : Facebook : Google` (further
  //: events may sit on indented `: Event` lines under it). Periods before any
  //: `section` belong to an unnamed one. Lines it cannot read are counted.
  function wbMermaidTimelineParse(source) {
    const lines = String(source || "").split("\n").map((l) => l.replace(/%%.*$/, "").trimEnd());
    const out = { title: "", sections: [], skipped: 0 };
    let section = null, period = null, seenHead = false;
    for (const raw of lines) {
      const line = raw.trim();
      if (!line) continue;
      if (!seenHead) { seenHead = /^timeline\b/i.test(line); continue; }
      let m = line.match(/^title\s+(.+)$/i);
      if (m) { out.title = m[1].trim(); continue; }
      m = line.match(/^section\s+(.+)$/i);
      if (m) { section = { name: m[1].trim(), periods: [] }; out.sections.push(section); period = null; continue; }
      if (line.startsWith(":")) {
        if (!period) { out.skipped++; continue; }
        period.events.push(...line.slice(1).split(":").map((s) => s.trim()).filter(Boolean));
        continue;
      }
      const parts = line.split(":").map((s) => s.trim());
      if (!parts[0]) { out.skipped++; continue; }
      if (!section) { section = { name: "", periods: [] }; out.sections.push(section); }
      period = { label: parts[0], events: parts.slice(1).filter(Boolean) };
      section.periods.push(period);
    }
    return out;
  }

  //: One frame per period, left to right, titled with its label and holding one
  //: sticky per event; a section's name and the title are text above. One undo step.
  async function wbImportMermaidTimeline(source, at = wbViewCentre()) {
    const tl = wbMermaidTimelineParse(source);
    const periods = tl.sections.flatMap((s) => s.periods);
    if (!periods.length) {
      toast("No timeline found. Start with a line like: timeline, then lines such as 2004 : Event", "info");
      return 0;
    }
    const frameW = 200, gap = 24, stickyH = 56, pad = 16, head = 40;
    const tallest = Math.max(...periods.map((p) => p.events.length), 1);
    const frameH = head + pad + tallest * (stickyH + 8) + pad;
    const total = periods.length * frameW + (periods.length - 1) * gap;
    const left = Math.round(at[0] - total / 2), top = Math.round(at[1] - frameH / 2);
    const textAt = (content, x, y, w, size) => wbCreateObject("text", { content, font_size: size, color: "#2a2a1f" }, x, y, w, 32);
    let events = 0, x = left;
    await wbRecordGesture(async () => {
      if (tl.title) await textAt(tl.title.slice(0, 200), left, top - 96, Math.max(total, frameW), 24);
      for (const s of tl.sections) {
        if (s.name) await textAt(s.name.slice(0, 200), x, top - 48, Math.max(s.periods.length * (frameW + gap) - gap, frameW), 18);
        for (const p of s.periods) {
          await wbCreateObject("frame", { content: p.label.slice(0, 200) }, x, top, frameW, frameH);
          let y = top + head + pad;
          for (const ev of p.events) {
            await wbCreateObject("text", { content: ev.slice(0, 500), sticky: true, bg: (typeof WB_STICKY_PAPERS !== "undefined" && WB_STICKY_PAPERS[0]?.value) || "#fff3a3", color: "#2a2a1f", font_size: 16 }, x + pad, y, frameW - pad * 2, stickyH);
            y += stickyH + 8;
            events++;
          }
          x += frameW + gap;
        }
      }
    });
    renderWhiteboardNow();
    const said = `Brought in ${nounCount(periods.length, "period")} and ${nounCount(events, "event")}${tl.skipped ? `; ${nounCount(tl.skipped, "line")} left out` : ""}.`;
    wbAnnounce(said);
    toast(said, "info");
    return periods.length + events;
  }

  Object.assign((window.WbInterchangeKit = window.WbInterchangeKit || { state: {} }), { wbMermaidTimelineParse, wbImportMermaidTimeline });
})();
