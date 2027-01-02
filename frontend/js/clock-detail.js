// clock-detail.js: what the status bar's clock opens. Split out of spaces-find.js on 2026-12-27 (the boot scripts' gzip
// budget, tests/test_static_compression.py); loaded by `LAZY_MODULES.clockDetail` at the first hover, focus or press.
(() => {
  // **The detail popover.** Asked for directly: seconds, the date and the
  // timezone, on click or hover, none of which belong in the bar's own
  // HH:MM (the comment on paintStatusClock explains why: glanced at, not
  // watched, so a 30s repaint is deliberate there). This is the opposite
  // case, open only while someone is actually looking at it, so it gets
  // its own 1s ticker, started on open and stopped on close rather than
  // running unconditionally in the background the way the bar's clock does.
  let pinned = false;

  function paint() {
    if (document.hidden) return; // the next tick after the tab is back repaints
    const now = new Date();
    const dateEl = $("status-clock-detail-date");
    const timeEl = $("status-clock-detail-time");
    const zoneEl = $("status-clock-detail-zone");
    if (!dateEl || !timeEl || !zoneEl) return;
    dateEl.textContent = now.toLocaleDateString([], {
      weekday: "long",
      year: "numeric",
      month: "long",
      day: "numeric",
    });
    timeEl.textContent = now.toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      ...clockOptions(),
    });
    // Both the IANA name (what a person recognises, "Europe/London") and
    // the numeric offset (what actually explains a gap between two
    // people's clocks): a name alone doesn't say which side of UTC you're
    // on, and an offset alone doesn't say which timezone that even is.
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const offsetMatch = /GMT([+-]\d+(?::\d+)?)/.exec(
      now.toLocaleTimeString([], { timeZoneName: "shortOffset" })
    );
    zoneEl.textContent = offsetMatch ? `${zone} (UTC${offsetMatch[1]})` : zone;
  }

  //: The press a pinned one takes closes it. Fetched at a hover that is over by now, it stays shut.
  function openStatusClockDetail(pin) {
    const panel = $("status-clock-detail");
    const btn = $("status-clock");
    if (!panel || !btn || !prefsCache?.status_bar_clock) return;
    if (pin && pinned) return closeStatusClockDetail(true);
    if (!pin && !btn.matches(":hover, :focus")) return;
    if (pin) pinned = true;
    panel.classList.remove("hidden");
    btn.setAttribute("aria-expanded", "true");
    paint();
    secondTick.add(paint);
    // Positioned from the button's own rect, not a static CSS offset: the
    // clock's horizontal position among the bar's other optional slots
    // (STATUS_SLOTS) isn't fixed, so a hardcoded `right:` would drift out
    // from under the button the moment a neighbouring slot is toggled off.
    // Opens *upward*: the status bar is the bottom of the screen, so
    // "below the button" is off-window.
    const margin = 8;
    const anchor = btn.getBoundingClientRect();
    panel.style.left = "0px";
    const box = panel.getBoundingClientRect();
    let left = anchor.left;
    if (left + box.width > window.innerWidth - margin) {
      left = Math.max(margin, window.innerWidth - margin - box.width);
    }
    panel.style.left = `${Math.round(left)}px`;
    panel.style.bottom = `${Math.round(window.innerHeight - anchor.top + margin)}px`;
  }

  function closeStatusClockDetail(force) {
    // Hover-out shouldn't close a click-pinned popover, only Escape,
    // outside click, or the clock itself being turned off should.
    if (pinned && !force) return;
    pinned = false;
    $("status-clock-detail")?.classList.add("hidden");
    $("status-clock")?.setAttribute("aria-expanded", "false");
    secondTick.remove(paint);
  }

  for (const sign of ["mouseleave", "blur"]) $("status-clock").addEventListener(sign, () => closeStatusClockDetail(false));
  document.addEventListener("click", (e) => {
    if (pinned && !e.target.closest("#status-clock, #status-clock-detail")) closeStatusClockDetail(true);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && pinned) closeStatusClockDetail(true);
  });

  Object.assign(window, { openStatusClockDetail, closeStatusClockDetail });
})();
