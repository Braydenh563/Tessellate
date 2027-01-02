// avatars-views.js: a view or tab changing, appearing and entering
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const NMB_FACE_BOXES_MS = 20000;
  const { NMB_CURVE, NMB_H, NMB_LOUD_GAP_MS, NMB_W, nameMarkBuddyActOff, nameMarkBuddyActions, nameMarkBuddyAloft, nameMarkBuddyBehindCover, nameMarkBuddyBurst, nameMarkBuddyChoose, nameMarkBuddyDrop, nameMarkBuddyFollow, nameMarkBuddyIndexReset, nameMarkBuddyKeepUp, nameMarkBuddyLimbs, nameMarkBuddyMenuOpen, nameMarkBuddyMotion, nameMarkBuddyMoveTo, nameMarkBuddyNoTravel, nameMarkBuddyObstacles, nameMarkBuddyOverhang, nameMarkBuddyQueuePlace, nameMarkBuddyRestore, nameMarkBuddyRide, nameMarkBuddySpots, nameMarkBuddyStepAside, nameMarkBuddyTab, nameMarkBuddyTravel, nameMarkBuddyWay, nameMarkBuddyYoursObstacles, nmb, nmbFollow, queueNameMarkBuddyCheck } = K;
  //: **Another view in the same tab** (INBOX 521, the owner: "the companion
  //: perching needs fixing for many of the library tabs as well as for the
  //: whiteboard and mindmap"). A Library sub-tab, a board opened or closed:
  //: the tab is the same, so nothing asked it to look again, and it stayed on
  //: the window bar the last view left it on, over a control the new one put
  //: under it (perchall.js). Now a view shown or hidden in the tab, or a
  //: sub-tab pressed, is a look at once for controls and a new perch on its
  //: next beat.
  const NMB_VIEWS = ".library-view-section, [role='tabpanel'], #wb-canvas-view, #wb-boards-landing";
  function nameMarkBuddyViewChanged() {
    if (!document.getElementById("nm-buddy") || nmb.pinned) return;
    nameMarkBuddyIndexReset();
    nmb.fresh = true;
    queueNameMarkBuddyCheck();
    nameMarkBuddyQueuePlace();
  }
  const NMB_NOT_CONTENT = "#nm-buddy, .cm-editor, [contenteditable]:not([contenteditable='false'])";
  const nmbContentMoved = (r) => r.type === "childList" && !r.target.closest?.(NMB_NOT_CONTENT)
    && [...r.addedNodes, ...r.removedNodes].some((n) => n.nodeType === 1) && !r.target.closest?.(".tab-page.hidden");
  //: L-general-671: a key in a 190k-character document wrote the page, so the look's "clear a moment ago" guard and the glued
  //: poll's skip both read every keystroke as a page that changed, and each look scanned again (472 ms of 7.4 s at 4x).
  const nmbContentWrite = (r) => (r.type === "attributes" ? !r.target.closest?.(NMB_NOT_CONTENT) : nmbContentMoved(r));
  let nmbContentLook = 0;
  let nmbContentLookAt = 0;
  function nameMarkBuddyContentLook() {
    if (nmbContentLook || !document.getElementById("nm-buddy") || nmb.pinned) return;
    nmbContentLook = setTimeout(() => {
      nmbContentLook = 0;
      nmbContentLookAt = Date.now();
      queueNameMarkBuddyCheck();
    }, Math.max(0, nmbContentLookAt + 300 - Date.now()));
  }
  if (globalThis.MutationObserver) {
    //: Of what is put straight into the page's body or taken out (menus, toasts), only a notice is something to keep clear of
    //: (`nameMarkBuddyStrips`): it is in no page.
    const notice = (node) => node.classList?.contains("notice");
    const beside = (r) => r.target === document.body && ![...r.addedNodes, ...r.removedNodes].some(notice);
    const views = new MutationObserver((all) => {
      const records = all.filter((r) => !beside(r));
      if (!records.length) return;
      //: The tab's controls are measured again on the next look (`nmb.covers`),
      //: after a frame that has drawn this change (`nmb.afterClean`).
      nmb.covers = null;
      if (nmb.flight) nmb.warmCovers();
      nmb.pageAt = performance.now();
      if (records.some(nmbContentWrite)) nmb.contentAt = nmb.pageAt;
      //: **Content added or removed moves controls under a perched figure** (perchall.js "content grew": a list filled a
      //: scrolling section, so no size changed and no size observer fired; a card title slid under the companion on the status
      //: bar and was found only on the next beat, 5s later). A look is queued for it, at most one in 300 ms (the throttle
      //: keeps a streaming list to a few looks a second); the figure's own nodes are not content. Nor is an editor's
      //: text (L-general-671): CodeMirror redraws its lines and cursor on every key, so a 190k-character document typed
      //: in took a full look (a box per control) every 300 ms at 4x; an editor that grows is the size observer's. A count
      //: or status rewritten as text is a typed character too, and a hidden tab's build is under nothing.
      if (records.some(nmbContentMoved)) {
        nmb.grewAt = nmb.pageAt;
        nameMarkBuddyContentLook();
      }
      for (const r of records) {
        const el = r.target;
        //: A typed character (INBOX 1766) dirties the page like a node does; it is not a view changing.
        if (r.type === "characterData") continue;
        if (r.type !== "attributes" || el.classList.contains("tab-page") || !el.matches(NMB_VIEWS)) continue;
        if (/(^|\s)hidden(\s|$)/.test(r.oldValue || "") !== el.classList.contains("hidden")) return nameMarkBuddyViewChanged();
      }
    });
    const watch = () => {
      for (const page of document.querySelectorAll(".tab-page")) views.observe(page, { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "hidden"], attributeOldValue: true, characterData: true });
      views.observe(document.body, { childList: true });
    };
    onDomReady(watch);
  }
  document.addEventListener("click", (event) => {
    if (event.target?.closest?.(".tab-page [role='tab']")) setTimeout(nameMarkBuddyViewChanged, 300);
  }, { passive: true });

  //: **It lives in a room, and a page change does not move it** (INBOX 1673,
  //: the owner: the companion "teleports and appears and disappears all over
  //: my screen" when moving quickly between pages; "it should stay on other
  //: parts or other screens for longer ... like a house cat that is there but
  //: has a mind of its own"; before that INBOX 430, which had it follow after
  //: 1.3 to 2.5 seconds). A tab switch hides it with the tab it is on, as an
  //: object on that page is hidden, and coming back shows it again in the same
  //: place. Nothing follows you: it comes over by itself only through its mind
  //: (`NMB_MIND.move`, from the tick), minutes later, and walks in
  //: (`nameMarkBuddyWalkEnter`). A bar or a hang is the window's, so a cat on
  //: one is on every page. Pinned on every page, it is on every tab, and stays.
  //: **No pointer while it finds its place on the new page** (deepflows SHARD 6 at 390: the hang over the top bar
  //: sat on Ask, Capture and Agent mode for 1.2 to 4 s after a switch, and its handle, back since the face took the
  //: pointer again, answered every tap there). `data-nmb-hush` (characters-lazy.css) is set on the switch and lifted
  //: once nothing is walking, poofing or fading in and its box clears the page's controls: at least 1 s on, 6 s at most.
  function nameMarkBuddyHush(buddy) {
    buddy.setAttribute("data-nmb-hush", "");
    const t0 = performance.now();
    const moving = () => buddy.matches(".nmb-poofing, .nmb-walking, .nmb-easing, .nmb-fitting, .nmb-away") || ["running", "paused"].includes(nmb.anim?.playState);
    const covers = () => Number.isFinite(nmb.x) && K.nameMarkBuddyHits(nmb.x, nmb.y, nmb.pose, K.nameMarkBuddyObstacles(K.nameMarkBuddyTab()), nmb.legs);
    clearTimeout(nmb.hushTimer);
    //: Its boxes are read after the frame's layout (`nmb.afterLayout`, L-ui-modernisation-367: 3 ms forced at 4x on
    //: a Library press, read in the timer); a newer hush owns the attribute, so an older look already queued stops.
    const own = (nmb.hush = {});
    const poll = () => {
      if (nmb.hush !== own) return;
      const age = performance.now() - t0;
      if (age < 6000 && (age < 1000 || moving() || nmb.checkFrame || covers())) {
        nmb.hushTimer = setTimeout(nmb.afterLayout, 400, poll);
        return;
      }
      buddy.removeAttribute("data-nmb-hush");
    };
    nmb.hushTimer = setTimeout(nmb.afterLayout, 400, poll);
  }
  function nameMarkBuddyTabChanged() {
    nameMarkBuddyIndexReset();
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || nmb.visit) return;
    if (!nmb.pinned) nameMarkBuddyHush(buddy);
    for (const timer of nmb.settle) clearTimeout(timer);
    //: Any change of page is you moving about: it is never followed for 45 seconds after.
    nmb.userMovedAt = Date.now();
    if (nmb.pinned) {
      nameMarkBuddyFollow();
      return;
    }
    const tab = nameMarkBuddyTab();
    //: Not placed yet (built a moment ago, still settling): it comes in on
    //: the tab that is shown, once that has settled.
    if (!Number.isFinite(nmb.x)) {
      nmb.away = true;
      buddy.classList.add("nmb-away");
      nameMarkBuddyAppear(buddy);
      return;
    }
    //: Out for a while (`nameMarkBuddyAfield`): it stays out, whatever page you are on.
    if (nmb.afield) return;
    if (!nmb.tab || tab === nmb.tab) {
      nmb.lonelyTouch(false);
      const was = nmb.absent;
      nmb.away = false;
      nmb.absent = false;
      buddy.classList.remove("nmb-away");
      //: Not a read inside the tab press (INBOX 1667: `nameMarkBuddyFollow` 229 to 485ms of forced layout
      //: at 4x, billed to the click): the follow loop looks once the arriving page has settled.
      nameMarkBuddyKeepUp(600);
      if (!nmb.tab) nameMarkBuddyQueuePlace();
      //: One look that its perch is still there, once the page has settled.
      if (was) {
        clearTimeout(nmbFollow.recheck);
        nmbFollow.recheck = setTimeout(queueNameMarkBuddyCheck, 300);
      }
      return;
    }
    //: A bar, a hang or the window's own corner is the window's and goes on over the new page's controls: the same look
    //: that its perch is clear (companion dive 1107: New note covered 6.1 s, Attach 7 s on a phone).
    if (["bar", "hang", "corner"].includes(nmb.perch) && !nmb.away) {
      nmb.tab = tab;
      //: This page's words are under it as a scroll's would be: that look asks about them too (L-general-3763).
      nmb.wordsAt = -1;
      //: Unless this tab has a spot of yours kept for it (L-general-76: after a reload it stayed on the
      //: dashboard's bar and Notes' kept perch was never taken, 2 runs of 3 at 1280x720): it goes there.
      //: Either way it looks again once there (companion dive 1107).
      if (nameMarkBuddySpots()[tab]) nameMarkBuddyQueuePlace();
      else nameMarkBuddyFollow();
      clearTimeout(nmbFollow.recheck);
      nmbFollow.recheck = setTimeout(queueNameMarkBuddyCheck, 300);
      return;
    }
    if (!nmb.mind) ensureModule("companionMenu");
    nmb.lonelyTouch(true);
    //: A far move in flight goes with it, its ball or bubble too.
    nmb.travelCut?.();
    nmb.away = true;
    if (!nmb.absent) nmb.absentAt = Date.now();
    nmb.absent = true;
    buddy.classList.add("nmb-away");
    nmb.cameFrom = nameMarkBuddyTabSide(nmb.tab, tab);
    if (!nmb.timer) nameMarkBuddySchedule();
  }

  //: **In from the side of the tab it left** (INBOX 455 (2): "moving across
  //: different ... tab(s)"): the tab bar is a row, so a tab to the right of
  //: the one it was on is reached by coming in from the left, and back again
  //: from the right. -1 the left, 1 the right, 0 when it cannot tell.
  function nameMarkBuddyTabSide(from, to) {
    const order = [...document.querySelectorAll("#tab-bar button[data-tab]")].map((b) => b.dataset.tab);
    const at = (tab) => order.indexOf(tab === "documents" ? "library" : tab);
    const a = at(from);
    const b = at(to);
    return a < 0 || b < 0 || a === b ? 0 : a < b ? -1 : 1;
  }

  //: Where it goes on `tab`: your spot for it, the spot for every page, or
  //: the best free perch. `placeNameMarkBuddy`'s choice, without the move.
  function nameMarkBuddyNextSpot(tab, near = null) {
    const obstacles = nameMarkBuddyObstacles(tab);
    const spots = nameMarkBuddySpots();
    if (spots["*"] && !spots[tab]) {
      let pinned = nameMarkBuddyRestore(spots["*"]);
      if (pinned && pinned.pose === "float") pinned = nameMarkBuddyDrop(pinned.x, pinned.y);
      if (pinned) return { ...pinned, kind: "pinned" };
    }
    //: A kept place in open air (an older save, or one whose panel is gone) is
    //: dropped from there to the perch under or near it, never restored as a float (INBOX 1640).
    let restored = spots[tab] ? nameMarkBuddyRestore(spots[tab]) : null;
    if (restored && restored.pose === "float") restored = nameMarkBuddyDrop(restored.x, restored.y);
    //: The controls the look found under the drawn face count for the chooser's pick as well as for a kept spot (L-general-117).
    const fb = nmb.faceBoxes;
    const extra = fb && fb.tab === tab && fb.key === `${innerWidth}x${innerHeight}` && performance.now() - fb.at < NMB_FACE_BOXES_MS ? fb.boxes : [];
    const all = [...obstacles, ...extra];
    if (!restored) {
      const kept = near ? null : nameMarkBuddyTabPick(tab, all);
      return kept || nameMarkBuddyKeepPick(tab, nameMarkBuddyChoose(tab, all, near));
    }
    //: **Your spot is judged by what the look judges** (L-general-113, the owner: the companion "stuck moving a little left to right ... getting larger
    //: and then smaller"). The look (`nameMarkBuddyCheck`) also counts a control found under the drawn face (the chat box under a seated figure) and
    //: keeps its box in `nmb.faceBoxes`; the beat judged the spot by the kept boxes alone, called it clear, put it back where the look had just
    //: moved it from, and the two went on for ever (28 to 33ms a look, 5 looks a second). The kept boxes count here too, and a spot with no
    //: clear place along its edge is not rested on over a control: it is kept (it comes back when the page lets it) and the chooser takes the cat.
    const yours = [...nameMarkBuddyYoursObstacles(obstacles, restored), ...extra];
    const aside = nameMarkBuddyStepAside(restored, yours);
    return K.nameMarkBuddyHits(aside.x, aside.y, aside.pose, yours, aside.legs) ? nameMarkBuddyChoose(tab, all, near) : aside;
  }
  //: **A tab's pick is kept for the tab** (L-general-1786, measured at 4x CPU: the looks tripled a tab switch's style and script
  //: cost). The window's perch had a control under the face on Library, the chooser ran there (145 to 964 ms), and on the next
  //: tab the cat went back: every switch chose afresh. The pick is kept per tab, window size and size setting, and taken again
  //: while its edge is where it was and it covers nothing: one hit test and one words test instead of a search. A pick over
  //: words (the last resort) is never kept, so the chooser tries again for better.
  function nameMarkBuddyTabPick(tab, obstacles) {
    const memo = nmb.tabPicks?.[tab];
    if (!memo || memo.key !== `${innerWidth}x${innerHeight}@${nmb.scale || 1}`) return null;
    const spot = memo.spot;
    const edge = spot.edge;
    if (!edge?.el?.isConnected) return null;
    const box = edge.el.getBoundingClientRect();
    if (Math.abs((edge.type === "under" ? box.bottom : box.top) - (edge.type === "side" ? edge.top : edge.y)) > 1) return null;
    const saved = nmb.scale;
    if (spot.fit) nmb.scale = spot.fit;
    try {
      if (K.nameMarkBuddyHits(spot.x, spot.y, spot.pose, obstacles, spot.legs)) return null;
      if (K.nameMarkBuddyWordsUnder(spot.x, spot.y, spot.pose, spot.legs) > K.NMB_WORDS_PX) return null;
    } finally {
      nmb.scale = saved;
    }
    return spot;
  }
  function nameMarkBuddyKeepPick(tab, spot) {
    if (spot && !spot.words && spot.edge) (nmb.tabPicks ||= {})[tab] = { key: `${innerWidth}x${innerHeight}@${nmb.scale || 1}`, spot };
    return spot;
  }

  //: The person has stayed: it takes its place on this tab out of sight and
  //: then comes in.
  //: **Not behind the curtain** (INBOX 577): while the boot splash, the lock
  //: screen or the opening curtain (`revealShell`, app.js) is over the page,
  //: the page under it is still filling in and nobody can see it come in.
  //: It used to play its whole entrance there, under the lock screen, and
  //: then simply be there, full size, the moment the lock lifted. It waits,
  //: and comes in once the shell has risen, as one more beat of the same
  //: sequence rather than a second one racing it.
  function nameMarkBuddyCurtained() {
    if (document.getElementById("boot-splash")) return true;
    if (document.documentElement.classList.contains("shell-curtain")) return true;
    const lock = document.getElementById("lock-overlay");
    return Boolean(lock && !lock.classList.contains("hidden") && lock.dataset.mode !== "prompt");
  }

  //: **In, on foot or at boot.** Boot and the first placement come in as they
  //: always did (`nameMarkBuddyEnter`, the quiet way); `walk` is its own mind
  //: bringing it over to where you are (`nameMarkBuddyMind`) or back from being
  //: out: it enters from the edge it came by and walks, never fades into place
  //: (`nameMarkBuddyWalkEnter`). The timer is the curtain's and the menu's
  //: retry only; nothing here follows a tab switch (INBOX 1673).
  function nameMarkBuddyAppear(buddy, walk = false) {
    nmb.appearTimer = 0;
    if (!buddy.isConnected || !nmb.away) return;
    if (nameMarkBuddyCurtained()) {
      nmb.appearTimer = setTimeout(() => nameMarkBuddyAppear(buddy, walk), 250);
      return;
    }
    if (document.hidden || nameMarkBuddyMenuOpen() || buddy.classList.contains("nm-buddy-dragging")) {
      nmb.appearTimer = setTimeout(() => nameMarkBuddyAppear(buddy, walk), 800);
      return;
    }
    const tab = nameMarkBuddyTab();
    nameMarkBuddySettle(tab, (spot) => {
      if (!buddy.isConnected || !nmb.away) return;
      //: The page changed while it settled (a tab pressed just after sign-in): it chooses there, or it stayed hidden for minutes.
      if (nameMarkBuddyTab() !== tab) return nameMarkBuddyAppear(buddy, walk);
      nmb.tab = tab;
      nameMarkBuddyMoveTo(buddy, spot, true);
      nmb.away = false;
      nmb.absent = false;
      nmb.owed = "";
      //: Back on a window-level perch (the order above): a visit it left with its page is over.
      nmb.home = null;
      if (nmb.afield) nmb.lastAfield = Date.now();
      nmb.afield = null;
      //: It has come to you: no longer lonely, and a new temper for the next while.
      nmb.lonely = 0;
      nmb.lonelyTouch(false);
      nmb.temper = { whim: Math.random(), stay: 0.9 + Math.random() * 0.7 };
      buddy.classList.remove("nmb-away");
      nmb.enteredBy = walk ? nameMarkBuddyWalkEnter(buddy, spot) : nameMarkBuddyEnter(buddy, spot);
      nameMarkBuddyAloft();
    });
  }

  //: **Its own mind's way in: a walk you can see** (INBOX 1673: "it just needs
  //: to do it smoothly and in a way that the user will look over"). From the
  //: edge window it came by, or down from the top bar, or up over the bottom
  //: one, paced 90 to 170 px a second and never under 1.2 s (`NMB_MIND.walkMs`);
  //: faded up only while it is off the window or in its first 100px. With no
  //: motion to draw (reduced motion), one 400ms crossfade where it stands.
  function nameMarkBuddyWalkEnter(buddy, spot) {
    nmb.unlockDrop = false;
    if (typeof buddy.animate !== "function" || nameMarkBuddyMotion().mode === "still") return "";
    if (nameMarkBuddyNoTravel()) {
      nmb.anim?.cancel();
      nmb.anim = buddy.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 400, easing: NMB_CURVE.out });
      nmb.anim.onfinish = null;
      return "fade";
    }
    return nameMarkBuddyEnter(buddy, spot, true);
  }

  //: **Its own mind, at the tick** (INBOX 1673; `NMB_MIND.move`, companion-menu.js, decides).
  //: The only way it relocates on its own: to where you are after a few minutes
  //: of being apart, a stroll when bored, out for a while and back. Everything
  //: that reads the page waits for a decision. Never in the middle of anything.
  function nameMarkBuddyMind(buddy) {
    const mind = nmb.mind;
    if (!mind?.move) {
      //: Lazy: asked for here too, since a cat hidden with its page never reaches the call at the end of the tick.
      ensureModule("companionMenu");
      return false;
    }
    if (!Number.isFinite(nmb.x)) return false;
    const now = Date.now();
    const away = nmb.away;
    const blocked = nmb.pinned || nmb.visit || nmb.flight || nmb.grabbed || nmb.perch === "errand" || nmb.readingErrand || nmb.leaving
      || nameMarkBuddyMenuOpen() || nameMarkBuddyBehindCover() || nameMarkBuddyCurtained() || nmb.appearTimer
      || buddy.classList.contains("nm-buddy-dragging") || buddy.classList.contains("nmb-walking") || buddy.classList.contains("nmb-think")
      || (!away && !!nmb.act);
    nmb.lonelyTouch();
    const held = !!nmb.glue?.held;
    const roomSeen = !away && !nmb.outOfSight && !held;
    const { energy, sociability } = nmb.mood;
    const scrolled = nameMarkBuddyScrollAgo();
    //: You are settled when you have not changed page for 45 seconds and are not scrolling.
    const moved = Math.max(nmb.userMovedAt || 0, scrolled < 12000 ? now - scrolled : 0);
    const decided = mind.move({
      now, settledAt: nmb.settledAt || now, stay: nmb.temper.stay, whim: nmb.temper.whim, lonely: nmb.lonely,
      bored: roomSeen ? K.nameMarkBuddyBoredom(now - (nmb.perchAt || now), energy, sociability, nmb.reading?.mood || "") : 0,
      calm: nameMarkBuddyCalmAllows(now, nmb.loudAt || 0, nmb.loudGap || NMB_LOUD_GAP_MS, nmb.keyAt || 0, scrolled),
      userSettled: now - moved, roomSeen, awake: away || !nameMarkBuddyAsleep(buddy), blocked: !!blocked, idle: now - nmb.lastInput,
      mode: nameMarkBuddyNoTravel() ? "reduced" : "full", actions: nameMarkBuddyActions(),
      afieldOn: !nameMarkBuddyActOff("afield"), comeOn: !nameMarkBuddyActOff("come"), lastAfield: nmb.lastAfield || 0, afield: nmb.afield,
      //: Left behind on a tab's own dock by a page change during a visit it chose (INBOX 1674): it walks back to a window-level perch within about a minute.
      homeSick: away && !!nmb.absent && !nmb.afield, absentMs: now - (nmb.absentAt || now),
    }, Math.random());
    if (decided.kind === "none") return false;
    //: A stroll the board's or the activity switch refuses has not moved it: no count, a new roll next tick.
    if (decided.kind === "stroll") {
      if (!K.nameMarkBuddyWander(now, true)) return false;
      nmb.moveWhy = decided.why;
      nmb.moves = (nmb.moves || 0) + 1;
      return true;
    }
    nmb.moveWhy = decided.why;
    nmb.moves = (nmb.moves || 0) + 1;
    //: A cat asleep in a room you are not in, that misses you, wakes before it comes (nothing else would: a sleeper has no tick).
    if (away && nameMarkBuddyAsleep(buddy)) nameMarkBuddyWake(true);
    if (decided.kind === "return") {
      nameMarkBuddyAppear(buddy, true);
      return true;
    }
    if (decided.kind === "come") {
      if (!away && held) {
        //: Held at the edge of its band, in your sight: on foot to the nearest free perch.
        nameMarkBuddyIndexReset();
        const tab = nameMarkBuddyTab();
        nameMarkBuddyMoveTo(buddy, nameMarkBuddyChoose(tab, nameMarkBuddyObstacles(tab), [nmb.x, nmb.y]));
        return true;
      }
      if (!away) {
        //: Its panel is scrolled out of sight: it is not drawn, and comes in from the window's edge.
        if (nmb.ride) nameMarkBuddyRide(null);
        nmb.away = true;
        nmb.absentAt = Date.now();
        nmb.absent = true;
        buddy.classList.add("nmb-away");
        nmb.cameFrom = 0;
      }
      nameMarkBuddyAppear(buddy, true);
      return true;
    }
    if (decided.kind === "afield") {
      mind.afield(buddy);
      return true;
    }
    return false;
  }

  //: **Its place, once the page has stopped moving under it.** A tab (or the
  //: app, at start) is often still filling in when the companion is due:
  //: cards arrive, a list is drawn, fonts load, and a perch chosen then is
  //: carried away a frame later. So the perch is chosen, the box it stands on
  //: (or the tab's page, for a bar or a pinned place) is read once a frame,
  //: and only when it has not moved for `NMB_SETTLE_QUIET_MS` is `then` given
  //: the perch, chosen again if anything moved. One rect a frame, for at most
  //: `NMB_SETTLE_MAX_MS`; nothing runs once it has come in. A second call
  //: (another tab) replaces the first. The page changed under it: `then` is asked with no perch.
  const NMB_SETTLE_QUIET_MS = 300;
  const NMB_SETTLE_MAX_MS = 2500;
  function nameMarkBuddySettle(tab, then) {
    cancelAnimationFrame(nmb.settleFrame);
    const start = performance.now();
    let spot = null;
    let sig = "";
    let quiet = start;
    let moved = false;
    const read = (s) => {
      const el = s.kind === "pinned" ? null : s.anchor || s.edge?.el || document.getElementById(`tab-${tab}`);
      const box = el?.isConnected ? el.getBoundingClientRect() : null;
      return box ? `${Math.round(box.left)},${Math.round(box.top)},${Math.round(box.width)},${Math.round(box.height)}` : "";
    };
    const choose = () => {
      nameMarkBuddyIndexReset();
      spot = nameMarkBuddyNextSpot(tab);
      sig = read(spot);
      moved = false;
    };
    const look = (now) => {
      nmb.settleFrame = 0;
      if (nameMarkBuddyTab() !== tab) return then(null);
      const again = read(spot);
      if (again !== sig) {
        sig = again;
        quiet = now;
        moved = true;
      }
      if (now - quiet >= NMB_SETTLE_QUIET_MS || now - start >= NMB_SETTLE_MAX_MS) {
        //: And in when the page has a moment to spare: an entrance started
        //: while the app was still booting ran through 56ms frames and
        //: stuttered (measured, a walk-in covering 32px in one sampled frame).
        const go = () => {
          if (nameMarkBuddyTab() !== tab) return then(null);
          if (moved) choose();
          then(spot);
        };
        if (typeof requestIdleCallback === "function") requestIdleCallback(go, { timeout: 600 });
        else go();
        return;
      }
      nmb.settleFrame = requestAnimationFrame(look);
    };
    const begin = () => {
      if (nameMarkBuddyTab() !== tab) return then(null);
      choose();
      quiet = performance.now();
      nmb.settleFrame = requestAnimationFrame(look);
    };
    //: The faces' letters are part of what it measures around.
    //: **After a paint, not inside the caller's task** (INBOX 1657): at boot the first cover-box read paid the
    //: whole page's first layout (97 to 112 ms of a 241 to 315 ms build at 4x CPU); a frame later the paint has laid it out.
    const later = () => afterFrames(() => setTimeout(begin), 1);
    if (document.fonts?.status === "loading") document.fonts.ready.then(later, later);
    else later();
  }

  //: **In by the way that suits where it is going, never a pop** (INBOX
  //: 430: "walk on from the nearest screen edge, climb up from the bottom
  //: bar, climb down from the top bar to hang, or a soft materialise (a
  //: starlight shimmer resolving into it)"). Each is the host's `translate`
  //: and the character's `opacity`, the compositor's. With reduced motion it
  //: fades in where it is.
  //:
  //: **It comes in at its own size** (INBOX 577, the owner: "when loading
  //: into the app, the companion or atlas's head goes large then small then
  //: large again then settles on the normal size"). That was the landing
  //: squash (`nameMarkBuddySquash`: 1.06, 0.97, 1, 1.07, 0.98, 1 across)
  //: played on every way in, and the materialise's growth from half size:
  //: the first thing anyone saw of it was its size changing. An entrance
  //: moves it and fades it; a squash belongs to a hop between two perches it
  //: was already seen on. `scratchpad/ui-sweeps/smooth1005-boot.js`: the
  //: head's box moved 46% after it first showed, now under 2%.
  function nameMarkBuddyEnter(buddy, spot, visit = false) {
    if (typeof buddy.animate !== "function") return "";
    nmb.anim?.cancel();
    nmb.hopAnim?.cancel();
    nmb.movedAt = Date.now();
    const char = buddy.querySelector(".nm-buddy-char");
    //: Asleep, it is carried in, not walked: a slow fade where it lies.
    if (nameMarkBuddyAsleep(buddy)) {
      nmb.anim = buddy.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 700, easing: NMB_CURVE.inOut });
      nmb.anim.onfinish = null;
      return "asleep";
    }
    if (nameMarkBuddyNoTravel()) {
      nmb.anim = buddy.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300, easing: NMB_CURVE.out });
      nmb.anim.onfinish = null;
      return "fade";
    }
    const x = nmb.x;
    const y = nmb.y;
    const edge = 150;
    //: **The first entrance after an unlock is a drop** (INBOX 707, the owner:
    //: "when loading the app after login, the companion just appears with no
    //: animation"). Measured at 1440x900 after the lock lifted: the usual
    //: starlight entrance went from invisible to opaque in 250ms over a 14px
    //: drift, which read as appearing. This one is once per page load (the
    //: unlock is the page's), 640ms: down 56px onto its perch, faded up over
    //: the first 40%, a small give at the bottom and settled at rest, so it
    //: ends where it stands with no jump. A tab switch never plays it: the
    //: flag is spent; hanging and bar perches already come out of their bar.
    //: Under Avatar animation off and reduced motion the fade above ran first.
    const hangs = spot.kind === "hang" || spot.pose === "hang" || spot.kind === "bar" || y + NMB_H > innerHeight - 110;
    if (nmb.unlockDrop && !hangs && !visit) {
      nmb.unlockDrop = false;
      nmb.lastEnter = "drop";
      buddy.dataset.route = "enter-drop";
      nmb.anim = buddy.animate(
        [{ translate: "0px -56px", opacity: 0 }, { opacity: 1, offset: 0.4 }, { translate: "0px 5px", opacity: 1, offset: 0.78 }, { translate: "0px 0px", opacity: 1 }],
        { duration: 640, easing: NMB_CURVE.glide },
      );
      nmb.hopAnim = null;
      nameMarkBuddyLimbs(buddy, "float", 640);
      return "drop";
    }
    const unlockFirst = nmb.unlockDrop;
    nmb.unlockDrop = false;
    //: The side it comes from: the tab it left (`nameMarkBuddyTabSide`), or
    //: the nearer edge. Near that side it walks on; further in, it glides in
    //: from it; nearer the other side than that, it materialises.
    const side = nmb.cameFrom || 0;
    nmb.cameFrom = 0;
    const fromLeft = side ? side < 0 : x < innerWidth / 2;
    const reach = fromLeft ? x : innerWidth - x - NMB_W;
    //: Quiet unless chosen (INBOX 1463); the first way in after an unlock
    //: out of a bar is its own, and short (a climb out of the bar it holds).
    if (!visit && !nameMarkBuddyShowy() && !(unlockFirst && hangs)) return K.nameMarkBuddyQuietEnter(buddy, spot.pose, fromLeft, reach);
    //: **Not the same way twice** (INBOX 501, the owner: "it just kinda
    //: appears and there is no smooth or creative animation for it to
    //: happen, or even differences on how it gets there"). The same perch
    //: chose the same entrance every time: on the dashboard, hanging from
    //: the top bar, the climb down five times in five (companionarrive.js).
    //: Each place now has the ways that suit it, and the one it used last is
    //: left out when there is another: hanging, down from the bar or
    //: gathering out of starlight; on the bottom bar, up over it or
    //: gathering; near a side, walking on, gliding in or gathering; further
    //: in, gliding in from the side it came from or gathering.
    //: **And two more ways in** (Brief 88, the owner: "screen entries"):
    //: dropping in from above the window onto its perch (Atlas drifts down
    //: instead, swaying, as it floats), and tumbling in from the nearer side
    //: in a roll and a bounce. Three ways or more wherever it stands; one
    //: hanging under a bar keeps its two, since nothing falls up under a bar.
    let ways;
    if (spot.kind === "hang" || spot.pose === "hang") ways = ["down", "materialise"];
    else if (spot.kind === "bar" || y + NMB_H > innerHeight - 110) ways = ["up", "materialise", "tumble"];
    else if (reach < edge) ways = ["walk", "glide", "materialise", "tumble"];
    else if (reach < innerWidth * 0.5) ways = ["glide", "materialise", "fall"];
    else ways = ["materialise", "fall"];
    //: Its own mind's visit (`nameMarkBuddyWalkEnter`, INBOX 1673) is always a path you can see: down from the top bar, up over the bottom one, or on foot from the side.
    if (visit) ways = spot.kind === "hang" || spot.pose === "hang" ? ["down"] : spot.kind === "bar" || y + NMB_H > innerHeight - 110 ? ["up"] : ["walk"];
    const fresh = ways.filter((w) => w !== nmb.lastEnter);
    const pick = fresh.length ? fresh : ways;
    //: The first entrance of an unlock is never the bare fade: a hanging one climbs down, one on a bar climbs up.
    const how = unlockFirst ? ways[0] : pick[Math.floor(Math.random() * pick.length)];
    nmb.lastEnter = how;
    buddy.dataset.route = `enter-${how}`;
    if (how === "glide") {
      const dx = fromLeft ? -(x + NMB_W + 12) : innerWidth - x + 12;
      //: In at speed and slowing to its place, under 30px a frame as it
      //: shows (companionroutes.js: 46 on a steeper curve).
      const duration = Math.round(Math.min(1100, 480 + Math.abs(dx) * 0.7));
      const way = dx > 0 ? -1 : 1;
      nameMarkBuddyWay(buddy, String(way));
      nmb.anim = buddy.animate([{ translate: `${dx}px 0px`, opacity: 0 }, { opacity: 1, offset: 0.25 }, { translate: "0px 0px", opacity: 1 }], { duration, easing: NMB_CURVE.glide });
      nmb.hopAnim = char?.animate([
        { rotate: `${way * 10}deg`, translate: "0px -3px" }, { rotate: `${way * 10}deg`, translate: "0px -3px", offset: 0.6 },
        { rotate: `${-way * 3}deg`, translate: "0px 0px", offset: 0.88 }, { rotate: "0deg" },
      ], { duration, easing: NMB_CURVE.inOut }) || null;
      nameMarkBuddyLimbs(buddy, "glide", duration, 0, way);
      return how;
    }
    if (how === "walk") {
      const dx = fromLeft ? -(x + NMB_W + 12) : innerWidth - x + 12;
      //: Faded up over its first third as it comes past the edge: shown by
      //: the class alone, it went from 0 to 0.95 in two frames.
      //: A visit is paced like a stroll and faded up only off the window or in its first 100px.
      if (visit) K.nameMarkBuddyWalkIn(buddy, dx, nmb.mind?.walkMs(Math.abs(dx), Math.random()) || 3000, Math.min(0.35, (NMB_W + 112) / Math.abs(dx)));
      else K.nameMarkBuddyWalkIn(buddy, dx, Math.round(Math.min(1500, 520 + Math.abs(dx) * 1.1)), 0.35);
      return how;
    }
    if (how === "fall") {
      //: From just above the window, under gravity (an ease-in), a squash on
      //: landing and one small bounce; Atlas drifts down, slower, swaying.
      const atlas = nameMarkBuddyHasAtlas(buddy);
      const dy = -(y + NMB_H + 16);
      const duration = Math.round(Math.min(atlas ? 1500 : 1000, (atlas ? 700 : 420) + Math.abs(dy) * (atlas ? 1.1 : 0.6)));
      const hit = atlas ? 0.86 : 0.7;
      nmb.anim = buddy.animate(atlas ? [
        { translate: `0px ${dy}px`, easing: NMB_CURVE.hop },
        { translate: "0px 3px", offset: hit, easing: NMB_CURVE.inOut },
        { translate: "0px 0px" },
      ] : [
        { translate: `0px ${dy}px`, easing: NMB_CURVE.fall },
        { translate: "0px 0px", offset: hit, easing: NMB_CURVE.rise },
        { translate: "0px -9px", offset: 0.83, easing: NMB_CURVE.fall },
        { translate: "0px 0px" },
      ], { duration });
      const sway = Math.random() < 0.5 ? -1 : 1;
      nmb.hopAnim = atlas ? char?.animate([
        { rotate: `${sway * 8}deg` }, { rotate: `${-sway * 6}deg`, offset: 0.35 }, { rotate: `${sway * 4}deg`, offset: 0.65 }, { rotate: "0deg" },
      ], { duration, easing: NMB_CURVE.inOut }) || null : null;
      nameMarkBuddyLimbs(buddy, atlas ? "float" : "leap", duration, 0, sway);
      return how;
    }
    if (how === "tumble") {
      //: In from the nearer side in a roll, a bounce, and onto its feet.
      const dx = fromLeft ? -(x + NMB_W + 12) : innerWidth - x + 12;
      const way = dx > 0 ? -1 : 1;
      const duration = Math.round(Math.min(1200, 620 + Math.abs(dx) * 0.6));
      nameMarkBuddyWay(buddy, String(way));
      nmb.anim = buddy.animate([
        { translate: `${dx}px -46px`, easing: NMB_CURVE.swing },
        { translate: `${Math.round(dx * 0.35)}px 0px`, offset: 0.5, easing: NMB_CURVE.launch },
        { translate: `${Math.round(dx * 0.12)}px -14px`, offset: 0.72, easing: NMB_CURVE.apex },
        { translate: "0px 0px" },
      ], { duration });
      nmb.hopAnim = char?.animate([
        { rotate: `${-way * 360}deg`, transformOrigin: "center", easing: NMB_CURVE.swing }, { rotate: `${-way * 20}deg`, transformOrigin: "center", offset: 0.5 }, // the figure (not the scaled face, L89) about its middle: about its feet it went under its line
        { rotate: `${way * 6}deg`, offset: 0.85 }, { rotate: "0deg" },
      ], { duration, easing: NMB_CURVE.out }) || null;
      nameMarkBuddyLimbs(buddy, "leap", duration, 0, way);
      return how;
    }
    if (how === "down" || how === "up") {
      //: Down from the top bar, arms first, and a small give at the grip;
      //: up over the bottom bar, a heave and a settle.
      //: **Out from behind the edge, not drawn over it** (the owner,
      //: 2026-09-27, of it coming in "in front of the top bar"): the part of
      //: it still beyond the edge of its own place (above it coming down,
      //: below it coming up) is clipped, so it is seen coming out of the bar
      //: rather than sliding over it. The clip is worked out for each
      //: keyframe's own offset, so it holds still on screen while the figure
      //: moves through it, and ends past the drawing's reach
      //: (`nameMarkBuddyOverhang`), so nothing is cut when it lets go.
      const from = how === "down" ? -Math.round(NMB_H * 0.8) : Math.round(NMB_H * 0.7);
      const duration = visit ? 1400 : 720;
      const over = nameMarkBuddyOverhang();
      const pad = Math.max(over.left, over.right) + 40;
      const clip = (t) => how === "down"
        ? `inset(${-over.top - t}px -${pad}px -${over.bottom + pad}px -${pad}px)`
        : `inset(-${over.top + pad}px -${pad}px ${t - over.bottom}px -${pad}px)`;
      const at = (t, frame) => ({ translate: `0px ${t}px`, clipPath: clip(t), ...frame });
      nmb.anim = buddy.animate([
        at(from, { opacity: 0 }),
        //: Faded up over its first half (INBOX 501): over a third, 216ms,
        //: it read as appearing rather than climbing out.
        at(Math.round(from * 0.35), { opacity: 1, offset: 0.5 }),
        at(how === "down" ? 4 : -5, { offset: 0.78 }),
        at(0, {}),
      ], { duration, easing: NMB_CURVE.inOut });
      //: Hand over hand (INBOX 469), until it is out and standing.
      nameMarkBuddyTravel(buddy, "climb", Math.round(duration * 0.78), "");
      return how;
    }
    //: Starlight gathering into it: the stars first, then the figure
    //: resolving out of them and drifting down the last few pixels onto its
    //: perch (the owner: it "came back with barely an entrance"; a fade in
    //: place read as a pop). At its own size throughout: it used to grow from
    //: half size past its own and back (0.5, 1.06, 1).
    nameMarkBuddyBurst(buddy, 0, 0, 0);
    nmb.anim = buddy.animate([{ opacity: 0, translate: "0px -14px" }, { opacity: 0, translate: "0px -14px", offset: 0.18 }, { opacity: 1, offset: 0.6 }, { opacity: 1, translate: "0px 0px" }], { duration: 820, easing: NMB_CURVE.out });
    nmb.hopAnim = null;
    nameMarkBuddyLimbs(buddy, "float", 820);
    return how;
  }
  Object.assign(K, { nameMarkBuddyAppear, nameMarkBuddyCurtained, nameMarkBuddyMind, nameMarkBuddyNextSpot });
  Object.assign(window, { nameMarkBuddyEnter, nameMarkBuddyTabChanged });
})();
