// companion-settings.js: what a person does to the companion on purpose, moved out
// of avatars.js on 2026-11-01 (audit AI23): the Settings controls (Your look,
// Your own character, what it does and how showy), Show or hide, Call back and
// the face repaint after a Look change. None of it is needed for the companion
// to appear, so it is the `companionSettings` bundle in lazy-entries.js: that
// bundle lists the characters first (`CHARACTER_DEPENDENTS`), and boot carries
// stand-ins for the names other files call (`installStandIns`), so a call
// before the file is in waits for it and then runs, in order. Not wrapped, like
// companion-menu.js: the tests that read the companion's code read it as one.

(() => {
  function nameMarkBuddyKeepCustom(custom) {
    nameMarkBuddyCustomReset();
    try {
      prefs.set("avatar-buddy-custom", JSON.stringify({ name: custom.name, style: custom.style }));
    } catch (e) {
      // Kept for this visit only.
    }
    if (document.getElementById("nm-buddy")) syncNameMarkBuddy();
  }

  //: Every generated face on the page drawn again (a change of Face looks):
  //: every size read first, then every face replaced, so it costs one layout.
  function nameMarkRepaintAll() {
    const faces = [...document.querySelectorAll(".name-mark[data-nm-seed]:not(.nm-atlas)")].filter((el) => !el.closest("#nm-buddy"));
    const sizes = faces.map((el) => Math.round(el.getBoundingClientRect().width) || 20);
    faces.forEach((el, i) => el.replaceWith(nameMark(el.dataset.nmSeed, sizes[i])));
    repaintOwnFace();
  }

  function repaintOwnFace() {
    if (typeof paintUserMarks === "function") paintUserMarks();
    const buddy = document.getElementById("nm-buddy");
    if (buddy) {
      delete buddy.dataset.seed;
      syncNameMarkBuddy();
    }
    if (typeof paintDashEmblem === "function") paintDashEmblem();
  }

  //: Skin and hair colour: the real tones as swatches, named, Automatic among them. The row keeps the `id`,
  //: `data-part` and `value` a select had, so what fills and reads the parts is unchanged.
  async function nameMarkToneRow(row, key, label, tones, autoLabel, read, write, id) {
    if (!(await ensureModule("categories"))) return;
    const group = swatchPicker({
      label,
      value: read()[key] || null,
      palette: tones,
      none: autoLabel,
      custom: true,
      judge: { kind: "mark", mode: "both" },
      onChoose: (value) => write({ ...read(), [key]: value || "" }),
    });
    group.id = id;
    group.dataset.part = key;
    Object.assign(group.style, { display: "flex", flexWrap: "wrap" });
    Object.defineProperty(group, "value", {
      get: () => read()[key] || "",
      set: (value) => {
        //: A colour of one's own with no swatch yet (a look kept elsewhere): the row is built again around it.
        if (hexRgb.six(value) && ![...group.children].some((radio) => radio.getAttribute("aria-label") === value)) {
          group.remove();
          nameMarkToneRow(row, key, label, tones, autoLabel, read, write, id);
          return;
        }
        const want = swatchPicker.colourName(value || null, autoLabel);
        for (const radio of group.children) {
          const on = radio.getAttribute("aria-label") === want;
          radio.setAttribute("aria-checked", String(on));
          radio.tabIndex = on ? 0 : -1;
        }
      },
    });
    row.append(group);
  }

  //: The part pickers, one select per part, for Your look and for your own
  //: companion alike: `read` gives the style as it is, `write` keeps a
  //: changed one.
  function nameMarkLookPickers(host, prefix, autoLabel, read, write) {
    let under = "";
    for (const [key, label, options, group, tones] of PROFILE_LOOK_PARTS) {
      if (group !== under) host.appendChild(Object.assign(document.createElement("h4"), { className: "profile-look-group", textContent: group }));
      under = group;
      const row = document.createElement(tones ? "div" : "label");
      row.className = "profile-look-part";
      row.dataset.lookPart = key;
      const text = document.createElement("span");
      text.className = "muted";
      text.textContent = label;
      if (tones) {
        row.classList.add("profile-look-tones");
        //: The tones take a row of their own; set here so start-up CSS does not grow for a settings page.
        row.style.gridColumn = "1 / -1";
        row.append(text);
        host.appendChild(row);
        nameMarkToneRow(row, key, label, tones(), autoLabel, read, write, `${prefix}${key}`);
        continue;
      }
      const select = document.createElement("select");
      select.className = "small-select";
      select.id = `${prefix}${key}`;
      select.dataset.part = key;
      const auto = new Option(autoLabel, "");
      const none = new Option("None", "none");
      select.append(auto);
      if (!/tone$|^(skin|kind|costume|build|eyes)$/.test(key)) select.append(none);
      for (const value of options()) {
        select.append(new Option(AvatarKit.nmTitle(value), value));
      }
      if (key === "mood") none.textContent = "Plain";
      select.addEventListener("change", () => {
        const style = read();
        style[key] = select.value;
        write(style);
      });
      row.append(text, select);
      host.appendChild(row);
    }
  }

  //: Where to make it: your face in Profile, your character here in
  //: Appearance under the companion's own row.
  function nameMarkBuddyMakeIt(kind) {
    if (typeof openSettingsModal !== "function") return;
    if (kind === "me") openSettingsModal("preferences", "profile-look");
    else openSettingsModal("appearance", "avatar-buddy-custom");
  }

  //: The line under the companion's select: shown only while the choice is a
  //: face you have not made.
  function nameMarkBuddyMakeHint() {
    const hint = document.getElementById("avatar-buddy-make");
    if (!hint) return;
    const kind = typeof appearancePref === "function" ? appearancePref("avatar-buddy", "off") : "off";
    const show = (kind === "me" || kind === "custom") && !nameMarkBuddyMade(kind);
    hint.classList.toggle("hidden", !show);
    if (!show) return;
    document.getElementById("avatar-buddy-make-text").textContent = kind === "me"
      ? "It wears a face read from your name until you make your own."
      : "It wears a face read from its name until you give it one below.";
    const go = document.getElementById("avatar-buddy-make-go");
    go.textContent = kind === "me" ? "Create your avatar" : "Make your character";
    go.onclick = () => nameMarkBuddyMakeIt(kind);
  }

  function mountBuddyCustom() {
    nameMarkBuddyMakeHint();
    const box = document.getElementById("avatar-buddy-custom");
    if (!box) return;
    const on = (typeof appearancePref === "function" ? appearancePref("avatar-buddy", "off") : "off") === "custom";
    box.classList.toggle("hidden", !on);
    const host = document.getElementById("avatar-buddy-parts");
    const input = document.getElementById("avatar-buddy-name");
    if (host && !host.childElementCount) {
      const read = () => ({ ...nameMarkBuddyCustom().style });
      const keep = (style) => {
        nameMarkBuddyKeepCustom({ name: nameMarkBuddyCustom().name, style });
        mountBuddyCustom();
      };
      //: "A tiny cat": how big it stands is a setting of its own, by one of its names or as a number to put back.
      const size = { read: nameMarkBuddyScaleSaved, write: (one) => nameMarkBuddySetSize(NMB_SIZES[one] || one) };
      const studio = AvatarKit.nameMarkStudio(document.getElementById("avatar-buddy-studio"), {
        who: "it", parts: host, seed: () => nameMarkBuddyCustom().name, read, write: keep, size,
      });
      nameMarkLookPickers(host, "avatar-buddy-look-", "From its name", read, studio.write);
      let typing = 0;
      input?.addEventListener("input", () => {
        clearTimeout(typing);
        typing = setTimeout(() => {
          nameMarkBuddyKeepCustom({ name: input.value, style: nameMarkBuddyCustom().style });
          AvatarKit.nameMarkStudio?.sync();
        }, 300);
      });
      document.getElementById("avatar-buddy-shuffle")?.addEventListener("click", () => {
        studio.write(AvatarKit.nameMarkShuffled(read()));
      });
      document.getElementById("avatar-buddy-reset")?.addEventListener("click", () => {
        studio.write({});
      });
    }
    const custom = nameMarkBuddyCustom();
    if (input && document.activeElement !== input) input.value = custom.name;
    for (const [key] of PROFILE_LOOK_PARTS) {
      const select = document.getElementById(`avatar-buddy-look-${key}`);
      if (select) select.value = custom.style[key] || "";
    }
    AvatarKit.nameMarkStudio?.sync();
  }

  function mountProfileLook() {
    const host = document.getElementById("profile-look-parts");
    if (!host) return;
    if (!host.childElementCount) {
      const keep = (style) => {
        setOwnNameMarkStyle(style);
        syncProfileLook();
        repaintOwnFace();
        markPrefsDirty();
      };
      const studio = AvatarKit.nameMarkStudio(document.getElementById("profile-look-studio"), {
        who: "you", parts: host, seed: () => userMarkSeed(), read: ownNameMarkStyle, write: keep,
      });
      nameMarkLookPickers(host, "profile-look-", "From your name", ownNameMarkStyle, studio.write);
      document.getElementById("profile-look-shuffle")?.addEventListener("click", () => {
        studio.write(AvatarKit.nameMarkShuffled(ownNameMarkStyle()));
      });
      document.getElementById("profile-look-reset")?.addEventListener("click", () => resetProfileLook(studio.write));
    }
    syncProfileLook();
  }

  //: "Back to my name's own": each part that was picked can be kept.
  async function resetProfileLook(write) {
    const was = ownNameMarkStyle();
    const items = PROFILE_LOOK_PARTS.filter(([key]) => was[key]).map(([key, label]) => ({
      key, label, detail: document.getElementById(`profile-look-${key}`)?.selectedOptions[0]?.textContent || "",
    }));
    if (was.variant) items.push({ key: "variant", label: "Shuffled face", detail: "The face your name gives comes back" });
    const picked = await askReset("Back to my name's own", items, { same: "This is already your name's own face." });
    if (!picked) return;
    write(Object.fromEntries(Object.entries(was).filter(([key]) => !picked.includes(key))));
    toast("Your face is reset.", false, { action: ["Undo", () => write(was)] });
  }

  function syncProfileLook() {
    const style = ownNameMarkStyle();
    for (const [key] of PROFILE_LOOK_PARTS) {
      const select = document.getElementById(`profile-look-${key}`);
      if (select) select.value = style[key] || "";
    }
    AvatarKit.nameMarkStudio?.sync();
  }

  function mountBuddyActivities() {
    mountBuddyShowy();
    const host = document.getElementById("avatar-buddy-activities");
    if (!host || host.childElementCount) return;
    const off = nameMarkBuddyActivitiesOff();
    for (const [key, label] of NMB_ACTIVITIES) {
      const row = document.createElement("label");
      row.className = "setting-check";
      const input = document.createElement("input");
      input.type = "checkbox";
      input.checked = !off.has(key);
      input.dataset.activity = key;
      const text = document.createElement("span");
      text.textContent = label;
      row.append(input, text);
      host.appendChild(row);
      if (key === "habits") mountBuddyActivities.help(host, row);
    }
    host.addEventListener("change", (event) => {
      const input = event.target.closest?.("input[data-activity]");
      if (!input) return;
      const now = nameMarkBuddyActivitiesOff();
      if (input.checked) now.delete(input.dataset.activity);
      else now.add(input.dataset.activity);
      try {
        prefs.set("avatar-buddy-acts-off", [...now].join(","));
      } catch (e) {
        // Kept for this visit only.
      }
      //: Turned off while it is doing it: it stops, the way it always does.
      if (nmb.act && nameMarkBuddyActOff(nmb.act, now)) nameMarkBuddyAct("");
      const buddy = document.getElementById("nm-buddy");
      if (buddy) nameMarkBuddyToggles(buddy);
    });
  }

  //: The habits row's '?' (INBOX 1581, standing order 13): the button in the
  //: row, its popover after it (outside the label, so a click in the text
  //: never flips the switch); built here, not in index.html, which is at its
  //: element cap (tests/test_boot_diet3.py).
  mountBuddyActivities.help = (host, row) => {
    const make = (tag, props = {}) => Object.assign(document.createElement(tag), props);
    const id = "avatar-buddy-habits-help";
    const name = "About little habits and reactions";
    const help = make("button", { type: "button", className: "icon-only ghost small graph-help-toggle", title: name });
    help.dataset.helpFor = id;
    help.setAttribute("aria-controls", id);
    help.setAttribute("aria-expanded", "false");
    help.setAttribute("aria-label", name);
    const mark = make("i", { className: "ph ph-question" });
    mark.setAttribute("aria-hidden", "true");
    help.append(mark);
    row.append(help);
    const body = helpCard(id, name, "Small things your companion does now and then.", [
      ["Such as", "A wave when you come back, or a nod on the hour."],
      ["Never", "While you type."],
    ], "companion-habits");
    row.after(body);
    initHelpToggles(host);
  };

  //: Companion > Showy entrances (INBOX 1463): off unless chosen.
  function mountBuddyShowy() {
    const box = document.getElementById("avatar-buddy-showy");
    if (!box) return;
    box.checked = nameMarkBuddyShowy();
    if (box.dataset.wired) return;
    box.dataset.wired = "1";
    box.addEventListener("change", () => {
      try {
        prefs.set("avatar-buddy-entrances", box.checked ? "showy" : "quiet");
      } catch (e) {
        // Kept for this visit only.
      }
    });
  }

  //: **Out the same way, or dissolving** (INBOX 430): hidden from its menu or
  //: by Ctrl+Shift+Y it dematerialises into starlight rather than vanishing.
  function nameMarkBuddyLeave(buddy, then) {
    if (!buddy || typeof buddy.animate !== "function") {
      then();
      return;
    }
    //: Less motion is a fade, never a cut.
    if (nameMarkBuddyNoTravel()) {
      buddy.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 260, easing: NMB_CURVE.in, fill: "forwards" });
      setTimeout(then, 280);
      return;
    }
    const char = buddy.querySelector(".nm-buddy-char");
    nmb.anim?.cancel();
    nameMarkBuddyBurst(buddy, 0, 0, 120);
    char?.animate([{ scale: "1", opacity: 1 }, { scale: "1.05", opacity: 1, offset: 0.25 }, { scale: "0.45", opacity: 0 }], { duration: 380, easing: NMB_CURVE.in, fill: "forwards" });
    setTimeout(then, 400);
  }

  //: **Called back** (INBOX 426 k, the owner: "the companion just went off
  //: the screen and I cant get it back now ... there needs to be some way to
  //: reset the position and recall the companion"). From its menu, from
  //: Appearance and from the command palette: every place you gave it is
  //: forgotten and it comes to the tab's best perch, walking there when it
  //: can be seen, arriving there when it could not. With no companion on, it
  //: opens the setting that turns one on.
  async function nameMarkBuddyCallBack() {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) {
      if (typeof revealFeature === "function") revealFeature("set-companion");
      return;
    }
    //: Each page it was put on can keep its place; with none, there is nothing to ask.
    const spots = nameMarkBuddySpots();
    const page = (key) => (key === "*" ? "Every page" : document.getElementById(`tab-btn-${key}`)?.textContent.trim() || key);
    const items = Object.keys(spots).map((key) => ({ key, label: page(key), detail: "Its place here is forgotten" }));
    const picked = await askReset("Call the companion back", items, { go: "Call back", allowNone: true, note: "Turn off a page to keep its place there." });
    if (!picked) return;
    nameMarkBuddyKeepSpots(Object.fromEntries(Object.entries(spots).filter(([key]) => !picked.includes(key))));
    nmb.home = null;
    nmb.pinned = false;
    //: Hidden with its page, out for a while or on its way in: it is here now, whatever its mind had in hand (the asked-for button must always bring it).
    const wasAway = nmb.away || nmb.absent || !!nmb.afield;
    clearTimeout(nmb.appearTimer);
    nmb.appearTimer = 0;
    nmb.leaving = false;
    nmb.afield = null;
    nmb.owed = "";
    if (wasAway) {
      nmb.away = false;
      nmb.absent = false;
      buddy.classList.remove("nmb-away");
      nmb.lonely = 0;
      nmb.lonelyTouch(false);
      if (nameMarkBuddyAsleep(buddy)) nameMarkBuddyWake(true);
    }
    nmb.anim?.cancel();
    nmb.hopAnim?.cancel();
    buddy.style.translate = "";
    buddy.classList.remove("nm-buddy-dragging", "nmb-poofing", "nmb-walking");
    const box = buddy.getBoundingClientRect();
    const seen = !wasAway && !nmb.outOfSight && box.right > 0 && box.left < innerWidth && box.bottom > 0 && box.top < innerHeight;
    nameMarkBuddyIndexReset();
    placeNameMarkBuddy(buddy, !seen);
    //: Out of sight, it comes in the way it would to a tab (`nameMarkBuddyEnter`).
    if (!seen && nmb.spot) nmb.enteredBy = nameMarkBuddyEnter(buddy, nmb.spot);
    nameMarkSay(buddy, "Here I am.");
  }

  function nameMarkBuddyHide(buddy) {
    //: Hide removes the face, so a keyboard user's focus would fall to the page (Tab began again at "Skip to
    //: content"); it goes to the toast's way back instead. A mouse press leaves focus where it is.
    const kept = !!buddy && buddy.contains(document.activeElement);
    let was = null;
    try {
      //: Which companion it was, so the hotkey brings the same one back.
      was = prefs.get("avatar-buddy", null);
      if (was && was !== "off") prefs.set("nm-buddy-last", was);
      prefs.set("avatar-buddy", "off");
    } catch (e) {
      // Hidden for this session at least.
    }
    const select = document.getElementById("avatar-buddy");
    if (select) select.value = "off";
    nameMarkBuddyLeave(buddy, () => {
      dropAnimations(buddy);
      buddy?.remove();
      //: Every copy: a stray second mount left its glow and grip behind.
      for (const stray of document.querySelectorAll("#nm-buddy, .nmb-burst")) stray.remove();
      nameMarkBuddyGone();
    });
    //: The chord as it is bound now (it is rebindable), not as it shipped.
    const keys = typeof shortcuts === "object" ? shortcuts?.toggleCompanion?.keys : "";
    //: **The way back is a button, not a sentence** (INBOX 743, the owner:
    //: "the show companion notification button was poorly shown"). The toast
    //: named a chord and a Settings path in prose, with nothing to press; the
    //: toast-with-action recipe puts the one press beside its first line.
    const back = was && was !== "off" ? was : "me";
    toastAction(
      keys ? `Companion hidden. ${keys} brings it back too.` : "Companion hidden.",
      "Show it",
      () => {
        try {
          prefs.set("avatar-buddy", back);
        } catch (e) {
          // Back for this visit.
        }
        const choice = document.getElementById("avatar-buddy");
        if (choice) choice.value = back;
        syncNameMarkBuddy();
      },
      { record: false }
    );
    if (kept) document.querySelector("#toast-box .toast-action")?.focus();
  }

  //: **Show or hide it from anywhere** (INBOX 430, the owner: "a show/hide
  //: companion hotkey, and palette action"): Ctrl+Shift+Y (`toggleCompanion`
  //: in the shortcut registry), the command palette and Find anything, whose
  //: row says which it will do (`nameMarkBuddyShowing`). Hidden, it comes back
  //: as whichever companion it was (`nm-buddy-last`), or Atlas.
  function nameMarkBuddyToggle() {
    if (nameMarkBuddyShowing()) {
      nameMarkBuddyHide(document.getElementById("nm-buddy"));
      return;
    }
    let back = "atlas";
    try {
      back = prefs.get("nm-buddy-last", null) || "atlas";
      prefs.set("avatar-buddy", back);
    } catch (e) {
      // Shown for this session at least.
    }
    //: The select's change listener lives in the lazy Settings bundle (settingsControls), which is not
    //: loaded until Settings opens, so the toggle does that listener's work itself: the hotkey on a fresh
    //: page showed nothing (tests-e2e/specs/shell.spec.js:45).
    const select = document.getElementById("avatar-buddy");
    if (select) select.value = back;
    mountBuddyCustom();
    syncNameMarkBuddy();
    if (select) nameMarkBuddySizeSelect();
  }
  Object.assign(window, { mountBuddyActivities, mountBuddyCustom, mountProfileLook, nameMarkBuddyCallBack, nameMarkBuddyHide, nameMarkBuddyMakeIt, nameMarkBuddyToggle, nameMarkRepaintAll, repaintOwnFace });
})();
