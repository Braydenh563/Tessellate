"""No stylesheet makes a class change restyle a whole subtree.

**Why this exists (MINDMAP_PLAN.md 13a-view).** A browser keeps, for each
class name and attribute a selector mentions, the list of elements a change
to it can affect, so toggling `.is-open` on one element restyles only what
the rules about `.is-open` can reach. There is one shape it cannot narrow: an
attribute selector on `class` itself (`[class*="card"]`, `[class^="wb-"]`)
in an *ancestor* position. Any class change on any element might have just
made it match, so the browser has to restyle that element's whole subtree on
every class change, for every element in the app.

One rule of that shape was in Settings (`#settings-modal .settings-section
[class*="card"] *`). Measured on a 500-topic mind map, toggling one
unrelated class on the board's container restyled 13,662 elements in 218ms;
with the rule gone, 0.1ms. The id in front of it did not help: the browser
cannot know an element is outside `#settings-modal` until it has restyled it.

So the lint is exactly that shape: a `[class` attribute selector in a
compound that is followed by a descendant or child combinator. The same
selector as the *last* compound (the element itself) is fine, and so is one
followed by a sibling combinator, which reaches one sibling rather than a
subtree.
"""

from __future__ import annotations

import re

from tests._css_paths import FRONTEND_DIR
from tests._app_js import app_js_family, frontend_text


def _strip_comments(text: str) -> str:
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def _selectors(text: str):
    """Yield (line, selector) for every rule prelude, at any nesting depth."""
    text = _strip_comments(text)
    depth_stack = []
    start = 0
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "{":
            prelude = text[start:i].strip()
            line = text.count("\n", 0, i) + 1
            if prelude and not prelude.startswith("@"):
                yield line, prelude
            depth_stack.append(i)
            start = i + 1
        elif ch in "};":
            if ch == "}" and depth_stack:
                depth_stack.pop()
            start = i + 1
        i += 1


def _split_top(selector: str, seps: str):
    """Split at `seps` characters that are outside brackets and parentheses."""
    parts, depth, cur = [], 0, []
    for ch in selector:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if depth == 0 and ch in seps:
            parts.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    parts.append("".join(cur))
    return parts


def _ancestor_class_attr(selector: str) -> bool:
    """True when a `[class...]` sits in a compound followed by ' ' or '>'."""
    # Normalise the combinators so each is one token between compounds.
    norm = re.sub(r"\s*([>+~])\s*", r" \1 ", selector.strip())
    tokens = [t for t in _split_top(norm, " ") if t]
    compounds = []  # (compound, combinator that follows it)
    for tok in tokens:
        if tok in (">", "+", "~"):
            if compounds:
                compounds[-1] = (compounds[-1][0], tok)
            continue
        compounds.append((tok, " "))
    if compounds:
        compounds[-1] = (compounds[-1][0], None)
    for compound, comb in compounds:
        if comb in (" ", ">") and "[class" in compound:
            return True
    return False


def test_the_detector_knows_the_shape():
    assert _ancestor_class_attr('#m .s [class*="card"] *')
    assert _ancestor_class_attr('.a > [class^="wb-"] .b')
    assert not _ancestor_class_attr('#m .s [class*="card"]')
    assert not _ancestor_class_attr('.s button:not([class*="card"])')
    assert not _ancestor_class_attr('.d > :is(.x, [class*="help"]) + :is(.y)')


def test_no_class_attribute_selector_in_an_ancestor_position():
    offenders = []
    for path in sorted((FRONTEND_DIR / "css").glob("*.css")):
        for line, prelude in _selectors(path.read_text(encoding="utf-8")):
            for selector in _split_top(prelude, ","):
                if _ancestor_class_attr(selector):
                    offenders.append(f"{path.name}:{line}: {selector.strip()}")
    assert not offenders, (
        "A `[class...]` attribute selector before a descendant or child "
        "combinator makes every class change in the app restyle a whole "
        "subtree (see this file's docstring). Put the rule on the element "
        "itself, or name the classes:\n" + "\n".join(offenders)
    )


# --- The same class of cost, found app-wide (INBOX 400) -----------------------
#
# A trace of every interaction at 500 notes, 50 documents and 40 chats
# (`scratchpad/ui-sweeps/f2-trace.js`, the table in HISTORY.md) found four
# more shapes that do their damage in a style or layout pass nobody sees in
# the code that caused it. Each has its own test below.


