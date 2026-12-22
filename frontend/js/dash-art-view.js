// dash-art-view.js: the notebook constellation, larger: names beside the pointer, a category
// to enter, and the sky as it was on any day since the first star. Classic script, wrapped;
// dash-art.js fetches it the first time the card's Larger view is pressed, and draws the sky
// itself (`startArt`): what is here is the window, the names and the days.

(() => {
  const still = window.dashArtStill;
  //: As many of each category's notes as `GET /insights/sky` will answer with (routes_insights_sky.py `SKY_EACH_MOST`).
  const EACH = 96;
  //: Up to as many categories as it will answer for (`SKY_CATEGORIES_MOST`), each with this much of the window in px
  //: squared: a phone's sky holds fewer than a desk's.
  const CATEGORIES = 24;
  const CATEGORY_ROOM = 22_000;
  const DAY = 86_400_000;
  //: How long the sky takes to fill when it is asked to grow, however many months that is.
  const GROW_MS = 9000;
  //: Names are read this near the pointer, and no more of them than this at once.
  const NEAR_PX = 170;
  const NEAR_MOST = 7;
  const NAME_PX = 12;
  const NAME_ROOM = 190;
  const date = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "long", year: "numeric" });
  const HELP = [
    "Each star is a note, bigger the more it says; notes from this week shine. A line is a link between two notes, a long faint thread is a link across categories, and a dotted figure only holds together a category with few links.",
    "Move over the sky to read the names there. Press a star to open its note. Press a category, or pick it above the sky, to go closer.",
    "With the keyboard: the arrow keys walk the notes, Enter opens one, Space goes closer to its category, and Escape comes back out.",
    "The slider under the sky shows it as it was on any day since its first star.",
  ];
  let up = null;

  const el = (tag, className, text = "") => Object.assign(document.createElement(tag), { className, textContent: text });
  //: A note whose name did not come has no day to say either: it is in today's sky and no other.
  const made = (star) => (star.made ??= star.note ? +new Date(star.note.created_at) : Infinity);

  //: **The sky on another day.** `at` is that moment, `null` for today: a star made after it is not there yet. While it
  //: grows a star comes in over `ease`; the week behind that moment shines, as this week does today.
  function artDays(stars, changed) {
    const first = Math.min(...stars.map(made));
    const start = new Date(first).setHours(0, 0, 0, 0);
    const last = Math.max(1, Math.round((new Date().setHours(0, 0, 0, 0) - start) / DAY));
    const ease = Math.max(DAY, (last * DAY) / 25);
    let began = 0;
    const days = {
      at: null,
      last,
      playing: false,
      born: (star) => (days.at === null ? 1 : days.playing ? Math.min(1, Math.max(0, (days.at - made(star)) / ease)) : Number(made(star) <= days.at)),
      //: The slider's place: whole days since the first star's.
      //: From midnight to midnight and rounded, as one of the days between may be an hour short or long.
      day: () => (days.at === null ? last : Math.min(last, Math.max(0, Math.round((new Date(days.at).setHours(0, 0, 0, 0) - start) / DAY)))),
      //: By the calendar, not by twenty-four hours: a clock change moves midnight.
      go(day) {
        days.playing = false;
        const to = new Date(start);
        to.setDate(to.getDate() + Number(day) + 1);
        days.at = day >= last ? null : to - 1;
        changed();
      },
      play() {
        began = performance.now();
        days.at = start;
        days.playing = true;
        changed();
      },
      tick() {
        if (!days.playing) return false;
        const share = (performance.now() - began) / GROW_MS;
        if (share >= 1) days.go(last);
        else {
          days.at = start + share * (last * DAY + DAY + ease);
          changed();
        }
        return days.playing;
      },
      shine(all) {
        for (const star of all) {
          star.shine ??= star.fresh;
          star.fresh = days.at === null ? star.shine : Number(days.at - made(star) < 7 * DAY);
        }
      },
    };
    return days;
  }

  //: A star's name as a picture, drawn once like a category's.
  function artNameSign(star, { washHue, dark, font, scale }) {
    if (star.sign?.scale === scale) return star.sign;
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    const write = () => (ctx.font = `500 ${NAME_PX}px ${font}`);
    write();
    const words = still.sky.artFit(ctx, star.note.title, NAME_ROOM);
    const [w, h] = [Math.ceil(ctx.measureText(words).width) + 8, NAME_PX + 8];
    canvas.width = w * scale;
    canvas.height = h * scale;
    ctx.scale(scale, scale);
    write();
    ctx.textBaseline = "middle";
    ctx.lineJoin = "round";
    ctx.lineWidth = 3;
    ctx.strokeStyle = `hsl(${washHue} 34% ${dark ? 11 : 96}% / 0.85)`;
    ctx.strokeText(words, 4, h / 2);
    ctx.fillStyle = dark ? "#eef0f6" : "#23252f";
    ctx.fillText(words, 4, h / 2);
    const sign = { canvas, w, h, scale };
    if (document.fonts?.status !== "loading") star.sign = sign;
    return sign;
  }

  //: Which stars are named: in a category entered, all of them, the longest notes first; elsewhere what the star in
  //: hand is linked to, then the stars nearest the pointer, fainter the further.
  function artNamed({ stars, camera, held }, pointer, born) {
    const there = stars.filter((star) => star.note && star !== held && born(star) > 0.5);
    if (camera.focused) return there.filter((star) => star.cat === camera.focused).sort((a, b) => b.size - a.size).map((star) => ({ star, part: 1 }));
    const from = held ? { x: camera.sx(held.x), y: camera.sy(held.y) } : pointer;
    if (!from) return [];
    const linked = new Set(held?.near);
    return there
      .map((star) => ({ star, far: linked.has(star) ? 0 : Math.hypot(camera.sx(star.x) - from.x, camera.sy(star.y) - from.y) / NEAR_PX }))
      .filter(({ far }) => far < 1)
      .sort((a, b) => a.far - b.far)
      .slice(0, NEAR_MOST + linked.size)
      .map(({ star, far }) => ({ star, part: 1 - far ** 3 }));
  }

  //: Beside each star the first free side of four, the one it had last time before the others, so a drifting sky's names
  //: stay put; a name with no free side, clear of the other names and of every star, is left out.
  function artNames(ctx, sky, pointer, born) {
    const { clusters, camera, held, width, height, strength, ink } = sky;
    const taken = clusters.map((c) => ({ x: camera.sx(c.x) - (c.sign?.w ?? 90) / 2, y: camera.sy(c.y + c.ry) + 2, w: c.sign?.w ?? 90, h: 24 }));
    //: The card naming the star in hand stands over it, or under it near the top.
    if (held) taken.push({ x: camera.sx(held.x) - 110, y: camera.sy(held.y) < 80 ? camera.sy(held.y) - 10 : camera.sy(held.y) - 76, w: 220, h: 86 });
    for (const star of sky.stars) if (born(star) > 0.5 && (!camera.focused || star.cat === camera.focused)) taken.push({ x: camera.sx(star.x) - 4, y: camera.sy(star.y) - 4, w: 8, h: 8 });
    const free = (box) => box.x > 2 && box.y > 2 && box.x + box.w < width - 2 && box.y + box.h < height - 2
      && !taken.some((other) => box.x < other.x + other.w && other.x < box.x + box.w && box.y < other.y + other.h && other.y < box.y + box.h);
    for (const { star, part } of artNamed(sky, pointer, born)) {
      const { canvas, w, h, scale } = artNameSign(star, ink);
      const [x, y, off] = [camera.sx(star.x), camera.sy(star.y), (star.drawSize / 2) * camera.zoom() + 4];
      const sides = [{ x: x + off, y: y - h / 2 }, { x: x - off - w, y: y - h / 2 }, { x: x - w / 2, y: y + off }, { x: x - w / 2, y: y - off - h }];
      const side = [star.side ?? 0, 0, 1, 2, 3].find((i) => free({ ...sides[i], w, h }));
      if (side === undefined) continue;
      star.side = side;
      taken.push({ ...sides[side], w, h });
      const whole = (at) => Math.round(at * scale) / scale;
      ctx.globalAlpha = part * strength * star.lit;
      ctx.drawImage(canvas, whole(sides[side].x), whole(sides[side].y), w, h);
    }
    ctx.globalAlpha = 1;
  }

  //: The '?' beside the title and what it opens, as every sheet's head has them.
  function artHelp(card) {
    const head = card.querySelector(".sheet-head");
    const help = smallButton("ph:question", "About the constellation", () => {});
    help.classList.add("dialog-head-btn");
    help.type = "button";
    for (const [name, value] of [["data-help-for", "art-view-help"], ["aria-controls", "art-view-help"], ["aria-expanded", "false"]]) help.setAttribute(name, value);
    const body = el("div", "help-body hidden");
    body.id = "art-view-help";
    body.setAttribute("role", "dialog");
    body.setAttribute("aria-label", "About the constellation");
    body.append(...HELP.map((line) => el("p", "", line)));
    const actions = el("span", "dialog-head-actions");
    actions.append(head.querySelector(".sheet-close"));
    head.querySelector(".sheet-title").after(help);
    head.append(actions);
    head.after(body);
  }

  //: Every star as a button for a screen reader, which cannot walk a canvas by touch. Out of the tab order: the
  //: arrow keys on the sky are the keyboard's way.
  function artList(groups, open) {
    const list = el("ul", "visually-hidden");
    list.setAttribute("aria-label", "Notes in this sky");
    for (const group of groups) {
      for (const note of group.notes) {
        const button = smallButton(note.title, "", () => open(note.id));
        button.textContent = `${note.title}, ${group.name}, ${date.format(new Date(note.created_at))}`;
        button.tabIndex = -1;
        const item = document.createElement("li");
        item.append(button);
        list.append(item);
      }
    }
    return list;
  }

  //: The row over the sky: which category is being looked at, and what can be done with the picture.
  function artBar(state) {
    const bar = el("div", "dock art-bar");
    bar.setAttribute("role", "toolbar");
    bar.setAttribute("aria-label", "Constellation");
    const pick = document.createElement("select");
    pick.setAttribute("aria-label", "Category to look closer at");
    pick.append(new Option("All categories", ""), ...state.view.groups.map((group) => new Option(`${group.name} (${group.count})`, group.name)));
    pick.addEventListener("change", () => state.sky.focus(pick.value || null));
    const show = smallButton("ph:arrow-right Show in Notes", "The notes in this category", () => {
      const name = pick.value;
      state.close();
      showCategoryNotes(name);
    });
    show.hidden = true;
    const looking = el("div", "dock-group");
    looking.append(pick, show);
    const picture = el("div", "dock-actions");
    picture.append(
      smallButton("ph:dice-five Regenerate", "A fresh arrangement of the same notes", () => {
        state.changed = true;
        state.kit.again();
        state.sky.regenerate();
      }),
      smallButton("ph:floppy-disk Save PNG", "Save this sky as an image large enough to print", () => state.sky.saveSettled())
    );
    bar.append(looking, picture);
    state.view.say = (name) => {
      pick.value = name || "";
      show.hidden = !name;
    };
    return bar;
  }

  //: The row under the sky: the day it is shown as it was, and Watch it grow, which nothing presses but a person.
  function artTime(state) {
    const row = el("div", "art-time");
    const range = Object.assign(document.createElement("input"), { type: "range", min: 0 });
    range.setAttribute("aria-label", "The sky on a day");
    const said = el("span", "muted art-time-said");
    const play = smallButton("ph:play Watch it grow", "Fill the sky from its first star to today", () => (state.days.playing ? state.days.go(state.days.last) : state.days.play()));
    range.addEventListener("input", () => state.days.go(Number(range.value)));
    row.append(play, range, said);
    //: What the row says for the day in hand; the sky follows.
    let shown = "";
    state.changedDay = () => {
      const { days } = state;
      const stars = state.sky?.artStars() || [];
      if (state.held() && (days.playing || days.born(state.held()) <= 0.5)) state.sky.stepBack();
      days.shine(stars);
      const day = days.day();
      const there = stars.filter((star) => days.at === null || made(star) <= days.at).length;
      const words = `${days.at === null ? "Today" : date.format(new Date(days.at))}: ${nounCount(there, "note")} in the sky`;
      if (words + days.playing !== shown) {
        shown = words + days.playing;
        range.max = days.last;
        range.value = day;
        range.setAttribute("aria-valuetext", words);
        said.textContent = words;
        setLabel(play, days.playing ? "ph:stop Stop" : "ph:play Watch it grow");
        //: With less motion asked for the sky is only ever shown whole or on the day chosen.
        play.hidden = state.kit.holdsStill();
      }
      if (!state.sky) return;
      if (days.playing) state.sky.attend();
      else state.sky.repaint();
    };
    return row;
  }

  //: Draw the sky (again: the theme or the notes changed) at the size its box has now.
  function artMount(state) {
    const { holder, view } = state;
    view.looked = state.sky?.focused() ?? null;
    state.sky?.remove();
    [view.width, view.height] = [holder.clientWidth, holder.clientHeight];
    const stars = view.groups.flatMap((group) => group.notes.map((note) => ({ note })));
    state.sky = null;
    if (!state.days || state.days.at === null) state.days = artDays(stars, () => state.changedDay());
    state.time.hidden = stars.length < 2 || new Date(Math.min(...stars.map(made))).toDateString() === new Date().toDateString();
    state.sky = state.kit.startArt(holder, view);
    state.changedDay();
  }

  function artViewKeys(state) {
    //: A step back out of a star or a category before the window closes: the sheet's own Escape listens on the
    //: document, ahead of anything in it, so this is asked first.
    const back = (event) => {
      if (event.key !== "Escape" || document.activeElement !== state.holder || !(state.held() || state.sky.focused())) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      state.sky.stepBack();
    };
    window.addEventListener("keydown", back, true);
    return () => window.removeEventListener("keydown", back, true);
  }

  function open(kit) {
    if (up) return;
    const holder = el("div", "art-holder art-holder-large");
    holder.tabIndex = 0;
    holder.setAttribute("role", "application");
    holder.setAttribute("aria-label", kit.says);
    let pointer = null;
    let held = null;
    const state = (up = { kit, holder, sky: null, days: null, time: null, held: () => held });
    state.view = {
      groups: [...kit.groups, ...kit.rest].slice(0, Math.max(kit.groups.length, Math.min(CATEGORIES, Math.floor((innerWidth * innerHeight) / CATEGORY_ROOM)))),
      leave: () => state.close(),
      born: (star) => state.days.born(star),
      //: A category is named from its first star.
      named: (name) => (state.days.at === null ? 1 : Math.max(0, ...(state.sky?.artStars() || []).filter((star) => star.cat === name).map(state.days.born))),
      growing: () => state.days.at !== null,
      //: What can be pointed at: the notes there were on that day, and none while the sky is filling.
      within: (stars) => (state.days.playing ? [] : stars.filter((star) => state.days.born(star) > 0.5)),
      shine: (stars) => state.days.shine(stars),
      tick: () => state.days.tick(),
      over(ctx, sky) {
        held = sky.held;
        artNames(ctx, sky, pointer, state.days.born);
      },
    };
    const point = (event) => {
      if (event.pointerType === "touch") return;
      const box = holder.getBoundingClientRect();
      pointer = event.type === "pointerleave" ? null : { x: event.clientX - box.left, y: event.clientY - box.top };
      //: A sky that is resting has no next frame to show the names in.
      if (state.sky?.rested) state.sky.repaint();
    };
    for (const type of ["pointermove", "pointerleave"]) holder.addEventListener(type, point);
    const unkey = artViewKeys(state);
    openSheet({
      label: "Notebook constellation",
      name: "constellation",
      variant: "panel",
      build(card, close) {
        state.close = close;
        card.classList.add("art-view");
        artHelp(card);
        state.time = artTime(state);
        state.list = artList(state.view.groups, (id) => {
          close();
          flashEntry(id);
        });
        card.append(artBar(state), holder, state.time, state.list);
      },
      onClose() {
        unkey();
        state.sky?.remove();
        up = null;
        if (state.changed) kit.follow();
      },
    });
    artMount(state);
    holder.focus({ preventScroll: true });
    artMore(state);
  }

  //: The card draws the newest of each category; here there is room for more, asked for only where there are more.
  async function artMore(state) {
    const { groups } = state.view;
    //: No name came for the card's own: this ask would fail the same way.
    if (!state.kit.groups.some((group) => group.notes.length) || groups.every((group) => group.notes.length >= group.count)) return;
    const notes = await apiJson(`/insights/sky?each=${EACH}&categories=${groups.length}`).catch(() => null);
    if (!notes || up !== state) return;
    state.view.groups = groups.map((group) => ({ ...group, notes: notes.filter((note) => note.category === group.name) }));
    const list = artList(state.view.groups, (id) => {
      state.close();
      flashEntry(id);
    });
    state.list.replaceWith(list);
    state.list = list;
    artMount(state);
  }

  still.view = Object.assign(open, { recolour: () => up && artMount(up), days: artDays });
})();
