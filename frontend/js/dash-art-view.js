// dash-art-view.js: the notebook constellation, larger: a star read where it is, one found by
// name, a category to enter, and the sky as it was on any day since the first star. Classic
// script, wrapped; dash-art.js fetches it and dash-art-read.js the first time the card's Larger
// view is pressed, and draws the sky itself (`startArt`): what is here is the window and the days.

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
  const FOUND_FEW = 24;
  //: How much there is of a star that is still to come, while the sky fills.
  const GHOST = 0.16;
  const { el, day: date } = still.read;
  //: A quarter of an hour, which `GET /insights/sky/made` counts notes in (`SKY_MADE_SECONDS`).
  const QUARTER = 900_000;
  let up = null;
  //: Where a person was when they opened a note from here, for the next time the sky is opened.
  let left = null;

  //: A note whose name did not come has no day to say either: it is in today's sky and no other.
  const made = (star) => (star.made ??= star.note ? +new Date(star.note.created_at) : Infinity);

  //: **The sky on another day.** `at` is that moment, `null` for today: a star made after it is not there yet. While it
  //: grows a star comes in over `ease`; the week behind that moment shines, as this week does today.
  //: `since` is the notebook's first note, where the stars are not all of it.
  function artDays(stars, changed, since = Infinity) {
    const first = Math.min(since, ...stars.map(made));
    const start = new Date(first).setHours(0, 0, 0, 0);
    const last = Math.max(1, Math.round((new Date().setHours(0, 0, 0, 0) - start) / DAY));
    const ease = Math.max(DAY, (last * DAY) / 25);
    //: While it fills, half the time goes by the calendar and half by the notes, so a year with three notes in it is not
    //: seconds of nothing; and it begins with the first star coming in, not on the empty night before it.
    const order = [since, ...stars.map(made)].filter(Number.isFinite).sort((a, b) => a - b);
    const filled = (share) => {
      const at = share * (order.length - 1);
      const [low, high] = [order[Math.floor(at)], order[Math.ceil(at)]];
      const byNote = low + (high - low) * (at % 1);
      const byDay = order[0] + share * (Date.now() - order[0]);
      return (byNote + byDay) / 2 + ease * (0.55 + 0.45 * share);
    };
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
        days.at = filled(0);
        days.playing = true;
        changed();
      },
      tick() {
        if (!days.playing) return false;
        const share = (performance.now() - began) / GROW_MS;
        if (share >= 1) days.go(last);
        else {
          days.at = filled(share);
          changed();
        }
        return days.playing;
      },
      //: Brightness is a note's age on that day too.
      shine(all) {
        for (const star of all) {
          star.shine ??= star.fresh;
          star.fresh = days.at === null ? star.shine : Number(made(star) <= days.at && days.at - made(star) < 7 * DAY);
          if (star.note) star.bright = still.sky.artBright(star.note, days.at ?? Date.now());
        }
      },
    };
    return days;
  }

  //: **How many notes there were**, by category and day, where a sky draws only the newest of them: a past day counted
  //: its stars alone, so a notebook of 2,000 had 1,005 today and hardly any a year ago. `made` is the route's answer.
  function artCounts(made) {
    const upTo = (rows, at) => {
      let sum = 0;
      for (const [quarter, count] of rows || []) {
        if (quarter * QUARTER > at) break;
        sum += count;
      }
      return sum;
    };
    return {
      known: Boolean(made),
      since: Math.min(Infinity, ...Object.values(made || {}).map((rows) => rows[0][0] * QUARTER)),
      upTo: (name, at) => upTo(made?.[name], at),
    };
  }

  //: The names the sky has with nothing in hand, ranked once for an arrangement and a day, not every frame. Closer than
  //: the whole sky it is the names of what is in view, so there are more of them the closer a person looks.
  const CLOSER = 1.15;
  function artQuiet({ stars, camera }, { days }) {
    if (days.at !== null) return [];
    if (camera.zoom() < CLOSER) {
      if (artQuiet.of !== stars) [artQuiet.of, artQuiet.picks] = [stars, still.read.resting(stars.filter((star) => star.note))];
      return artQuiet.picks;
    }
    const [w, h] = camera.open;
    return still.read.resting(stars.filter((star) => {
      if (!star.note) return false;
      const [x, y] = [camera.sx(star.x), camera.sy(star.y)];
      return x > 0 && y > 0 && x < w && y < h;
    }));
  }

  //: Which stars are named: the ones found; with a note being read, it and all it is linked to; in a category entered,
  //: all of them, the longest notes first; and those nearest the pointer, fainter the further, before what is named anyway.
  function artNamed(sky, pointer, state) {
    const { stars, camera, held } = sky;
    const { days, finder, reader, pointed } = state;
    const { star: read } = reader;
    //: The star in hand is named by its card; the one that is read has none.
    const there = stars.filter((star) => star.note && (star !== held || star === read) && days.born(star) > 0.5);
    const about = held ?? read;
    const linked = new Set([read, pointed, ...(read ? reader.near() : []), ...(finder.on ? [] : held?.near || [])]);
    const first = there.filter((star) => linked.has(star)).sort((a, b) => (b === read) - (a === read));
    const picks = first.map((star) => ({ star, part: 1, over: true, must: star === read, clear: star === read || star === pointed ? 5 : 0, at: reader.leaves?.(star) }));
    //: What was looked for, after the note that is read and all it is linked to: a few of them over whatever stands there.
    if (finder.on) {
      const hits = there.filter((star) => finder.hit(star) && !linked.has(star));
      return [...picks, ...hits.map((star) => ({ star, part: 1, over: hits.length <= FOUND_FEW }))];
    }
    if (camera.focused && !read) return [...picks, ...still.sky.artInside(there.filter((star) => !linked.has(star)), camera.focused)];
    const from = pointer ?? (about && { x: camera.sx(about.x), y: camera.sy(about.y) });
    const near = !from ? [] : there
      .map((star) => ({ star, far: linked.has(star) ? 1 : Math.hypot(camera.sx(star.x) - from.x, camera.sy(star.y) - from.y) / NEAR_PX }))
      .filter(({ far }) => far < 1)
      .sort((a, b) => a.far - b.far)
      .slice(0, NEAR_MOST)
      .map(({ star, far }) => ({ star, part: 1 - far ** 3 }));
    //: With a note being read the rest of the sky keeps quiet, but for the notes of its category, said softly: one with
    //: no links stood alone among dots nobody could tell apart.
    if (read) {
      const named = new Set(linked);
      if (pointer) for (const { star } of near) named.add(star);
      const beside = still.read.resting(there.filter((star) => star.cat === read.cat && !named.has(star)));
      return [...picks, ...(pointer ? near : []), ...beside.map((pick) => ({ ...pick, over: false, part: 1 }))];
    }
    const said = new Set([...first, ...near.map(({ star }) => star)]);
    return [...picks, ...near, ...artQuiet(sky, state).filter(({ star }) => star !== held && !said.has(star))];
  }

  //: The title's row: the '?' and what it opens, as every sheet's head has them, the find field and the menu.
  function artHead(state, card) {
    const head = card.querySelector(".sheet-head");
    const help = smallButton("ph:question", "About the constellation", () => {});
    help.classList.add("dialog-head-btn");
    help.type = "button";
    for (const [name, value] of [["data-help-for", "art-view-help"], ["aria-controls", "art-view-help"], ["aria-expanded", "false"]]) help.setAttribute(name, value);
    const body = helpCard("art-view-help", "About the constellation", "Your notes as a sky of stars.", [
      ["Read", "Press a star. Press it again to open the note."],
      ["Move", "Drag the sky. Scroll or pinch to zoom, 0 to fit."],
      ["Get closer", "Press a category's name."],
      ["See past days", "Drag the slider under the sky. Today comes back."],
    ], "constellation#Larger view");
    const actions = el("span", "dialog-head-actions");
    actions.append(artMenu(state), head.querySelector(".sheet-close"));
    head.querySelector(".sheet-title").after(help);
    //: Last, so it is one step back from the sky to the keyboard; where it stands is the stylesheet's.
    head.append(actions, state.finder.box);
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

  //: What the card's menu has. It and the find field are in the title's row: a bar of its own took 46px from the sky
  //: (L-ui-modernisation-6401). A press on a category is the way into it, by keyboard Space, and Escape the way out.
  function artMenu(state) {
    const again = () => {
      state.changed = true;
      state.kit.again();
      state.sky.regenerate();
    };
    return kebabMenu([
      { label: "ph:dice-five {name:rearrange}", title: "A fresh arrangement of the same notes", run: again },
      { label: "ph:floppy-disk Save PNG", title: "Save an image large enough to print", run: () => state.sky.saveSettled() },
    ], "This picture");
  }

  //: **Where the view is**, over the sky's corner while it is in a category: the way back to the whole sky, the
  //: category, and the way to its notes, which was a button alone on the sky (L-ui-modernisation-8505). In the line under
  //: it, it took the sky's height as it came and the sky was laid out again beneath the finger.
  function artPlaceBar(state) {
    const place = el("div", "dock art-place");
    place.setAttribute("role", "group");
    place.setAttribute("aria-label", "Where you are in the sky");
    const back = smallButton("ph:arrow-left Whole sky", "Back to the whole sky (Esc)", () => {
      state.finder.clear();
      state.sky.focus(null);
      state.holder.focus({ preventScroll: true });
    });
    back.classList.add("art-place-back");
    back.setAttribute("aria-label", "Whole sky");
    const name = el("span", "art-place-name");
    const show = smallButton("ph:arrow-right Show in Notes", "The notes in this category", () => {
      const category = state.sky.focused();
      state.away();
      showCategoryNotes(category);
    });
    show.classList.add("art-show");
    const row = el("div", "dock-group");
    row.append(back, name, show);
    place.append(row);
    place.hidden = show.hidden = true;
    //: With a note being read, its own way to Notes is the one there is.
    state.placed = () => (show.hidden = !state.sky?.focused() || Boolean(state.reader.star));
    state.view.say = (category) => {
      place.hidden = !category;
      if (category) name.replaceChildren(categoryMark(category), el("span", "", category));
      state.placed();
    };
    return place;
  }

  //: The line under the sky: the days, what a line is, and the key's button at its end.
  function artUnder(state) {
    const under = el("div", "art-under");
    under.append(state.time, state.key.line, state.key.open);
    return under;
  }

  //: How many notes the sky is of on the day in hand.
  function artThere({ view, days, counts }, stars) {
    const drawn = stars.filter((star) => days.at === null || made(star) <= days.at).length;
    const all = view.groups.reduce((sum, group) => sum + (days.at === null ? group.count : counts.upTo(group.name, days.at)), 0);
    //: Before the counts are in, or without them, what is drawn is the least there were.
    const least = days.at !== null && !counts.known && view.groups.some((group) => group.count > group.notes.length);
    return `${least ? "at least " : ""}${nounCount(Math.max(all, drawn), "note")} in the sky`;
  }

  //: The row under the sky: the day it is shown as it was, and Watch it grow, which nothing presses but a person.
  function artTime(state) {
    const row = el("div", "art-time");
    const range = Object.assign(document.createElement("input"), { type: "range", min: 0 });
    range.setAttribute("aria-label", "The sky on a day");
    const said = el("span", "muted art-time-said");
    const play = smallButton("ph:play Watch it grow", "Fill the sky from its first star to today", () => {
      if (state.days.playing) return state.days.go(state.days.last);
      //: The whole sky fills, not only what was looked for.
      state.finder.clear();
      state.days.play();
    });
    range.addEventListener("input", () => state.days.go(Number(range.value)));
    //: One press back from a past day; dragging the slider to its far end was the only way. Always drawn, so the row does not jump.
    const back = smallButton("ph:arrow-line-right Today", "Show the sky as it is today", () => {
      state.days.go(state.days.last);
      //: It is disabled now, so the focus would fall to the page: the slider it moved takes it.
      range.focus();
    });
    back.classList.add("art-back");
    row.append(play, range, said, back);
    //: What the row says for the day in hand; the sky follows.
    let shown = "";
    state.changedDay = () => {
      const { days } = state;
      const stars = state.sky?.artStars() || [];
      const gone = (star) => star && (days.playing || days.born(star) <= 0.5);
      if (gone(state.held())) state.sky.stepBack();
      if (gone(state.reader.star)) state.reader.away();
      state.reader.link();
      days.shine(stars);
      const day = days.day();
      const words = `${days.at === null ? "Today" : date.format(new Date(days.at))}: ${artThere(state, stars)}`;
      if (words + days.playing + days.last !== shown) {
        shown = words + days.playing + days.last;
        range.max = days.last;
        range.value = day;
        range.setAttribute("aria-valuetext", words);
        said.textContent = words;
        setLabel(play, days.playing ? "ph:stop Stop" : "ph:play Watch it grow");
        //: With less motion asked for the sky is only ever shown whole or on the day chosen.
        play.hidden = state.kit.holdsStill();
        state.finder.count();
      }
      back.disabled = days.at === null;
      if (!state.sky) return;
      if (days.playing) state.sky.attend();
      else state.sky.repaint();
    };
    return row;
  }

  //: Draw the sky (again: the theme or the notes changed) at the size its box has now.
  function artMount(state) {
    const { holder, view } = state;
    view.looked = state.sky ? state.sky.focused() : state.from?.looked ?? null;
    state.sky?.remove();
    [view.width, view.height] = [holder.clientWidth, holder.clientHeight];
    const stars = view.groups.flatMap((group) => group.notes.map((note) => ({ note })));
    state.sky = null;
    if (!state.days?.playing) {
      const at = state.days?.at ?? null;
      state.days = artDays(stars, () => state.changedDay(), state.counts.since);
      state.days.at = at;
    }
    state.time.hidden = stars.length < 2 || new Date(Math.min(...stars.map(made))).toDateString() === new Date().toDateString();
    state.sky = state.kit.startArt(holder, view);
    view.say(view.looked);
    state.changedDay();
    const drawn = state.sky.artStars();
    state.key.read(drawn, view.groups.some((group) => group.notes.length && group.count > group.notes.length));
    state.finder.count();
    //: The note the sky was opened for, or was left at, once its star is in it.
    const wanted = drawn.find((star) => star.note && star.note.id === state.from?.note);
    if (!wanted) return;
    state.from = null;
    state.reader.read(wanted);
  }

  //: What the reading panel and the find field ask of the sky they are over.
  function artParts(state) {
    const { read } = still;
    const stars = () => state.sky?.artStars() || [];
    //: Those that can be read: there on that day, in the category looked at and by the name looked for.
    const looked = (star) => !state.sky.focused() || star.cat === state.sky.focused();
    const walk = () => state.view.within(stars()).filter((star) => star.note && looked(star) && state.finder.hit(star));
    const away = (state.away = (id) => {
      left = { looked: state.sky.focused(), note: id };
      artReturn(state.kit.open);
      state.close();
    });
    //: Moved by hand: what was pointed at no longer is.
    state.moved = () => {
      if (state.held()) state.sky.stepBack();
      state.sky.attend();
      state.sky.repaint();
    };
    state.reader = read.reader({
      walk,
      away,
      there: (star) => state.days.born(star) > 0.5,
      star: (id) => stars().find((star) => star.note?.id === id && state.days.born(star) > 0.5) ?? null,
      leaves: (star, other) => still.sky.artLeaves(state.view.camera, star, other),
      //: "3 of 17 in Work", or of those found.
      among(star) {
        const found = state.finder.on && state.finder.hit(star);
        const all = found ? walk() : stars().filter((other) => other.note && other.cat === star.cat && state.days.born(other) > 0.5);
        const which = `${(all.indexOf(star) + 1).toLocaleString()} of ${all.length.toLocaleString()}`;
        return found ? `${which} found` : `${which} in ${star.cat}`;
      },
      point(star) {
        if (state.pointed === star) return;
        state.pointed = star;
        state.sky?.repaint();
      },
      //: The arrow keys are the sky's: where the focus goes when what had it is gone.
      home: () => state.holder.focus({ preventScroll: true }),
      leave: (state.leave = (id) => {
        away(id);
        flashEntry(id);
      }),
      show() {
        if (!state.sky) return;
        const { star } = state.reader;
        //: A star read by hand: not the one the sky was opened at, which may still be on its way.
        if (star) state.from = null;
        if (star && state.sky.focused() && star.cat !== state.sky.focused()) state.sky.focus(null);
        state.view.camera.show();
        state.stage.classList.toggle("is-reading", Boolean(star));
        state.placed();
        state.moved();
      },
    });
    state.finder = read.finder({
      stars: () => state.view.within(stars()),
      past: () => state.days.at !== null,
      next: (by) => state.reader.step(by),
      found() {
        if (state.finder.on && state.sky.focused()) state.sky.focus(null);
        artSeek(state, stars());
        state.reader.link();
        state.sky.repaint();
      },
      search(words) {
        left = { looked: state.sky.focused(), note: state.reader.star?.note.id };
        state.close();
        openFinder(words, { kind: "" });
      },
    });
    state.key = read.key();
    state.move = still.move(state.holder, {
      camera: () => state.view.camera,
      moved: state.moved,
      //: The whole sky is all of it: a search that was on is over.
      whole() {
        state.finder.clear();
        if (state.sky.focused()) state.sky.focus(null);
        state.view.camera.wide();
        state.moved();
      },
    });
  }

  //: What was looked for is in view: a star found outside it left a sky that was only fainter. Under a panel at the foot
  //: there is no room for all of it, and Enter goes from one to the next.
  function artSeek(state, stars) {
    const { camera } = state.view;
    if (!state.finder.on || state.reader.cover()?.foot) return;
    const [w, h] = camera.open;
    const out = (star) => {
      const [x, y] = [camera.sx(star.x), camera.sy(star.y)];
      return x < 0 || y < 0 || x > w || y > h;
    };
    if (state.view.within(stars).some((star) => star.note && out(star))) camera.wide();
    state.sky.attend();
  }

  //: **Back comes back to the sky.** A note opened from here is a step in the app's own history, and the step before it is
  //: the dashboard with this over it: when that very step is gone back to, the view is opened again where it was left.
  let goes = null;
  function artReturn(again) {
    if (typeof tabHistory === "undefined" || !again) return;
    const step = tabHistory.stack[tabHistory.index];
    if (step?.tab !== "dashboard") return;
    if (!goes) {
      const shown = openHistoryEntry.section;
      openHistoryEntry.section = async (entry) => {
        await shown(entry);
        if (entry !== goes.step) return;
        const { again: open } = goes;
        goes = { step: null };
        if (!up) open();
      };
    }
    goes = { step, again };
  }

  //: The app's own key for its search goes to this window's while it is up, as it does to a tab's.
  function artFindKey(event, at) {
    if (typeof shortcuts === "undefined" || inEditable(at)) return false;
    const { keys } = shortcuts.search;
    return (keys.length > 1 || singleKeysOn()) && matchesShortcut(event, keys);
  }

  function artViewKeys(state) {
    //: A step back out of a star or a category before the window closes: the sheet's own Escape listens on the
    //: document, ahead of anything in it, so this is asked first.
    //: Out of the key, the search being typed, the note being read, the star or category, then a search left on. A menu
    //: that is open closes itself first.
    const step = () => {
      const at = document.activeElement;
      if (state.key.show(false)) return true;
      if (state.finder.box.contains(at) && state.finder.clear()) return true;
      if (!at?.closest?.(".action-menu") && state.reader.away()) return true;
      if (at?.closest?.(".action-menu")) return false;
      if (!((at === state.holder && state.held()) || state.sky.focused())) return state.finder.clear();
      state.sky.stepBack();
      return true;
    };
    //: A picture opened from the note, or anything else over this window, has its own keys.
    const over = () => {
      const at = document.activeElement;
      return at && at !== document.body && !at.closest?.(".art-view, .action-menu");
    };
    const back = (event) => {
      //: Minimised to its pill, the keys are the page's.
      if (over() || state.stage.closest("[data-panel-min]")) return;
      const at = document.activeElement;
      const onSky = event.key === "Backspace" && at === state.holder && state.reader.back();
      const finds = !onSky && artFindKey(event, at);
      if (finds) state.finder.focus();
      if (!onSky && !finds && !state.move.key(event) && (event.key !== "Escape" || !step())) return;
      event.preventDefault();
      event.stopImmediatePropagation();
    };
    window.addEventListener("keydown", back, true);
    return () => window.removeEventListener("keydown", back, true);
  }

  //: What stands on the sky, for the names to keep clear of; measured when it changes, not every frame.
  function artBars(state) {
    const bars = { key: null, is: [] };
    return () => {
      const key = [state.holder.clientWidth, state.holder.clientHeight, state.sky?.focused(), Boolean(state.reader.star), state.key.list.hidden].join();
      if (bars.key !== key) {
        bars.key = key;
        bars.is = [state.place, state.move.bar, state.key.list].filter((bar) => bar.offsetWidth).map((bar) => ({ x: bar.offsetLeft - 4, y: bar.offsetTop - 4, w: bar.offsetWidth + 8, h: bar.offsetHeight + 8 }));
      }
      return bars.is;
    };
  }

  //: Asked for again while it is up: out of its pill, where it was minimised, and at the note asked for.
  function artAgain({ note }) {
    up.stage.closest(".sheet-overlay")?.dispatchEvent(new Event("panel-open", { bubbles: true }));
    if (!note) return;
    if (up.days.at !== null) up.days.go(up.days.last);
    const star = up.sky.artStars().find((dot) => dot.note?.id === note);
    if (star) up.reader.read(star);
  }

  //: A category is named on every day, quietly until its first star: the sky that fills is the one that was there. How
  //: much each has begun is worked out once a frame.
  function artBegun(state) {
    const begun = {};
    return (name) => {
      if (state.days.at === null) return 1;
      const stars = state.sky?.artStars() || [];
      if (begun.at !== state.days.at || begun.of !== stars.length) {
        Object.assign(begun, { at: state.days.at, of: stars.length, by: new Map() });
        for (const star of stars) begun.by.set(star.cat, Math.max(begun.by.get(star.cat) ?? 0.1, state.days.born(star)));
      }
      return begun.by.get(name) ?? 0.1;
    };
  }

  function open(kit) {
    if (up) return artAgain(kit);
    const holder = el("div", "art-holder art-holder-large");
    holder.tabIndex = 0;
    holder.setAttribute("role", "application");
    holder.setAttribute("aria-label", kit.says);
    let pointer = null;
    let held = null;
    const from = kit.note ? { note: kit.note } : left;
    const state = (up = { kit, holder, from, sky: null, days: null, time: null, held: () => held, counts: artCounts(null) });
    left = null;
    state.view = {
      groups: [...kit.groups, ...kit.rest].slice(0, Math.max(kit.groups.length, Math.min(CATEGORIES, Math.floor((innerWidth * innerHeight) / CATEGORY_ROOM)))),
      reader: null,
      //: How much of a star is there: by the day shown, and by the name looked for, which the note that is read and those
      //: it is linked to do not give way to. While the sky fills, those to come are there as the faintest dots.
      born(star) {
        const there = state.days.born(star);
        if (state.days.playing && there < GHOST) return GHOST;
        return there * (state.reader.reads(star) ? 1 : state.finder.lit(star));
      },
      named: artBegun(state),
      //: What can be pointed at and walked: the notes there were on that day, with the name looked for, and none while the sky is filling.
      within: (stars) => (state.days.playing ? [] : stars.filter((star) => state.days.born(star) > 0.5 && (!star.note || state.finder.hit(star) || state.reader.reads(star)))),
      shine(stars) {
        state.days.shine(stars);
        state.reader.settle(stars);
      },
      //: On a past day, or while the sky fills.
      growing: () => state.days.at !== null,
      tick: () => state.days.tick(),
      //: Each category's dust, over the ground: as much as it had of older notes on that day.
      under(ctx, clusters, dark) {
        const { days, counts } = state;
        state.view.camera.bars = boxes();
        const stars = days.at === null ? [] : state.sky?.artStars() || [];
        for (const c of clusters) {
          const drawn = stars.filter((star) => star.cat === c.name && made(star) <= days.at).length;
          const older = days.at === null || !counts.known ? c.dust : counts.upTo(c.name, days.at) - drawn;
          //: The category's count on that day, said under it (L-ui-modernisation-9201): a floor ("12+") where there are
          //: older notes than the stars drawn and their days are not in.
          const group = state.view.groups.find((g) => g.name === c.name);
          const whole = !group || group.notes.length >= group.count;
          const least = whole ? drawn : drawn ? `${drawn}+` : "";
          c.onDay = days.at === null ? undefined : counts.known ? counts.upTo(c.name, days.at) : least;
          ctx.globalAlpha = state.view.camera.lit(c.name) * (state.finder.on ? 0.3 : 1);
          still.sky.artDust(ctx, c, dark, Math.max(0, Math.min(older, c.dust)));
        }
        ctx.globalAlpha = 1;
      },
      over(ctx, sky) {
        held = sky.held;
        const { star } = state.reader;
        const { camera, ink } = sky;
        still.sky.artNames(ctx, { ...sky, quiet: held === star, over: boxes() }, artNamed(sky, pointer, state), state.view.born);
        for (const ringed of new Set([star, state.pointed])) {
          if (ringed && ringed !== held) still.sky.artRing(ctx, camera.sx(ringed.x), camera.sy(ringed.y), (ringed.drawSize / 2) * camera.zoom() + 5, ink.dark);
        }
        if (star) state.reader.lit(held);
        const within = (at, size) => at > 0 && at < size;
        const lost = !sky.stars.some((dot) => within(camera.sx(dot.x), camera.open[0]) && within(camera.sy(dot.y), camera.open[1]));
        state.move.limits({ ...camera.ends(), lost });
      },
    };
    artParts(state);
    const boxes = artBars(state);
    state.view.reader = state.reader;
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
        artHead(state, card);
        state.time = artTime(state);
        state.list = artList(state.view.groups, state.leave);
        const stage = el("div", "art-stage");
        state.stage = stage;
        state.place = artPlaceBar(state);
        stage.append(holder, state.place, state.key.list, state.finder.none, state.move.bar, state.reader.panel);
        card.append(stage, artUnder(state), state.list);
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
    const [notes, times] = await Promise.all([`/insights/sky?each=${EACH}&categories=${groups.length}`, "/insights/sky/made"].map((path) => apiJson(path).catch(() => null)));
    if (!notes || up !== state) return;
    state.counts = artCounts(times && !Array.isArray(times) ? times : null);
    state.view.groups = groups.map((group) => ({ ...group, notes: notes.filter((note) => note.category === group.name) }));
    artMount(state);
    //: Its own task once the sky is up: 1,000 buttons to lay out were 120ms of the longest at 4x, before a star moved.
    afterFrames(() => {
      if (up !== state) return;
      const list = artList(state.view.groups, state.leave);
      state.list.replaceWith(list);
      state.list = list;
    });
  }

  still.view = Object.assign(open, { recolour: () => up && artMount(up), days: artDays, named: artNamed });
})();