def _js(name: str) -> str:
    return frontend_text(name)


def _function_body(src: str, signature: str) -> str:
    """The balanced `{...}` block that follows `signature`."""
    start = src.index(signature)
    # The body's brace, not one in a destructured parameter list.
    open_at = src.index(") {", start) + 2
    depth = 0
    for i in range(open_at, len(src)):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return src[open_at : i + 1]
    raise AssertionError(f"unbalanced body after {signature}")


#: Every custom property script writes on <html>, and why that is safe. One
#: written there inherits into every element, so a write that changes it
#: restyles the whole document: measured at 1,560 drawn elements on Notes,
#: 33ms per write (`f2-ab.js`, probe `root-var`). These are written when a
#: setting changes or a measured bar changes height, never per frame. A new
#: name here is a question to answer first: can it live on the one element
#: that reads it, or be registered `inherits: false` (as `--wb-grid-*` are)?
ROOT_CUSTOM_PROPERTIES = {
    # settings.js and theme-boot.js, from Appearance: a setting changed.
    "--accent", "--accent-soft", "--accent-surface", "--blob-a", "--page", "--glass-sheen-strength",
    "--bg-art-opacity", "--radius", "--glass-blur", "--glass-opacity", "--zoom",
    "--border-style", "--shadow-intensity",
    # settings.js applyAppearance: the Code face (L-ui-modernisation-507), written
    # only when Appearance changes it, never per frame.
    "--mono",
    # settings.js and theme-boot.js: the splash's and lock screen's hue, at boot
    # and when an accent is picked, never per frame.
    "--opening-hue",
    # app.js: a ResizeObserver on the top bar, and the on-screen keyboard.
    "--header-h", "--keyboard-inset",
    # panel-movable.js (INBOX 1474): the app's side margins while a panel is
    # docked to a side, written when it docks, undocks, closes or the window
    # resizes (debounced 120ms), never per frame.
    "--dock-push-left", "--dock-push-right",
    # 2026-12-26, the blend design (blend.js): its docks and rail line read it from several corners; written on a
    # resize or a change of place, never per frame.
    "--line-end",
}


def test_root_custom_properties_written_from_script_are_known():
    pattern = re.compile(
        r"(?:document\.documentElement|\broot|\b_r)\.style\.setProperty\(\s*[\"'](--[\w-]+)"
    )
    found = {}
    for path in sorted((FRONTEND_DIR / "js").glob("*.js")):
        for name in pattern.findall(path.read_text(encoding="utf-8")):
            found.setdefault(name, path.name)
    unknown = {k: v for k, v in found.items() if k not in ROOT_CUSTOM_PROPERTIES}
    assert not unknown, (
        "A custom property written on <html> restyles every element in the "
        "app each time its value changes. Put it on the element that reads "
        "it, register it `inherits: false`, or add it to "
        "ROOT_CUSTOM_PROPERTIES with the reason it is never written per "
        f"frame: {unknown}"
    )
    # The detector sees the two-line form `setProperty(\n  "--keyboard-inset"`.
    assert "--keyboard-inset" in found and "--header-h" in found


def test_the_windowed_notes_list_does_not_lock_its_rows():
    """L-general-34: `windowRows` keeps only rows near the window, so `content-visibility` on them only cost.

    Scrolling 500 notes at 4x CPU (`scrolltrace.js` SCENE=notes, five runs):
    layout 478 to 575ms with the rule, 216 to 262ms without; raster 1.1 to
    1.6s against 0.8 to 1.0s; entering the tab 977ms of layout and style with
    it, 818ms without. The intent of the test it replaces (the rule is there,
    for the 61 to 31ms entry saving) moved with that measurement.
    """
    css = "\n".join(
        _strip_comments(p.read_text(encoding="utf-8"))
        for p in sorted((FRONTEND_DIR / "css").glob("*.css"))
    )
    for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]*#entry-list[^{}]*)\{([^}]*)\}", css):
        assert "content-visibility" not in m.group(2), m.group(1).strip()


