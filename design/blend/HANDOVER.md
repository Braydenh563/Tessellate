# The blend: where it stands (2026-12-26, late)

**The owner's asks, newest first, word for word**
- "do multiple design ideas and iterations and take the best parts from each. I need you to revolutionise the app"
- "also keep in mind that all the new features and things that all the other sessions and free roam agents do will need to be incorporated into the new designs. I want no features lost"
- "should the splash get a new design as well?? what about the loading screens and the skeleton loaders (they need to be dynamic). also with the library layout if there are better view options or methods feel free please"
- "does the library page have the tiled view too?? I feel like when notes like that stretch all the way across the page it is a lot of eye movement for the user which isnt a good experience. think on this for all designs. I think the chat and timeline look pretty decent. the default graph still needs some aesthetic and utility improvement. Reminders was already good so thats fine. Settings looks better too. though Im still iffy about all the control and dock placements and overcrowding and the like. maximal maximal ui, ux. follow modern and apple design guidelines."
- "should alerts settings and more be aligned to the bottom?" (yes: same inset as the emblem has at the top)
- "ask on phone is weird and at the top is awkward"; "tight around words"; "too care free and not intentionally redesigned"; "just make sure you dont remove any features"

**Built:** `frontend/js/blend.js`, `frontend/css/blend.css`, on with `?design=blend`. One bar a page; a phone has one head, one menu sheet, one bottom bar; Ask is a question and its answer with the box at the foot.

**Being decided:** three directions drawn apart (Direct, Place, Now). Base is Place: a subject is a coloured place, a note is paper on it, the list of subjects is the way around. From Direct: subjects as folder tabs, older notes one line, one box by the thumb. From Now: the first thing that matters, answers in your own words marked in their subject's colour, the past beside the line it bears on. Out: a black bar across a computer, every title coloured, places behind one button.

**Order**
1. Merge `claude/hub-1219-ledger` at every step boundary.
2. Combined design at 390, 820, 1366 and 1920, with a table per page: every control, where it is, how often it is needed. Judged by somebody who has not seen it.
3. Eye travel: no more than about 40rem between a row's name and the last fact read with it, on every page to 2560. Library: views in plain sight, Cards a candidate for the default, a preview beside the list.
4. Build page by page. Chat, Timeline, Reminders and Settings are liked: polish, do not upturn.
5. The graph's first sight: looks and what it tells (another hub has scenes and map lines; take its branch, do not build twice).
6. Splash, lock, `#boot-splash` and skeletons as one family; `skeleton-memory.js` matches the view chosen; measure the shift.
7. A test that lists every control reachable in today's design but not in the blend: empty, or a line in `cuts.md` the owner has agreed to.
8. New to place: citations (Cite a source, five styles); the minimised panel's pill, covering nothing.

**Open faults:** Dashboard says one note three times and the streak floats alone (check again); "What you already know" starts level with the title (93 against 86 px); Library tiles' date and title share no left edge (348 against 362); toasts cover the box on a phone; phone Documents' + stands on a block; Boards and Skills search is indented; "Search docs", "media", "links" should use the page's word.

**Checks:** `design/blend/src/check` (`h.js` opens the app; `y5.js w h` Ask, `x95.js w h` every page, `tight.js w h` words too near their box, `parity.js w`). Set `SCRATCH` and `SHOTS` first. Light and dark are never shot at once: the theme is kept on the server.

**Traps:** a dock on the page's bar carries `data-bar` and is not folded; a menu's inline `max-height` comes from the app; lazy css loads after blend.css (double an id); literal heights ceiling 22; the Ask suite is longer than two minutes, run it in the background.
