// lightbox-view.js, part 2: the filmstrip under the picture (one small tile a file, the open one marked). A function of the open lightbox's state object; shares LightboxParts with lightbox-view.js.
(() => {
  const LightboxParts = window.openLightbox.parts;

  function lightboxFilmstrip(lb) {

    //: **The filmstrip**: every file this view can page through, one press
    //: away, the current one marked. A picture's thumbnail is fetched when its
    //: tile scrolls into the strip, not before (`getUrl` may be a request, and
    //: a gallery of two hundred should not make two hundred on open). One tab
    //: stop: the current tile; the arrows move it.
    lb.film = document.createElement("div");
    lb.film.className = "lightbox-filmstrip";
    lb.film.setAttribute("role", "group");
    lb.film.setAttribute("aria-label", "Files in this view");
    lb.film.addEventListener("click", (e) => e.stopPropagation());
    lb.filmSeen = null;
    const fileGlyph = (name) =>
      /\.pdf$/i.test(name) ? "file-pdf" : /\.(docx?|odt|rtf)$/i.test(name) ? "file-doc" : /\.(md|txt|csv|json|html?)$/i.test(name) ? "file-text" : "file";
    function renderFilmstrip() {
      lb.filmSeen?.disconnect();
      lb.film.replaceChildren();
      lb.overlay.classList.toggle("lightbox-has-film", lb.items.length > 1);
      if (lb.items.length < 2) return;
      lb.filmSeen = new IntersectionObserver(
        (seen) => {
          for (const entry of seen) {
            if (!entry.isIntersecting) continue;
            lb.filmSeen.unobserve(entry.target);
            const it = lb.items[Number(entry.target.dataset.index)];
            const pic = entry.target.querySelector("img");
            if (it && pic) Promise.resolve(it.getUrl()).then((src) => { if (src) pic.src = src; }).catch(() => {});
          }
        },
        { root: lb.film, rootMargin: "0px 160px" }
      );
      lb.items.forEach((it, i) => {
        const tile = document.createElement("button");
        tile.type = "button";
        tile.className = "lightbox-thumb";
        tile.dataset.index = String(i);
        tile.tabIndex = -1;
        tile.title = it.filename || "";
        tile.setAttribute("aria-label", `${it.filename || "File"}, ${i + 1} of ${lb.items.length}`);
        if (lb.IMAGE_SUFFIXES.test(it.filename || "") && !it.kind) {
          const pic = document.createElement("img");
          pic.alt = "";
          pic.decoding = "async";
          tile.appendChild(pic);
          if (lb.filmSeen) lb.filmSeen.observe(tile);
          else Promise.resolve(it.getUrl()).then((src) => { if (src) pic.src = src; }).catch(() => {});
        } else {
          const glyph = document.createElement("i");
          glyph.className = `ph ph-${fileGlyph(it.filename || "")}`;
          glyph.setAttribute("aria-hidden", "true");
          tile.appendChild(glyph);
        }
        tile.addEventListener("click", () => lb.show(i));
        lb.film.appendChild(tile);
      });
    }
    lb.syncFilmstrip = () => {
      if (lb.film.childElementCount !== (lb.items.length > 1 ? lb.items.length : 0)) renderFilmstrip();
      const hadFocus = lb.film.contains(document.activeElement);
      for (const tile of lb.film.children) {
        const here = Number(tile.dataset.index) === lb.index;
        tile.classList.toggle("is-current", here);
        tile.tabIndex = here ? 0 : -1;
        if (here) tile.setAttribute("aria-current", "true");
        else tile.removeAttribute("aria-current");
      }
      if (hadFocus) lb.film.children[lb.index]?.focus({ preventScroll: true });
      centreCurrent();
    };
    //: Asked for again once the file's own controls are in the foot (`syncDock`): they take room from the strip.
    lb.centreFilm = centreCurrent;
    function centreCurrent() {
      const current = lb.film.children[lb.index];
      if (!current) return;
      //: Centred in the strip by its own scroll, never `scrollIntoView`, which
      //: would also scroll the dialog behind it.
      const strip = lb.film.getBoundingClientRect();
      const box = current.getBoundingClientRect();
      lb.film.scrollLeft += box.left + box.width / 2 - (strip.left + strip.width / 2);
    }
  }
  LightboxParts.film = lightboxFilmstrip;
})();