def test_the_windowed_timeline_feed_does_not_lock_its_rows():
    """L492: the feed is windowed, so `content-visibility` on its rows only cost layouts.

    Each row locking and unlocking as it crossed the window's edge was a
    layout a frame: 38 to 44 layouts a second scrolling 2,096 notes, 6 to 10
    without it, with the tab's entry unchanged (430 nodes either way).
    """
    css = "\n".join(
        _strip_comments(p.read_text(encoding="utf-8"))
        for p in sorted((FRONTEND_DIR / "css").glob("*.css"))
    )
    for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]*\.timeline-row[^{}]*)\{([^}]*)\}", css):
        assert "content-visibility" not in m.group(2), m.group(1).strip()


def test_a_data_load_does_not_cross_fade_the_library():
    """`loadLibrary` renders without the View Transition.

    The fade snapshots the whole window; on every switch to Library it held
    the window for a 216 to 283ms frame gap, fading a page that was already
    changing because the tab changed.
    """
    src = _js("library.js")
    assert "renderLibrary({ quiet: true })" in _function_body(src, "async function loadLibrary()")
    assert "|| quiet)" in _function_body(src, "function renderLibrary(")


def test_timeline_rows_do_not_build_a_date_formatter_each():
    """`toLocale*String` makes a new `Intl.DateTimeFormat` per call.

    Profiled on a 300-row feed, those calls were 50ms of the 62ms the feed
    took to build. The row builder uses formatters made once.
    """
    body = _function_body(frontend_text("timeline.js"), "function timelineRowElement(")
    assert "toLocale" not in body


#: The loops that write a style and then read a layout, allowed with the
#: reason. Each such loop forces one layout of the whole page per turn.
LAYOUT_READ_AFTER_WRITE_LOOPS = {
    # Deliberate, capped at four passes (COMPOSER_FIT_PASSES): each pass
    # measures the overflow the previous trim left.
    ("app.js", "fitComposerToDock"),
    # The read is of a <pre> not yet in the document, which forces nothing.
    ("app.js", "renderTasks"),
}

_READ = re.compile(
    r"getBoundingClientRect\(|\.offset(?:Height|Width|Top|Left)\b|\.client(?:Height|Width)\b"
    r"|\.scroll(?:Height|Width)\b|getComputedStyle\("
)
_WRITE = re.compile(
    r"\.style\.[a-zA-Z]+\s*=[^=]|\.style\.setProperty\(|\.style\.cssText\s*=|"
    r"classList\.(?:add|remove|toggle)\(|\.className\s*=[^=]"
)


def _enclosing_function(src: str, at: int) -> str:
    names = list(re.finditer(r"^(?:async\s+)?function\s+(\w+)", src[:at], flags=re.M))
    return names[-1].group(1) if names else "?"


def _loop_bodies(src: str):
    """Yield (offset, body) for every braced `for (...) {` and `forEach(x => {`."""
    for m in re.finditer(r"\bfor\s*\(|\.forEach\(\s*(?:\([^)]*\)|\w+)\s*=>", src):
        at = m.end()
        if m.group(0).startswith("for"):
            depth = 1
            while at < len(src) and depth:
                depth += {"(": 1, ")": -1}.get(src[at], 0)
                at += 1
        while at < len(src) and src[at] in " \t\n":
            at += 1
        if at >= len(src) or src[at] != "{":
            continue  # a one-statement loop: no block to look inside
        open_at = at
        depth = 0
        for i in range(open_at, min(len(src), open_at + 20000)):
            if src[i] == "{":
                depth += 1
            elif src[i] == "}":
                depth -= 1
                if depth == 0:
                    yield m.start(), src[open_at:i]
                    break


def test_no_loop_reads_layout_after_writing_style():
    """Read everything, then write everything.

    `sizeDashWidgets` set a widget's span, read its height and set it again,
    once per widget: every read paid for a layout the write before it had
    dirtied. Profiled on a switch to the dashboard, 14.7ms of a 22ms switch.
    """
    offenders = []
    for path in sorted((FRONTEND_DIR / "js").glob("*.js")):
        if path.name in ("sw.js", "graph-worker.js"):
            continue
        # Comments blanked to the same length, so offsets still give lines.
        src = re.sub(r"//[^\n]*", lambda m: " " * len(m.group(0)), path.read_text(encoding="utf-8"))
        for at, body in _loop_bodies(src):
            write = _WRITE.search(body)
            if write and _READ.search(body, write.end()):
                #: The pieces of the old app.js answer to app.js's allowances.
                owner = "app.js" if app_js_family(path) else path.name
                key = (owner, _enclosing_function(src, at))
                if key not in LAYOUT_READ_AFTER_WRITE_LOOPS:
                    offenders.append(f"{path.name}:{src.count(chr(10), 0, at) + 1} in {key[1]}")
    assert not offenders, (
        "A loop that writes a style and then reads a layout forces one layout "
        "of the whole page per turn. Read first, then write:\n" + "\n".join(offenders)
    )


