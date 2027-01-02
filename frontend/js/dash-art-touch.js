// dash-art-touch.js: the constellation under a pointer and the keyboard: point at a
// star for its note, press it to open the note, press a category to look closer.
// Classic script, wrapped; the lazy `dashArt` bundle loads it before dash-art.js, which
// starts it on each sketch as `window.dashArtStill.touch(holder, sky)`.

(() => {
  //: How near a press lands to count as on a star, for a mouse and for a finger.
  const REACH = 14;
  const REACH_TOUCH = 26;
  const day = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "long", year: "numeric" });

  //: Where the name card stands: above its star, or on the side that hides fewer of the other stars. Kept inside the sky;
  //: always above, it lay over the star's own constellation on a phone.
  const TIP_OFF = 14;
  const TIP_EDGE = 6;
  function artTipAt(at, w, h, others) {
    const inside = (v, size, whole) => Math.max(TIP_EDGE, Math.min(v, whole - size - TIP_EDGE));
    const [across, down] = [inside(at.x - w / 2, w, at.width), inside(at.y - h / 2, h, at.height)];
    const spots = [[across, at.y - h - TIP_OFF], [across, at.y + TIP_OFF], [at.x + TIP_OFF, down], [at.x - w - TIP_OFF, down]]
      .filter(([x, y]) => x === inside(x, w, at.width) && y === inside(y, h, at.height));
    const hides = ([x, y]) => others.filter((o) => o.x > x - 4 && o.x < x + w + 4 && o.y > y - 4 && o.y < y + h + 4).length;
    let best = spots[0] ?? [across, inside(at.y - h - TIP_OFF, h, at.height)];
    for (const spot of spots) if (hides(spot) < hides(best)) best = spot;
    return best;
  }

  //: The name card beside the star in hand.
  function artTip(holder, sky) {
    const tip = document.createElement("div");
    tip.className = "art-tip";
    tip.setAttribute("role", "status");
    const name = document.createElement("strong");
    const about = document.createElement("span");
    tip.append(name, about);
    holder.append(tip);
    const show = (star, at) => {
      tip.classList.toggle("is-on", Boolean(star));
      if (!star) return;
      name.textContent = star.note.title;
      const links = star.near.length ? `, ${nounCount(star.near.length, "link")}` : "";
      about.textContent = `${star.cat}, ${day.format(new Date(star.note.created_at))}${links}`;
      const { offsetWidth: w, offsetHeight: h } = tip;
      const [x, y] = artTipAt(at, w, h, sky.stars().filter((other) => other !== star).map((other) => sky.place(other)));
      tip.style.translate = `${Math.round(x)}px ${Math.round(y)}px`;
    };
    return { show, remove: () => tip.remove() };
  }

  //: `sky` is the sketch's own: `stars()` and `clusters()` as drawn, `place(point)` on screen, `hold(star)`
  //: to stop the drift with a ring on it, `focus(name)` to look closer, `held()` and `focused()` to read back,
  //: `reader` the larger view's panel, where a pressed star is read before it is opened (dash-art-read.js).
  window.dashArtStill.tipAt = artTipAt;
  window.dashArtStill.touch = function artTouch(holder, sky) {
    const { reader } = sky;
    const tip = artTip(holder, sky);
    const named = () => sky.stars().filter((star) => star.note && (!sky.focused() || star.cat === sky.focused()));
    const hold = (star) => {
      if (star === sky.held()) return;
      sky.hold(star);
      //: The note that is read is named by its panel, and the card lay over its links.
      tip.show(star === reader?.star ? null : star, star && sky.place(star));
      holder.classList.toggle("is-on-star", Boolean(star));
    };
    const nearest = (event, among, reach) => {
      const box = holder.getBoundingClientRect();
      const [x, y] = [event.clientX - box.left, event.clientY - box.top];
      let best = null;
      for (const thing of among) {
        const at = sky.place(thing);
        const far = Math.hypot((at.x - x) / reach(thing, 0), (at.y - y) / reach(thing, 1));
        if (far <= 1 && far < (best?.far ?? 2)) best = { thing, far };
      }
      return best?.thing ?? null;
    };
    const starAt = (event) => {
      const near = event.pointerType === "touch" ? REACH_TOUCH : REACH;
      return nearest(event, named(), (star) => Math.max(near, star.drawSize));
    };
    const clusterAt = (event) => nearest(event, sky.clusters(), (c, i) => (i ? c.ry + 24 : c.rx + 12) * sky.zoom());
    const open = (star) => (reader ? reader.press(star) : flashEntry(star.note.id));
    //: With a note being read, the arrow keys read the next.
    const go = (star) => (reader?.star ? reader.read(star) : hold(star));
    //: The star a finger's press is naming: its second press opens it, as there is no pointing first.
    let tapped = null;

    const on = {
      pointermove(event) {
        if (event.pointerType === "touch") return;
        hold(starAt(event));
        //: A category answers a press too, so the hand says so over it.
        holder.classList.toggle("is-on-cluster", !sky.held() && Boolean(clusterAt(event)));
      },
      pointerleave(event) {
        if (event.pointerType === "touch") return;
        hold(null);
        holder.classList.remove("is-on-cluster");
      },
      click(event) {
        const star = starAt(event);
        if (star) {
          if (reader || event.pointerType !== "touch" || star === tapped) return open(star);
          hold((tapped = star));
          return;
        }
        tapped = null;
        hold(null);
        if (reader?.away()) return;
        const cluster = clusterAt(event);
        sky.focus(cluster && cluster.name !== sky.focused() ? cluster.name : null);
      },
      blur: () => hold(null),
      keydown(event) {
        const stars = named();
        const at = stars.indexOf(sky.held() ?? reader?.star);
        const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
        const jump = { ArrowDown: 1, ArrowUp: -1 }[event.key];
        if (step && stars.length) go(stars[(at + step + (at < 0 && step < 0 ? 1 : 0) + stars.length) % stars.length]);
        else if (jump && stars.length) {
          const cats = [...new Set(stars.map((star) => star.cat))];
          const cat = cats[(cats.indexOf(stars[at]?.cat) + jump + cats.length + (at < 0 && jump < 0 ? 1 : 0)) % cats.length];
          go(stars.find((star) => star.cat === cat));
        } else if (event.key === "Enter" && at >= 0) open(stars[at]);
        else if (event.key === " ") sky.focus(sky.focused() ? null : (sky.held() ?? reader?.star ?? stars[0])?.cat ?? null);
        else if (event.key === "Escape" && (at >= 0 || sky.focused())) at >= 0 ? hold(null) : sky.focus(null);
        else return;
        event.preventDefault();
        event.stopPropagation();
      },
    };
    for (const [type, run] of Object.entries(on)) holder.addEventListener(type, run);
    return {
      clear: () => hold(null),
      stop() {
        for (const [type, run] of Object.entries(on)) holder.removeEventListener(type, run);
        holder.classList.remove("is-on-star", "is-on-cluster");
        tip.remove();
      },
    };
  };
})();