def test_the_loop_detector_knows_the_shape():
    thrash = "function f(){ for (const c of cs) { c.style.height = '1px'; h.push(c.offsetHeight); } }"
    batched = "function f(){ for (const c of cs) c.style.height = '1px'; const h = cs.map((c) => c.offsetHeight); }"
    assert any(_WRITE.search(b) and _READ.search(b, _WRITE.search(b).end()) for _, b in _loop_bodies(thrash))
    assert not any(_WRITE.search(b) and _READ.search(b, _WRITE.search(b).end()) for _, b in _loop_bodies(batched))


def test_the_dashboard_measures_its_widgets_in_one_pass():
    js = frontend_text("dashboard.js")
    #: The reads are `sizeDashWidgets.read` (the shared observer's job calls it in its read phase), the writes the function.
    body = _function_body(js, "sizeDashWidgets.read = function sizeDashWidgetsRead()") + _function_body(js, "function sizeDashWidgets(plan")
    assert "getBoundingClientRect" in body and ".map(" in body


# --- `.hidden` before a featureless subject (2026-11-21) ----------------------
#
# The same whole-subtree cost from the commonest class in the app. Blink files
# a rule under the classes in each of its compounds; for `.hidden > *` or
# `.menu:not(.hidden) > :nth-child(2)` the subject names nothing it can look
# for, so a `hidden` toggle on ANY element restyles all of that element's
# descendants. Ten such rules (the action menu's row delays and the overlay
# card's sink) made every Settings pane switch restyle the whole pane: 775
# elements on Tools, 1,791 on Help, 72 to 94 ms at 4x CPU in the first frame;
# with them rewritten, a `hidden` toggle on a pane restyles 10 ms of it.
# A subject with a class, id, attribute or tag is fine: the browser looks for
# those few elements instead.


def _nested_selectors(text: str):
    """Yield (line, selector) with CSS nesting resolved (`&`, or a descendant)."""
    text = _strip_comments(text)
    stack, start = [], 0
    for i, ch in enumerate(text):
        if ch == "{":
            prelude = text[start:i].strip()
            parent = next((s for s in reversed(stack) if s is not None), None)
            if prelude and not prelude.startswith("@"):
                sels = [s.strip() for s in _split_top(prelude, ",")]
                if parent:
                    sels = [s.replace("&", f":is({p})") if "&" in s else f"{p} {s}" for p in parent for s in sels]
                stack.append(sels)
                for s in sels:
                    yield text.count("\n", 0, i) + 1, s
            else:
                stack.append(None)
            start = i + 1
        elif ch in "};":
            if ch == "}" and stack:
                stack.pop()
            start = i + 1


_HIDDEN = re.compile(r"\.hidden(?![\w-])")


def _featureless(compound: str) -> bool:
    """True when a compound names no class, id, attribute or tag for the browser to look for."""
    rest = compound
    while True:
        cut = re.sub(r":(?:not|nth-[a-z-]+)\([^()]*\)", "", rest)
        if cut == rest:
            break
        rest = cut
    rest = re.sub(r"::?[a-z-]+(?!\()", "", rest).replace("*", "")
    return not re.search(r"[.#\[]|^[a-z]|\(", rest)


def _hidden_before_featureless(selector: str) -> bool:
    norm = re.sub(r"\s*([>+~])\s*", r" \1 ", selector.strip())
    tokens = [t for t in _split_top(norm, " ") if t]
    compounds = []
    for tok in tokens:
        if tok in (">", "+", "~"):
            if compounds:
                compounds[-1] = (compounds[-1][0], tok)
            continue
        compounds.append((tok, " "))
    if len(compounds) < 2 or not _featureless(compounds[-1][0]):
        return False
    return any(comb in (" ", ">") and _HIDDEN.search(c) for c, comb in compounds[:-1])


def _arguments(selector: str):
    """Every selector written inside a `:not()`, `:is()`, `:where()` or `:has()`, at any depth."""
    for m in re.finditer(r":(?:not|is|where|has)\(", selector):
        depth, end = 1, m.end()
        while depth and end < len(selector):
            depth += {"(": 1, ")": -1}.get(selector[end], 0)
            end += 1
        yield from _split_top(selector[m.end() : end - 1], ",")


def test_the_hidden_detector_reads_inside_a_not():
    """2026-12-26: four board rules held `:where(:not(.overlay.hidden > *))` in the Library's sheet, so once the Library had
    been opened every `hidden` toggle in the app restyled a whole subtree again: a press on Chat, 543 elements for 300."""
    inner = list(_arguments(".wb-grip:where(:not(:where(.a, .b).hidden > *, .c))"))
    assert any(_hidden_before_featureless(s) for s in inner)


def test_the_hidden_detector_knows_the_shape():
    assert _hidden_before_featureless(".action-menu:not(.hidden) > :nth-child(2)")
    assert _hidden_before_featureless(":where(.modal-overlay, #palette-overlay).hidden > *")
    assert _hidden_before_featureless(".x.hidden ::before")
    assert not _hidden_before_featureless("#tab-chat:not(.hidden) > .layout")
    assert not _hidden_before_featureless(".a:has(> .b:not(.hidden)) > :is(.c, .d)")
    assert not _hidden_before_featureless(".a.hidden + *")
    assert not _hidden_before_featureless(".panel:not(.hidden)")
    flat = list(_nested_selectors(".o.hidden { opacity: 0; & > * { scale: 1; } }"))
    assert [s for _, s in flat] == [".o.hidden", ":is(.o.hidden) > *"]


def test_no_hidden_class_before_a_featureless_subject():
    offenders = []
    for path in sorted((FRONTEND_DIR / "css").glob("*.css")):
        for line, selector in _nested_selectors(path.read_text(encoding="utf-8")):
            if any(map(_hidden_before_featureless, (selector, *_arguments(selector)))):
                offenders.append(f"{path.name}:{line}: {selector}")
    assert not offenders, (
        "`.hidden` in an ancestor compound, with a subject that names no class, id, attribute or tag, "
        "makes every `hidden` toggle in the app restyle a whole subtree (see above). Name the subject's "
        "class, or have the hidden element set a custom property its children read:\n" + "\n".join(offenders)
    )


def _rules(pattern: str):
    for path in sorted((FRONTEND_DIR / "css").glob("*.css")):
        for m in re.finditer(r"([^{};]+)\{([^{}]*)\}", _strip_comments(path.read_text(encoding="utf-8"))):
            if re.search(pattern, m.group(2)):
                yield path.name, " ".join(m.group(1).split()), m.group(2)


def test_an_inherited_colour_is_not_mixed_again_on_every_element():
    """L-general-6454: `scrollbar-color` inherits, so `*` set it 1,960 times a restyle; the root and the lock screen do now.

    A setting's press at 1x: 92ms of style with it on `*`, 80ms without.
    """
    everywhere = [f"{name}: {sel}" for name, sel, _ in _rules(r"scrollbar-color\s*:") if "*" in sel.split(",")]
    assert not everywhere, everywhere
    assert any(":root" in sel and "#lock-overlay" in sel for _, sel, _ in _rules(r"scrollbar-color\s*:"))


def test_a_fold_of_appearance_off_screen_is_not_restyled():
    """L-general-6454: with its folds open Appearance is 1,450 of the window's 1,960 elements (85ms of style to 25ms)."""
    held = [body for _, sel, body in _rules("content-visibility") if sel == "#settings-appearance .settings-group[open]::details-content"]
    assert len(held) == 1 and "auto" in held[0]
    #: Without a size to stand in for the body, the page's own height jumps as folds come near.
    assert re.search(r"contain-intrinsic-size:\s*auto \d+px", held[0])


def test_the_same_custom_css_again_does_not_swap_the_sheet():
    """`applyAppearance` comes through `applyCustomCss` on every press, and an equal sheet swapped in restyles the page."""
    body = _function_body(_js("settings.js"), "function applyCustomCss(")
    assert body.index("applyCustomCss.now ===") < body.index("userCssSheet.replaceSync(")


def test_settings_keeps_the_theme_s_quiet_text_over_a_picture():
    """Source text: what a write restyles is timing. L-general-6459: the background's switch deepened `--muted` on <body>, so
    every row of Settings was styled again (55 ms at 1x, 19 with the window keeping the theme's own)."""
    body = _function_body(_js("bg-art-scenes.js"), "function quietText(")
    assert "document.body, up && DEEPER_TEXT" in body and '$("settings-modal"), up && "var(--muted-theme)"' in body


def test_the_deeper_quiet_text_follows_a_theme_by_itself():
    """Source text: what a write restyles is timing. L-general-6850: written as a colour worked out from the theme's, it had to be
    written again a frame after each new theme, and the whole page was styled a second time (106 to 143 ms at 4x)."""
    js = _js("bg-art-scenes.js")
    assert "const DEEPER_TEXT = `color-mix(in srgb, var(--muted-theme), var(--ink) ${DEEPER * 100}%)`" in js
    assert "rgb(" not in _function_body(js, "function deeper(")
    assert [sel for _, sel, _ in _rules(r"--muted-theme\s*:\s*var\(--muted\)")] == [":root"]


# --- A child's place before, or on, a featureless subject (2026-12-26) ---------
#
# The browser keeps one shared list for every `:nth-*()` in the app and one for
# every `:first-child` and `:last-child` in an ancestor: what to restyle when a
# child comes or goes. A subject that names nothing it can look for makes that
# shared list say "everything below", for every such insert on every surface.
# `.thinking-fold > :last-child > :last-child` and the menus' `> :nth-child(2)`
# did: one element added at the end of the Notes page restyled 1,643 elements
# (20 ms at 1x), 184 (3.7 ms) with the 30 such rules naming what they style.

_PLACE_BEFORE = re.compile(r":(?:first|last|only)-(?:child|of-type)")
_PLACE_COUNTED = re.compile(r":nth-[a-z-]+\(")


def _compounds(selector: str) -> list[str]:
    norm = re.sub(r"\s*([>+~])\s*", r" \1 ", selector.strip())
    return [t for t in _split_top(norm, " ") if t and t not in (">", "+", "~")]


def _names_something(compound: str) -> bool:
    """True when every element the compound can match has a class, id, attribute or tag it names."""
    rest = compound
    while m := re.search(r":(is|where)\(", rest):
        depth, end = 1, m.end()
        while depth and end < len(rest):
            depth += {"(": 1, ")": -1}.get(rest[end], 0)
            end += 1
        if all(_names_something(_compounds(s)[-1]) for s in _split_top(rest[m.end() : end - 1], ",")):
            return True
        rest = rest[: m.start()] + rest[end:]
    return not _featureless(rest)


def _place_with_featureless(selector: str) -> bool:
    parts = _compounds(selector)
    if _names_something(parts[-1]):
        return False
    return any(map(_PLACE_COUNTED.search, parts)) or any(map(_PLACE_BEFORE.search, parts[:-1]))


def test_the_place_detector_knows_the_shape():
    assert _place_with_featureless(".thinking-fold > :last-child > :last-child")
    assert _place_with_featureless(".action-menu > :nth-child(2)")
    assert _place_with_featureless(".a > :is(.b, :nth-child(3)):nth-child(2)")
    assert _place_with_featureless(".switch-table tr:last-child > *")
    assert not _place_with_featureless(".action-menu > :is(.menu-item, .menu-sep):nth-child(2)")
    assert not _place_with_featureless(".record-meta > :not(:first-child)::before")
    assert not _place_with_featureless(".a > li:last-child > :is(td, th)")


def test_no_place_among_children_with_a_featureless_subject():
    offenders = []
    for path in sorted((FRONTEND_DIR / "css").glob("*.css")):
        for line, selector in _nested_selectors(path.read_text(encoding="utf-8")):
            if _place_with_featureless(selector):
                offenders.append(f"{path.name}:{line}: {selector}")
    assert not offenders, (
        "A child's place (`:nth-*()` anywhere, `:first-child` or `:last-child` in an ancestor) with a subject that names "
        "no class, id, attribute or tag makes every insert in the app restyle its whole page (see above). Name what "
        "the rule styles:\n" + "\n".join(offenders)
    )
