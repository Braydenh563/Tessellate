"""Spacing stays on the scale (roadmap §35L).

Asked for repeatedly, and in the end bluntly:

> *"the way spacing, alignment and margins of all the ui features in each tab
> aren't consistent and it changes each tab. I want the UI across the
> application to be very professional, consistent and clean. not to look like
> it is just a bunch of ai generated slop features joined together."*

That description was accurate, and the cause was structural rather than
cosmetic: `style.css` had 667 margin/padding/gap declarations across more than
twenty-five distinct values, seven of them between 0.3rem and 0.6rem, all
meaning "a small gap", all slightly different, and each one a place where two
things that should line up nearly do.

**This test is the part that makes the fix hold.** Extracting a scale and
converting the file is a one-off; without something that fails, the next tab
built in any session after reaches for whatever looks right at the time and the
drift starts again. §35L calls this out explicitly: "a lint that fails on a raw
px margin or padding outside the token block, so tab seven cannot reintroduce
the problem. This is the step that makes it stick; without it this section will
be rewritten in six months."

The scale is deliberately generous, nine steps, fitted to the distribution
that was already in the file rather than imposed on it, so adopting it moved
nothing by more than 0.1rem. If a value genuinely needs to be off-scale, add it
to ALLOWED with the reason. Being made to write the reason is the point.
"""

from __future__ import annotations

import re
from collections import Counter

from tests._css_paths import FRONTEND_DIR, css_text

#: The scale, in rem. Mirrors the --space-* custom properties in :root.
SCALE = {0.05, 0.1, 0.15, 0.25, 0.4, 0.5, 0.6, 0.8, 1.0, 1.25, 1.5, 2.0}

#: Off-scale values that earn their place. Keep this list short, and keep the
#: reasons real: an entry with a vague reason is a value that should have been
#: snapped to the scale instead.
ALLOWED = {
    # Indent steps for the document outline: each level is one nesting depth,
    # and they have to stay evenly spaced relative to each other rather than
    # land on a scale built for gaps between unrelated things.
    1.65,
    2.4,
    # A negative pull-back that cancels a list's own indent exactly.
    1.1,
    # The chat's reading column (`#chat-messages`, 04-chat-dock-appearance.css): a width a pane is padded in to,
    # an answer line of about 92 characters over the card's 82% share, not a gap between things.
    56.0,
}

SPACING = re.compile(
    r"\b(?:margin|padding|gap|row-gap|column-gap)"
    r"(?:-top|-right|-bottom|-left|-inline|-block)?\s*:\s*([^;{}]+);"
)
VALUE = re.compile(r"(?<![\w.-])(-?[0-9]*\.?[0-9]+)rem\b")


def _stylesheet() -> str:
    """All of CSS_FILES (see tests/_css_paths.py), comments stripped.

    The comments here explain layout decisions, so they quote lengths, and a
    naive scan reads those as real declarations. `test_frontend_ids.py` had to
    learn the same lesson about markup comments quoting ids.
    """
    return re.sub(r"/\*.*?\*/", "", css_text(), flags=re.S)


def _offenders() -> Counter:
    text = _stylesheet()
    found: Counter = Counter()
    for declaration in SPACING.findall(text):
        for raw in VALUE.findall(declaration):
            size = abs(float(raw))
            if size and size not in SCALE and size not in ALLOWED:
                found[size] += 1
    return found


def test_every_spacing_value_is_on_the_scale():
    offenders = _offenders()
    assert not offenders, (
        "These margin/padding/gap values are off the spacing scale:\n  "
        + "\n  ".join(f"{size}rem: used {n}×" for size, n in sorted(offenders.items()))
        + "\n\nUse a --space-* step (see :root in style.css). If the value is "
        "genuinely special, add it to ALLOWED in this file with the reason."
    )


#: A px length in a spacing property. `-` before the number is excluded, so a
#: negative pull-back that centres a sized element on its anchor (`margin:
#: -22px 0 0 -22px`) is not a gap and is not read. The property name must start
#: a word (`overflow-clip-margin` is not a margin).
PX_SPACING = re.compile(
    r"(?<![\w-])(?:margin|padding|gap|row-gap|column-gap)"
    r"(?:-top|-right|-bottom|-left|-inline|-block)?\s*:\s*([^;{}]+);"
)
PX_VALUE = re.compile(r"(?<![\w.-])([0-9]*\.?[0-9]+)px\b")
#: 1px and 2px are the hairline and ring compensations (a border or focus ring
#: that sits inside the padding); every other px gap is a --space-* step.
PX_HAIRLINE = {0.0, 1.0, 2.0}


def _px_offenders() -> Counter:
    found: Counter = Counter()
    for declaration in PX_SPACING.findall(_stylesheet()):
        # calc/min/max/clamp mix a token with a px measurement (a target floor,
        # a viewport share): the px there is a size, not a gap.
        if re.search(r"\b(?:calc|min|max|clamp)\(", declaration):
            continue
        for raw in PX_VALUE.findall(declaration):
            if float(raw) not in PX_HAIRLINE:
                found[f"{raw}px"] += 1
    return found


#: The steps of the scale, in rem: a literal one of these is a token written out.
STEPS = {0.25: 1, 0.4: 2, 0.5: 3, 0.6: 4, 0.8: 5, 1.0: 6, 1.25: 7, 1.5: 8, 2.0: 9}


def test_a_spacing_step_is_written_as_its_token():
    """A step written as its rem (`padding: 0.8rem`) is on the scale but deaf to
    the density setting: 457 such literals stayed comfortable under compact
    (UI pass 2026-12-21). Inside calc/min/max/clamp the rem is a size (a control
    height, a chip), not a gap, and stays a literal."""
    found: Counter = Counter()
    for declaration in SPACING.findall(_stylesheet()):
        if re.search(r"\b(?:calc|min|max|clamp)\(", declaration):
            continue
        for raw in VALUE.findall(declaration):
            step = STEPS.get(abs(float(raw)))
            if step:
                found[f"{raw}rem is var(--space-{step})"] += 1
    assert not found, f"spacing steps written as rem literals: {dict(found)}"


def test_no_gap_is_a_positive_px_literal():
    """The rem scale above never read px, so `gap: 3px` and `padding-left:
    8px` sat beside the tokens unseen (UI_MODERNISATION_PLAN 13.1 row 3). A
    gap is a `--space-*` step so the density setting moves it."""
    offenders = _px_offenders()
    assert not offenders, (
        "These margin/padding/gap values are px literals, not --space-* steps:\n  "
        + "\n  ".join(f"{size}: used {n}×" for size, n in sorted(offenders.items()))
    )


def test_the_scale_is_actually_declared():
    """The test and the stylesheet must agree, or this passes while the
    properties it is protecting have been renamed out from under it."""
    text = _stylesheet()
    # The steps are wrapped in calc(... * var(--density)) so one setting can
    # tighten the whole scale, the base value is what has to be on it.
    declared = {
        float(m)
        for m in re.findall(r"--space-\d+:\s*(?:calc\()?([0-9.]+)rem", text)
    }
    assert declared, "no --space-* custom properties found in style.css"
    assert declared <= SCALE, f"declared but not in SCALE: {sorted(declared - SCALE)}"


def test_the_scale_did_not_quietly_grow():
    """Nine steps is a scale; twenty is the problem this replaced. A new step
    should be a deliberate decision, not something that accretes."""
    text = _stylesheet()
    assert len(re.findall(r"--space-\d+:", text)) <= 10


# --- type ---------------------------------------------------------------------

#: The type scale, in rem. Mirrors the --text-* custom properties.
TYPE_SCALE = {0.7, 0.75, 0.8, 0.85, 0.92, 1.0, 1.15, 1.3, 1.5, 2.2}

#: Single hero elements, each the only thing at its size. A display size is a
#: deliberate one-off, not a step other components should reach for.
TYPE_ALLOWED = {2.4, 2.6, 2.8}

FONT_SIZE = re.compile(r"\bfont-size\s*:\s*([^;{}]+);")


def test_every_font_size_is_on_the_scale():
    """Thirty-seven distinct sizes, nine of them between 0.74 and 0.85rem.

    Text that is *almost* the same size in two adjacent components is the
    texture the report called "a bunch of ai generated slop features joined
    together", nothing quite lines up, and no size means anything because
    every one is slightly its own.
    """
    offenders = Counter()
    for declaration in FONT_SIZE.findall(_stylesheet()):
        for raw in VALUE.findall(declaration):
            size = abs(float(raw))
            if size and size not in TYPE_SCALE and size not in TYPE_ALLOWED:
                offenders[size] += 1
    assert not offenders, (
        "Off-scale font sizes:\n  "
        + "\n  ".join(f"{s}rem: used {n}×" for s, n in sorted(offenders.items()))
        + "\n\nUse a --text-* step (see :root in style.css)."
    )



def test_a_font_size_on_the_ramp_is_written_as_its_token():
    """UI_MODERNISATION Phase 13 decision 11: the rem escape is closed.

    152 sizes were the ramp's own values written as literals (0.8rem 48
    times, 0.85rem 34, 0.92rem 25, 0.75rem 25), so a change to the ramp
    missed a third of the app. A size on the ramp is its `--text-*` token;
    only the hero one-offs in TYPE_ALLOWED stay literal.
    """
    literal = Counter()
    for declaration in FONT_SIZE.findall(_stylesheet()):
        for raw in VALUE.findall(declaration):
            size = abs(float(raw))
            if size and size not in TYPE_ALLOWED:
                literal[size] += 1
    assert not literal, (
        "Font sizes written as rem literals:\n  "
        + "\n  ".join(f"{s}rem: used {n}x" for s, n in sorted(literal.items()))
        + "\n\nWrite the --text-* token of that size (docs/DESIGN.md, Type)."
    )

# --- corners ------------------------------------------------------------------

RADIUS = re.compile(r"\bborder(?:-[a-z]+)?-radius\s*:\s*([^;{}]+);")
PX = re.compile(r"(?<![\w.-])([0-9]+)px\b")


def test_no_corner_is_hard_coded_in_pixels():
    """Corners have to follow the slider in Settings, Appearance.

    Everything rounded used to be one of twelve hard-coded pixel values, none
    of which moved when that slider did, so choosing square corners squared
    the cards and left every chip, popup and button rounded, and adjacent
    surfaces at 8px and 10px read as belonging to different applications.

    The tiers are multiples of --radius, so this is a property about the whole
    interface responding to one setting, not only about consistency.
    """
    offenders = Counter()
    for declaration in RADIUS.findall(_stylesheet()):
        # calc(var(--radius) * 0.6) is the point, not a violation.
        if "var(--radius" in declaration:
            continue
        for raw in PX.findall(declaration):
            offenders[int(raw)] += 1
    assert not offenders, (
        "Hard-coded corner radii:\n  "
        + "\n  ".join(f"{px}px: used {n}×" for px, n in sorted(offenders.items()))
        + "\n\nUse --radius-sm / --radius-md / --radius-lg / --radius-pill."
    )


def test_the_corner_tiers_are_derived_from_the_setting():
    """If a tier is ever pinned to a constant, the slider silently stops
    reaching whatever uses it, which is the bug this replaced."""
    text = _stylesheet()
    for tier in ("--radius-sm", "--radius-md", "--radius-lg"):
        line = re.search(rf"{tier}:\s*([^;]+);", text)
        assert line, f"{tier} is not declared"
        assert "var(--radius)" in line.group(1), f"{tier} does not follow --radius"


#: A radius written as a tier minus a length: the shape of a hand-picked inner
#: corner. `- 1px` is exempt and is a different thing (see the test).
HAND_PICKED_INNER = re.compile(r"calc\(\s*var\(--radius[a-z-]*\)\s*-([^)]+)\)")


def test_an_inner_corner_uses_the_concentric_token():
    """A shape inside a rounded container is concentric or it is wrong.

    UI_MODERNISATION_PLAN Phase 10 / INBOX 101, from the HIG: "rounded shapes
    that are concentric to their containers". The inner radius is the outer
    one minus the padding between them, which is `--radius-inner`. Picking a
    number instead breaks the relationship at every radius except the one it
    was eyeballed at, and the radius is a user setting.

    `calc(var(--radius-lg) - 1px)` is deliberately allowed and is not the same
    thing: three rules square off the top corners of a panel inside a 1px
    border, where the subtraction is the border's own width rather than a
    guess at an inset.
    """
    offenders = Counter()
    for declaration in RADIUS.findall(_stylesheet()):
        for raw in HAND_PICKED_INNER.findall(declaration):
            if raw.strip() == "1px":
                continue
            offenders[raw.strip()] += 1
    assert not offenders, (
        "Hand-picked inner radii:\n  "
        + "\n  ".join(f"minus {v}: used {n}×" for v, n in sorted(offenders.items()))
        + "\n\nUse var(--radius-inner)."
    )


def test_the_concentric_token_follows_the_setting():
    """Same reason the three tiers do: pin it to a constant and the slider
    stops reaching every inner corner in the app at once."""
    line = re.search(r"--radius-inner:\s*([^;]+);", _stylesheet())
    assert line, "--radius-inner is not declared"
    assert "var(--radius)" in line.group(1), "--radius-inner does not follow --radius"
    # A negative radius is invalid where it is *used*, so the declaration is
    # dropped and the element inherits something unrelated. At the square end
    # of the slider --radius is 2px and the subtraction is negative.
    assert "max(" in line.group(1), (
        "--radius-inner needs a floor of 0px: --radius goes down to 2px and a "
        "negative border-radius is an invalid declaration, not a square corner"
    )


# --- the page shell -----------------------------------------------------------

#: Containers that sit directly inside a tab page. Each one used to draw its
#: own outer gutter, and no two agreed, see .tab-page in style.css.
#:
#: The four dashboard rows joined this list after the gutter they draw was
#: *photographed* rather than found by the lint: the hero banner began at x=32
#: and every row beneath it at x=64, on the same screen, because each added
#: 2rem of its own on top of --page-gutter. One tab disagreeing with itself is
#: worse than two tabs disagreeing with each other, both edges are visible at
#: once: and the rule this file already enforced would have caught it if the
#: list had named them.
PAGE_CONTAINERS = (
    ".layout",
    ".doc-layout",
    ".dash-hero",
    ".reminders-card",
    "#graph-card",
    ".dash-quicklinks",
    ".dash-dock",
    ".dash-editbar",
    "#dash-grid",
)

#: Selectors with no background of their own: a pure wrapper's padding is an
#: outer inset by another name, so both properties are checked. A container
#: that paints something, .dash-hero is a visible panel, owns its padding.
#:
#: `.dash-toolbar` moved off this list when it became a bar. It was a pure
#: wrapper: transparent, no edge, no radius, two 28px controls sitting loose
#: between the stats strip and the grid, which is what docks.md section 3 left
#: open about it. The consistency rules (07-whiteboard-misc.css since UI plan 13b) give it the same surface every other
#: head row in the app draws, so it paints, and by this list's own stated
#: distinction a container that paints owns its padding. The membership test is
#: "does it have a background", not "is it on the Dashboard": moving it is the
#: rule being applied, not widened.
#: The stat strip, a pure wrapper, left the page with INBOX 436; the edit
#: line that replaced the toolbar is one too.
PURE_WRAPPERS = frozenset({".layout", ".doc-layout", ".dash-quicklinks", ".dash-editbar", "#dash-grid"})


def test_no_page_draws_its_own_outer_gutter():
    """Seven tabs had four gutter treatments between them.

    The side inset was 2rem in five separate rules, but the space above the
    first element was 1rem on Notes and Chat, 0 on Documents and 0.8rem on the
    Dashboard, Reminders and Graph, each *on top of* .tab-page's own 0.8rem.
    Content therefore began 1.8rem down one tab and 0.8rem down the next,
    which is the page-level form of "spacing… changes each tab".

    A page container may set its internal gap. The distance from the window is
    the shell's business, and only the shell's.
    """
    text = _stylesheet()
    offenders = []
    for selector in PAGE_CONTAINERS:
        # `margin` is what holds a box away from the window, so a horizontal
        # margin on a page container *is* a gutter however it is spelled.
        # `padding` is internal: .dash-hero is a visible panel and its own
        # padding is none of the shell's business: except on the pure
        # wrappers, which have no background and nothing to pad.
        props = "padding|margin" if selector in PURE_WRAPPERS else "margin"
        # Leading whitespace is allowed so a rule *inside* a media query is
        # checked too. That is not hypothetical: the dashboard's 720px block
        # re-declared `margin: 0.8rem 1rem 0`, putting the gutter back on
        # exactly the screens with the least room for it, and the anchored
        # pattern never saw it.
        # The boundary stops a prefix from matching a longer name, without it
        # `.dash-hero` claims `.dash-hero-emblem` and reports its rules under
        # the wrong selector.
        for m in re.finditer(
            rf"(?m)^\s*{re.escape(selector)}(?![\w-])[^{{,]*\{{([^}}]*)\}}", text
        ):
            for prop, value in re.findall(rf"\b({props})\s*:\s*([^;]+);", m.group(1)):
                parts = value.split()
                horizontal = parts[1] if len(parts) > 1 else parts[0]
                if horizontal not in ("0", "auto"):
                    offenders.append(f"{selector} {{ {prop}: {value}; }}")
    assert not offenders, (
        "These page containers set their own outer inset:\n  "
        + "\n  ".join(offenders)
        + "\n\nThe gutter belongs to .tab-page (--page-gutter). Set only the "
        "internal gap here."
    )


def test_the_shell_is_declared_once_and_responsively():
    """One place to tighten on a narrow window. Per-page media queries shrinking
    to different numbers is how the desktop drift got reproduced on mobile."""
    text = _stylesheet()
    for token in ("--page-gutter", "--page-top", "--page-bottom"):
        assert f"{token}:" in text, f"{token} is not declared"
        assert f"var({token})" in text, f"{token} is declared but never used"
    assert "padding: var(--page-top) var(--page-gutter) var(--page-bottom);" in text


# --- colour -------------------------------------------------------------------

#: Tokens whose fallback is legitimate: a font stack has to name real families,
#: an opacity needs a number when the art is off, and --bar-scale is not a
#: design token at all, it's set inline, per bar, per frame, by
#: startMicLevelMeter() in app.js, so its "declaration" is JS, not this
#: stylesheet.
#:
#: --wb-map-edge-colour is the same shape and arrived the same way: a mind
#: map's edge takes its branch's colour, written per element by the map
#: renderer with `el.style.setProperty`, and falls back to the accent for an
#: edge whose branch has none. It is written that way rather than as a
#: `stroke` attribute because a stylesheet declaration beats an attribute and
#: the attribute version was dead markup, which is what
#: `tests/test_svg_paint_attributes.py` now catches.
#:
#: --dock-push-left and --dock-push-right (INBOX 1474) are written on the root
#: by `panelPushSync` (panel-movable.js) only while a panel is docked to a
#: side; the 0px fallback is the whole app when none is, and declaring them
#: would take two of the token budget for a value no stylesheet owns.
FALLBACK_ALLOWED = {
    "--dock-push-left",
    "--dock-push-right",
    "--mono",
    "--ui-font",
    "--bg-art-opacity",
    "--modal-bg",
    "--chip-bg",
    "--bar-scale",
    "--wb-map-edge-colour",
    "--pane-dock-h",  # set by ensurePaneTabs (settings-controls-panes.js) from measured heights; 0px is a pane with no dock or row
    "--pane-stick-h",  # same writer: dock plus jump row
    "--grip-gap",  # set per grip by panelGripRoom (panel-movable.js) as minus the panel's own row gap; 0px is a panel with none
    "--written-at",  # set per part by documents-written.js from where its words start; 0px is a date over its words
    "--written-run",  # same writer: how far down that part runs
    "--desk-wave",  # set inline per frame by scripts/render_desk_frames.js only; the fallback is the idle wave
}

VAR_WITH_FALLBACK = re.compile(r"var\(\s*(--[\w-]+)\s*,")
#: A registered property (`@property --x { initial-value: ... }`) is declared
#: on every element, so it counts: the Atlas companion's pose and lean
#: properties are registered not to inherit (07-whiteboard-misc.css says why).
DECLARED = re.compile(r"(?m)^\s*(?:@property\s+)?(--[\w-]+)\s*[:{]")


def test_no_token_is_used_with_a_dead_fallback():
    """`var(--danger, #e2534b)` in six rules, and `--danger` declared nowhere.

    All six therefore rendered the hard-coded red in *both* themes, ignoring
    the theme-aware `--error` that already existed and is a different colour in
    dark mode. `var(--text-muted, inherit)` was the same bug quieter still, it
    simply inherited, so the text was never muted at all.

    A fallback on a token that IS declared is dead code with a sharper edge: it
    looks like a safety net and is actually a way for a rename to silently stop
    applying, since the rule keeps working while quietly showing the wrong
    colour. Either the token exists, use it plainly, or it does not, and the
    fallback is hiding a bug.
    """
    text = _stylesheet()
    declared = set(DECLARED.findall(text))
    offenders = sorted(
        {
            name
            for name in VAR_WITH_FALLBACK.findall(text)
            if name not in FALLBACK_ALLOWED
        }
    )
    detail = [
        f"{name}: {'declared, so the fallback is dead code' if name in declared else 'NOT DECLARED, so the fallback is what renders'}"
        for name in offenders
    ]
    assert not offenders, "Tokens used with a fallback:\n  " + "\n  ".join(detail)


#: `var(--x)` with no fallback. The fallback form is the sibling test's job.
VAR_NO_FALLBACK = re.compile(r"var\(\s*(--[\w-]+)\s*\)")


def test_every_token_the_stylesheet_uses_is_declared_somewhere():
    """A `var(--x)` with no fallback and no declaration renders as *nothing*.

    The sibling test above only sees tokens written with a fallback, and that
    gap cost the app a visible bug: `.glass` set `background: var(--bg-glass)`
    against a token no theme declares. It resolved to the guaranteed-invalid
    value, computed to transparent, and, sitting after `.card` at equal
    specificity: won, so every `class="card glass"` element in the app painted
    no background at all. The command palette showed an input and a hint
    floating over the page with no surface behind them.

    Undeclared-with-a-fallback is a wrong colour; undeclared-without-one is an
    erased declaration that can take a working rule down with it. This catches
    the second kind.
    """
    text = _stylesheet()
    declared = set(DECLARED.findall(text))
    # Set from JavaScript rather than in the stylesheet (`--glide-w`, `--glide-h`: glideStrip, shell-reminders.js:344, paid for the five `--layer-*` bases). Each one is written
    # with `setProperty` on an element, so the sheet never declares it. `--sw-*` (L-general-173, paying for
    # `--layer-stuck`): every `.theme-preview` that draws them gets all three from its palette
    # (settings-appearance.js; all 13 palettes carry card, accent and border in both themes), so the
    # `:root` defaults never rendered. `--stay-*`: `pageArrives` (navigation-tabs.js) sets the four on the page being
    # left, in the line before the class that reads them.
    SET_BY_JS = {"--zoom", "--density", "--glass-blur", "--radius", "--page", "--bg-art-opacity", "--glide-w", "--glide-h", "--stay-top", "--stay-left", "--stay-width", "--stay-height", "--sw-card", "--sw-border", "--sw-accent"}
    #: The late sheets and the scripts read tokens too: `var(--danger)` and `var(--text-color)` hid there.
    from tests._css_paths import CSS_DIR

    late = "\n".join(_no_comments(p.read_text(encoding="utf-8")) for p in CSS_DIR.glob("*.css"))
    scripts = "\n".join(
        line for p in (CSS_DIR.parent / "js").rglob("*.js")
        for line in p.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("//")
    )
    declared |= set(re.findall(r"(--[\w-]+)\s*:", late + scripts)) | set(re.findall(r"""["'`](--[\w-]+)["'`]""", scripts))
    used = set(VAR_NO_FALLBACK.findall(text + late + scripts))
    missing = sorted({n for n in used if n not in declared} - SET_BY_JS)
    assert not missing, (
        "These tokens are used but declared nowhere, so they render as nothing "
        "and can override a rule that worked:\n  " + "\n  ".join(missing)
    )


def test_the_semantic_colour_set_is_complete_in_both_themes():
    """Every state colour needs a dark-mode value, or a component using it is
    unreadable on one of the two themes the app ships with."""
    text = _stylesheet()
    for token in ("--ok", "--warn", "--error", "--accent", "--muted", "--ink"):
        assert len(re.findall(rf"(?m)^\s*{token}\s*:", text)) >= 2, (
            f"{token} is declared once, it needs a dark-mode value too"
        )


def test_density_is_a_multiplier_over_the_scale():
    """It used to be nine rules in two places, each re-stating literal paddings
    for the four components somebody happened to remember, .card, .layout,
    .dash-hero and .entry-list li. So "compact" tightened those four and left
    every dialog, chip row, toolbar and settings pane at comfortable.

    Multiplying the scale means the setting reaches everything spaced by a
    token, which after §35L is everything. A density rule that names a
    component is that regression coming back.
    """
    text = _stylesheet()
    assert "--density: 1;" in text
    steps = re.findall(r"--space-\d+:\s*([^;]+);", text)
    assert steps and all("var(--density)" in s for s in steps), (
        "every --space-* step must scale with --density"
    )
    # A descendant selector after the attribute is the giveaway: `:root[...] {`
    # sets the multiplier, `:root[...] .card {` reaches into a component.
    component_rules = re.findall(
        r'(?m)^:root\[data-density="[^"]+"\]\s+[^{\s][^{]*\{', text
    )
    assert not component_rules, (
        "density must set --density only, never a component's padding: "
        + ", ".join(component_rules)
    )


# --- form controls ------------------------------------------------------------

#: Input types that are text boxes and must share one look.
TEXTUAL_INPUTS = {
    "text", "password", "number", "search", "email", "url", "tel",
    "date", "time", "datetime-local",
}
#: Types that are their own kind of control and must NOT get the text-box
#: treatment: a checkbox with `width: 100%` and 0.8rem of padding is not a
#: checkbox any more.
NON_TEXTUAL_INPUTS = {"checkbox", "radio", "range", "color", "file", "hidden", "submit", "button"}


def test_every_text_input_in_the_markup_is_styled():
    """Reported: "all the ui elements need the same style otherwise they look
    out of place."

    The base rule had been extended a type at a time, text, password, number , 
    so every other text-like input fell through to the browser's default and
    sat next to a styled one with a different border, height and background.
    `search` was the note filter, the conversation search and the settings
    search; `date` and `time` were the whole reminder form.

    This checks the markup against the stylesheet rather than the stylesheet
    against itself, so adding an `<input type="email">` to a page fails here
    until it is given the same look as everything around it.
    """
    markup = re.sub(r"<!--.*?-->", "", (FRONTEND_DIR / "index.html").read_text(encoding="utf-8"), flags=re.S)
    used = set(re.findall(r'<input[^>]*type="([\w-]+)"', markup))
    styled = set(re.findall(r'input\[type="([\w-]+)"\]', _stylesheet()))
    missing = sorted((used & TEXTUAL_INPUTS) - styled)
    assert not missing, (
        f"These input types are used in index.html but never styled: {missing}. "
        "Add them to the shared text-input rule in style.css."
    )


def test_the_shared_rule_never_swallows_a_non_text_control():
    """A checkbox with `width: 100%` and 0.8rem of padding stops being a
    checkbox. The rule lists its types explicitly for exactly this reason, 
    a negation would be forever chasing the next control that isn't a text
    box."""
    block = re.search(
        r"((?:(?:textarea|select|input\[type=\"[\w-]+\"\]),?\s*)+)\{[^}]*width:\s*100%",
        _stylesheet(),
    )
    assert block, "the shared text-input rule was not found"
    listed = set(re.findall(r'input\[type="([\w-]+)"\]', block.group(1)))
    assert not (listed & NON_TEXTUAL_INPUTS), (
        f"non-text controls in the shared text-input rule: {sorted(listed & NON_TEXTUAL_INPUTS)}"
    )


# --- the CARP additions (DESIGN.md, "The principles this system is an
# implementation of") -------------------------------------------------------
#
# The four tests above this line cover spacing, type and corners: the values a
# rule *declares*. The two below cover the two failures that survived all of
# them, because a stylesheet can be perfectly on-scale and still render
# inconsistently:
#
#   - A control class can declare padding and font-size and no height, and
#     then render at five different heights depending only on what each
#     instance happens to contain. `button.small` did exactly that: measured
#     live at 19, 24, 25, 26 and 30px across six screens.
#   - A hit target can be below the size a person can reliably hit. The
#     Semantic toggles measured 32x18 and the reminder checkboxes 13x13,
#     against WCAG 2.2 AA's 24px floor.
#
# Neither is visible in a diff, and both were found by measuring a running
# browser. These make them visible in CI instead.


def test_the_hit_target_floor_is_declared_and_used():
    """`--target-min` exists, and the controls that had no height use it.

    DESIGN.md's "Hit targets" section is the contract. Without this, the token
    can be quietly dropped by a later refactor and every control it was
    holding up goes back to being sized by its content, which is how it got
    to 19px in the first place.
    """
    css = css_text()
    assert "--target-min:" in css, (
        "--target-min is gone. It is the floor under every interactive "
        "element (DESIGN.md, 'Hit targets'), a control with no declared "
        "height falls back to being sized by whatever text it holds."
    )
    for selector in ("button.small", 'input[type="checkbox"]'):
        block = _rule_block(css, selector)
        assert block is not None, f"{selector} has no rule at all any more"
        assert "--target-min" in block, (
            f"`{selector}` no longer uses --target-min. Measured before it "
            f"did: button.small rendered at 19/24/25/26/30px across six "
            f"screens, and checkboxes at 13x13 against WCAG 2.2 AA's 24px."
        )


def _reduced_rules(css: str) -> list[str]:
    """The text of every rule whose selector names `data-motion="reduced"`,
    nested rules included (a depth scan: a flat regex desyncs on `&` rules)."""
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out: list[str] = []
    for m in re.finditer(r'\[data-motion="reduced"\]', body):
        start = max(body.rfind("}", 0, m.start()), body.rfind(";", 0, m.start())) + 1
        brace = body.find("{", m.end())
        depth, end = 1, brace + 1
        while end < len(body) and depth:
            depth += (body[end] == "{") - (body[end] == "}")
            end += 1
        out.append(body[start:end])
    return out


def test_every_indefinite_animation_answers_reduced_motion():
    """An `infinite` animation has a reduced-motion branch.

    The branch is a rule under `data-motion="reduced"`, the one resolved Motion
    value (theme-boot.js; it was an `@media (prefers-reduced-motion)` block
    until INBOX 1506).

    DESIGN.md states the rule and why the branch must *keep the information*:
    stopping a spinner is right, removing the thing it was telling you is not.
    This checks the mechanical half, that a branch exists at all, because
    that is the half a new component silently skips.
    """
    css = css_text()
    animated = set(re.findall(r"animation:[^;]*\binfinite\b[^;]*;", css))
    if not animated:
        return
    reduced = _reduced_rules(css)
    blob = "\n".join(reduced)
    # Every selector that declares an infinite animation should appear inside
    # at least one reduced-motion block. Matched on the selector rather than
    # the declaration, since the branch turns the animation *off*.
    offenders = []
    for match in re.finditer(
        r"(?:(?<=[{}])|\A)([^{}]+)\{[^{}]*animation:[^;]*\binfinite\b[^;]*;[^{}]*\}", css
    ):
        selector = match.group(1).strip().split("\n")[-1].strip()
        if not selector or selector.startswith("@"):
            continue
        head = selector.split()[-1].lstrip(".#")
        if head and head not in blob:
            offenders.append(selector)
    assert not offenders, (
        "These run an indefinite animation with no reduced-motion "
        "branch:\n  " + "\n  ".join(offenders) + "\n\nSee DESIGN.md, 'Motion'."
    )


def _rule_block(css: str, selector: str) -> str | None:
    """The declaration block of the first rule whose selector *list* contains
    `selector` as a whole entry.

    Written as a depth-tracking scan rather than a regex over `{...}` pairs.
    A flat regex desyncs on the first `@keyframes`, nested braces, and then
    attributes every later rule to the wrong selector, which is how this
    helper failed twice before being written this way. Comments are stripped
    first so a brace inside one cannot do the same.
    """
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    depth, i, head = 0, 0, 0
    while i < len(body):
        char = body[i]
        if char == "{":
            depth += 1
            if depth == 1:
                selectors = [s.strip() for s in body[head:i].split(",")]
                if selector in selectors:
                    end, inner = i + 1, 1
                    while end < len(body) and inner:
                        inner += (body[end] == "{") - (body[end] == "}")
                        end += 1
                    return body[i + 1 : end - 1]
        elif char == "}":
            depth -= 1
            if depth == 0:
                head = i + 1
        i += 1
    return None


def test_the_hidden_attribute_is_enforced_over_the_apps_own_display_rules():
    """`<button hidden>` must actually be hidden.

    Reported with a screenshot, "there's an empty bubble in the header next
    to the model name??", and measured as `hidden: true` with
    `display: "flex"`, a 24.8x20px pill with nothing in it. The attribute's
    `display: none` comes from the *user agent* stylesheet, so any author rule
    beats it, and this app sets `display: flex` on every `button`: every
    `<button hidden>` in the app was visible. A `<span hidden>` in the same row
    was correctly invisible, which is why it went unnoticed for so long.

    A lint rather than a behaviour test for the usual reason: nothing in this
    Python suite can see a rendered DOM, and the rule is one line to keep and
    a screenshot plus several rounds to rediscover.
    """
    block = _rule_block(_stylesheet(), "[hidden]")
    assert block is not None, "no `[hidden]` rule: see this test's docstring"
    assert "display" in block and "none" in block and "!important" in block


#: The three elevation tokens, wherever a theme or palette declares them.
ELEVATION = re.compile(r"--(?:shadow-sm|shadow-lg|glass-shadow)\s*:\s*([^;{}]+);")
#: One alternative per first character (a plain one, or a bracket holding at
#: most one level more), so no string can be split two ways (CodeQL,
#: inefficient regular expression).
ALPHA = re.compile(r"rgba\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*((?:[^()]|\((?:[^()]|\([^()]*\))*\))+)\)")
LOW_T = re.compile(
    r"calc\(\s*([0-9.]+)\s*\*\s*var\(--shadow-low\)\s*\+\s*([0-9.]+)\s*\*\s*var\(--shadow-t\)\s*\)"
)


def test_the_shadow_slider_reaches_every_layer_and_none_clamps():
    """DESIGN.md, "Elevation": the slider is strength from none (0%) through
    the shipped look (5%) to the strongest a theme usefully draws (50%), every
    step moving every layer, none opaque before the top (op4-1005).

    Before: dark's layers were 7 to 11 times the slider and went opaque at 9
    to 14%, light's `--shadow-lg` at 35%, and all twenty palettes' (the
    default one included) `--glass-shadow` were literals the slider never
    reached. So every elevation alpha follows the slider, either as the
    slider itself (0 to 0.5) or as `base * low + rise * t` with base + rise
    at most 1 (`scratchpad` probe: each layer rises at every 5% step, light
    and dark)."""
    css = _stylesheet()
    for name in ("--shadow-low", "--shadow-t"):
        assert re.search(rf"{name}:\s*calc\(", css), f"{name} is not declared"
    bad = []
    for decl in ELEVATION.findall(css):
        for alpha in ALPHA.findall(decl):
            alpha = alpha.strip()
            if alpha == "var(--shadow-intensity)":
                continue
            m = LOW_T.fullmatch(alpha)
            if not m:
                bad.append(f"{alpha!r} does not follow the slider")
            elif float(m.group(1)) + float(m.group(2)) > 1.0001:
                bad.append(f"{alpha!r} goes opaque before the top of the slider")
    assert not bad, "\n".join(bad)


def test_a_field_is_deeper_than_a_track_in_both_themes():
    """DESIGN.md, "A field and a track" (OPEN.md, "`--field-inset` and the
    segmented track are one tone in light and two in dark"). A text field
    (`--field-inset`) is a recess; a `.seg` track (`--chip-bg`) is a tint.
    Dark draws them as two (black against white); light had both at
    `rgba(31, 36, 48, 0.07)`. Light's field is now the deeper of the two, by
    alpha over the same ink, and deeper than every light palette's chip."""
    css = _stylesheet()

    def alpha(value: str) -> float:
        """A share of the look's own ink, or Classic's pinned `rgba()` (tests/test_theme_pins.py)."""
        share = re.search(r"var\(--ink\) ([0-9.]+)%, transparent\)$", value)
        return float(share.group(1)) / 100 if share else float(re.search(r",\s*([0-9.]+)\)$", value).group(1))

    # The first declaration of each is the light `:root` one (00-tokens-shell.css).
    light_field = re.search(r"--field-inset:\s*([^;]+);", css).group(1).strip()
    light_chip = re.search(r"--chip-bg:\s*([^;]+);", css).group(1).strip()
    assert alpha(light_field) > alpha(light_chip), (light_field, light_chip)
    palettes = re.findall(
        r':root\[data-palette="[a-z]+"\]\s*\{[^}]*--chip-bg:\s*rgba\([^)]*,\s*([0-9.]+)\)', css
    )
    assert palettes and all(alpha(light_field) > float(a) for a in palettes if float(a) < 0.2)
    # Dark: the field recessed in black, the track raised in white.
    assert re.search(r"--field-inset:\s*rgba\(0, 0, 0,", css)
    assert re.search(r"--chip-bg:\s*rgba\(255, 255, 255,", css)


#: Surfaces measured nested inside a rounded container closer than its radius
#: (DESIGN.md rule 3's rollout, op4-1005), and the stylesheet that draws each.
NESTED_SURFACES = {
    #: The theme card's surface is the drawn page since magic-1226 (it was the dot swatch).
    ".look-mini": "settings-controls-lazy.css",
    ".theme-preview": "05-sidebars-themes.css",
    ".setup-snippet": "04-chat-dock-appearance.css",
}


def test_the_nested_surfaces_are_concentric():
    """DESIGN.md, "Concentric corners", the rollout decided 2026-10-05: a
    painted surface nested inside a rounded container, nearer its edge than
    the container's radius, takes `--radius-inner`; controls keep their tier.
    A probe over the six tabs and every Settings section at the 16px corner
    setting found none out of concentric inside a `.card`, and these three
    outside one (8.8 to 9.6px inside a 12.8px corner 9px away)."""
    root = FRONTEND_DIR / "css"
    for selector, name in NESTED_SURFACES.items():
        text = re.sub(r"/\*.*?\*/", "", (root / name).read_text(encoding="utf-8"), flags=re.S)
        block = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", text)
        assert block, f"{selector} is not in {name}"
        assert "border-radius: var(--radius-inner)" in block.group(1), f"{selector} is not concentric"


#: Phase 12 decision 1 (UI_MODERNISATION_PLAN): three control heights in
#: tokens, the top bar at 44, docks dense. Literal heights outside the tokens
#: file are a ratchet: these are the counts on 2026-10-10 (comments stripped),
#: and a file may only go down. A new control height reads a token.
#: 2026-10-17: one `min-height: 12rem` (an OCR workspace pane) moved with its
#: rule from 07 to library-lazy.css for the boot CSS cap: 45 to 44 and 21 to 22.
#: 2026-10-19: the grounding thumbnail's `height: 2rem` moved with its rule
#: from 03 to reply-kit-lazy.css (INBOX 1323, the boot CSS cap): 23 to 22, 0 to 1.
#: 2026-10-19: the link suggestion rules moved from 03 to inbox-lazy.css (INBOX
#: 1329): the score bar's 0.375rem moved, the reason field and its old chip's
#: 1.75rem went to --control-h-dense or away: 22 to 19, 0 to 1.
#: 2026-11-03: the m guide's rules moved from 08 to chord-guide-lazy.css (the
#: boot CSS cap, unslop 1103): its three keycap heights moved, 46 to 43 and 0 to 3.
#: 2026-11-21 (L-world-class-364): the Atlas and companion rules went from 08 to characters-lazy.css; 08 is 43 to 23, the new file 20. The total did not move.
#: 2026-11-21 (L-world-class-364): the node radial block went from 07 to library-lazy.css: 07 is 40 to 39, the new home 25 to 26. The total did not move.
#: 2026-11-14 (L-world-class-350): three of the whiteboard blocks went from 07 to library-lazy.css (22 to 25) and one
#: of the run list to agent-runs-lazy.css; 07 is 44 to 40. The total did not move.
#: 2026-11-12: 08 dissolved (UI plan 13b); its 43 moved with their rules, none
#: added: 01 21 to 26, 02 32 to 36, 03 19 to 20, 06 23 to 24, 07 44 to 64,
#: characters-lazy.css 0 to 12 (296 in all before and after).
#: 2026-11-12: 10's component rules moved beside their components (UI plan
#: 13b, decision 19); its six moved with them, none added: 07 64 to 68, 09 6
#: to 8, 10 6 to 0 (296 in all before and after).
#: 2026-11-13: bar controls whose literal equalled a token read it
#: (L-ui-modernisation-3: the board menus, the floating panel's select, the
#: help toggles, the lightbox arrows), and the ceilings drop to what is
#: served, which had slack in eight sheets: 296 to 264.
#: 2026-11-14: 148 Library-only boot rules moved to library-lazy.css (UI plan
#: 13b, L-ui-modernisation-31) and their literals went with them: 02 34 to 33,
#: 06 23 to 22, 07 62 to 57, 09 7 to 3, library-lazy 22 to 30 (264 to 261; the
#: rules from 00, which this count skips, stayed in boot).
#: 2026-12-05, the two branches merged: each sheet set to what it serves, 261 to 250;
#: the companion rules the other branch had moved went back to characters-lazy (07 57 to 43, characters 12 to 20).
#: 2026-12-05, the second merge (L-ui-modernisation-3, the other branch's token pass ported onto the split sheets): each
#: sheet set to what it serves, 250 to 240.
#: 2026-12-05 (L-ui-modernisation-282): eight 1.5rem hit squares read `--control-h-hit` (which replaced `--cal-head` and
#: `--swatch-dot`, both 1.5rem): 04 22 to 21, 05 28 to 27, 06 21 to 19, 07 40 to 38, library 31 to 29.
#: 2026-12-20 (L-world-class-1041): 99 board-only rules moved from 07 to board-lazy.css and one literal went with
#: them: 07 38 to 37, board-lazy 0 to 1 (the total is unchanged).
LITERAL_HEIGHTS = {
    "01-forms-settings.css": 21, "02-chat-graph.css": 30, "graph-lazy.css": 1, "03-dashboard-widgets.css": 18,
    "04-chat-dock-appearance.css": 18, "05-sidebars-themes.css": 27, "06-timeline-dialogs.css": 19,
    "07-whiteboard-misc.css": 28, "09-editor.css": 3, "board-lazy.css": 1,
    # 2026-12-22: the OCR workspace has its own sheet (library 29 to 24, ocr 0 to 2).
    "library-lazy.css": 23, "image-edit-lazy.css": 1, "ocr-lazy.css": 2, "agent-runs-lazy.css": 1, "nav-history-lazy.css": 1,
    "inbox-lazy.css": 1, "chord-guide-lazy.css": 3, "characters-lazy.css": 19,
    # 2026-12-26, the blend design: its control heights read the tokens; these are layout (rules, a logo, a chart, row text).
    "blend.css": 22,
}
LITERAL_HEIGHT = re.compile(r"(?<![-\w])(?:min-|max-)?height:\s*[0-9.]+(?:rem|px)\s*[;}]")


def test_the_density_scale_is_three_tokens_and_the_bar_reads_them():
    from tessellate.api.asset_strip import strip_for_path

    tokens = (FRONTEND_DIR / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
    for decl in ("--control-h-dense: 1.75rem;", "--control-h-lg: 2rem;",
                 "--control-h-touch: 2.5rem;", "--topbar-h: 2.75rem;"):
        assert decl in tokens, f"{decl} is the density scale (DESIGN.md, the ten rules, 1 and 2)"
    misc = (FRONTEND_DIR / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert re.search(r"\n\.dock \{\n  --control-h: var\(--control-h-dense\);", misc), (
        "a dock is a dense bar: `.dock { --control-h: var(--control-h-dense) }`"
    )
    grown = {}
    for path in sorted((FRONTEND_DIR / "css").glob("*.css")):
        if path.name == "00-tokens-shell.css":
            continue
        served = strip_for_path(path.name, path.read_bytes()).decode("utf-8")
        n = len(LITERAL_HEIGHT.findall(served))
        if n > LITERAL_HEIGHTS.get(path.name, 0):
            grown[path.name] = (LITERAL_HEIGHTS.get(path.name, 0), n)
    assert not grown, f"literal heights grew (ceiling, now): {grown}; read a --control-h-* token"


# --- circles (UI_MODERNISATION Phase 13 decision 17) ------------------------------

#: What may be a circle: a face (avatars, the companion and its parts), a colour
#: you pick (swatches, the colour inputs), and a drawing's own round shapes (a
#: map node's ellipse, the map core, the radial's ring, a range thumb).
CIRCLE_ALLOWED = re.compile(
    r"avatar|nm-buddy|nmb-|atl-|atlas|swatch|color-picker|wb-color|rail-ink|range|data-shape|wb-map-core|wb-map-radial"
)

#: Left at 50% by Brief 57, each a round control `PILL_CONTROLS` (test_ui_recipes)
#: does not let be a capsule; 13c decides whether they stay round. Only shrinks.
CIRCLES_LEFT: dict[str, str] = {}


def test_a_circle_is_a_face_a_colour_or_a_drawn_shape():
    """58 `border-radius: 50%` rules before Brief 57; 31 were round dots, a
    spinner and small round buttons on a square box, where `--radius-pill`
    draws the same circle and says what it is. What is left is the decision's
    list and the four named above."""
    text = _stylesheet()
    offenders = []
    for m in re.finditer(r"([^{};]+)\{([^{}]*)\}", text):
        if not re.search(r"border-radius\s*:\s*50%", m.group(2)) or CIRCLE_ALLOWED.search(m.group(1)):
            continue
        sels = [" ".join(s.split()).replace("> ", ">").replace(" >", ">") for s in m.group(1).split(",")]
        left = {k.replace("> ", ">").replace(" >", ">") for k in CIRCLES_LEFT}
        if not all(s in left for s in sels):
            offenders.append(" ".join(m.group(1).split())[:90])
    assert not offenders, (
        "A circle outside the faces, swatches and drawn shapes: use var(--radius-pill) on a square box, "
        "or the button radius (docs/DESIGN.md, 'Circles are faces, colours and drawn shapes'):\n  "
        + "\n  ".join(offenders)
    )




# --- colour literals (UI_MODERNISATION Phase 13 decision 10) ------------------------

#: The files whose job is colour. The kinds of glass are colour tokens too, in a sheet of their own so that start-up does
#: not carry them; the test below holds that file to tokens alone.
COLOUR_HOMES = {"00-tokens-shell.css", "05-sidebars-themes.css", "palettes-lazy.css", "glass-material-lazy.css"}
#: The literals still outside them, per file, as Brief 57 left them: a ratchet
#: that only goes down. A file not named here may hold none.
COLOUR_LITERALS_LEFT = {
    #: L-ui-modernisation-258: characters-lazy's 28 (the companion's shadow and
    #: cloud bed, the planet highlight, the nebula stops, the feminine skin, the
    #: accent glow's relative-colour set) to 05 with their selectors: 666,972
    #: computed values, light and dark, three load orders (desktop-companion.html
    #: one of them), same.
    #: 2026-11-30, L-ui-modernisation-257: library-lazy's 29 (the sticky's paper,
    #: ink, edge and lift, the map topic's shadow, the photo tick, the frame tints
    #: and the map picture's branch palette) to 05 with their selectors: 445,176
    #: computed values over a fixture, light and dark, two lazy orders, same.
    #: 2026-11-30, L-ui-modernisation-261: 03's six (the bg-art glass cards, a
    #: theme-level override of --card and --inner) moved to the top of 05, the
    #: themes file: 624 attribute states x 2 colour schemes compute the same.
    #: L-ui-modernisation-260: 06's seven (the log terminal's inks, the switch
    #: knob's white, the Peek card's edge) to 05's fixed-colours block: 210
    #: computed values over light, dark and two palettes are the same.
    #: L-ui-modernisation-259: 09's thirteen (the scroll edge and dark glass
    #: tokens to the end of 05; plain-view paper, minimap label inks and print
    #: ink to its fixed colours): 1872 states, screen and print, same.
    #: L-ui-modernisation-256: 02's 33 (--muted folded into 00's own values;
    #: the lightbox's white ladder, the danger row wash, the popup thumb and
    #: the graph cards to 05): 384 states with hover and focus-visible forced
    #: through CDP, animations finished before each read, same.
    #: 2026-11-30, L-ui-modernisation-227: 134 to 120. Counts set to what the
    #: files hold (the allowance had 5 spare); `transparent` for a #0000, and
    #: `black` in alpha-only masks and one darken-mix, where the hue is not a theme's.
    #: 2026-11-14, L-ui-modernisation-31: Library-only rules moved to
    #: library-lazy.css with their literals: 02 45 to 34, 06 23 to 9,
    #: library-lazy 31 to 32 (158 to 134 in all; one came from 05, a colour file).
    #: 08 dissolved (UI plan 13b, 2026-11-12): its 58 moved with their rules,
    #: 23 into the two colour files, 28 to the faces, five to 07 (the Ring room
    #: section), one each to 02 and 04.
    #: L-ui-modernisation-266 (2026-12-06): the last four. The table zebra reads
    #: `gray`, the HTML preview's page ground (on purpose, theme-proof) reads
    #: `white`, and the dock's glass and the settings card's top rim are
    #: `color-mix` of a token or of `white` over transparent: the same pixels.
}
COLOUR_LITERAL = re.compile(r"#[0-9a-fA-F]{3,8}\b(?![\w-])|\b(?:rgba?|hsla?)\(")


def test_the_glass_sheet_writes_a_colour_only_as_a_token():
    """It is a colour home for what it declares: a literal straight on a property is one no theme can reach."""
    from tests._css_paths import CSS_FILES

    path = next(p for p in CSS_FILES if p.name == "glass-material-lazy.css")
    text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    loose = [d.strip()[:80] for d in re.split(r"[;{}]", text) if COLOUR_LITERAL.search(d) and not d.strip().startswith("--")]
    assert not loose, loose


def test_colour_literals_live_in_the_two_colour_files():
    """240 hex and rgb literals sat in component files, where a theme or a
    palette cannot reach them. The accent presets moved to the themes file
    (42); the 198 left are counted here and may only fall. Recounted 2026-11-22
    (L533): 156, each file's cap set to its count."""
    from tests._css_paths import CSS_FILES

    counts = {}
    for path in CSS_FILES:
        if path.name in COLOUR_HOMES:
            continue
        text = re.sub(r"url\([^)]*\)", "", re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S))
        counts[path.name] = len(COLOUR_LITERAL.findall(text))
    over = {n: (c, COLOUR_LITERALS_LEFT.get(n, 0)) for n, c in counts.items() if c > COLOUR_LITERALS_LEFT.get(n, 0)}
    assert not over, (
        "New colour literals outside 00-tokens-shell.css, 05-sidebars-themes.css and palettes-lazy.css "
        f"(file: found, allowed): {over}. Use a token, or declare one in a colour file."
    )




# --- the token budget (UI_MODERNISATION Phase 13 decision 9) -------------------------

#: Custom properties declared across the stylesheet. 432 when Brief 57 began;
#: the nine nothing read were deleted. A ratchet down toward the decision's
#: 200: a new token needs a recipe that uses it twice, or pays for itself by
#: retiring another.
#: 423 on Brief 57's base; the merge set it at the merged tree's count, 429:
#: the calendar's six own sizes (timeline-calendar-lazy.css, decision 14) landed
#: beside it, and inlining them would grow the literal-heights ratchet instead.
#: 417 after the 1111 pass (OPEN F6): six single-use tokens inlined, five
#: root-only names for other tokens merged into them. The floor under the
#: decision's 200 is measured, not guessed: 170 tokens are named by a script
#: (atlas.js writes 31 through templates), 81 more change with the theme or
#: the element and are read twice or more, 251 already; the rest are recipe
#: tokens a test pins, state a selector sets, or values a literal ratchet
#: keeps out of the rules. A merge that lowers it lowers this too.
#: 408 (L-ui-modernisation-266): `--bg` and `--font-sans`, root-only aliases of
#: `--page` and `--ui-font`, gave their sites to the tokens they named.
#: 405 (L-general-173): `--layer-stuck` came in, and the three `--sw-*` defaults no preview ever read went.
#: 404 (L-ui-modernisation-3060): `--quote-bar` came in; a second chat hairline and the tour's glow went.
#: Still 404 (L-general-6850): `--muted-theme` came in; the outline's `--tree-depth`, read by one rule, is that rule's padding.
#: 418 (2026-12-26, the blend design, its own sheet): its own grounds, lines, rail and two row heights, each read
#: twice or more or an override of one of the app's.
TOKEN_BUDGET = 418


def test_the_token_count_only_falls():
    from tests._css_paths import CSS_DIR

    text = "\n".join(re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S) for p in CSS_DIR.glob("*.css"))
    declared = set(re.findall(r"(?:^|[;{\s])(--[\w-]+)\s*:", text))
    assert len(declared) <= TOKEN_BUDGET, (
        f"{len(declared)} custom properties, budget {TOKEN_BUDGET} (docs/DESIGN.md, the stylesheet's grammar)"
    )


def test_every_declared_token_is_read():
    """A token nothing reads is a value nobody can see change."""
    from tests._css_paths import CSS_DIR

    root = CSS_DIR.parents[1]
    text = "\n".join(re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S) for p in CSS_DIR.glob("*.css"))
    other = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for pattern in ("frontend/js/*.js", "frontend/*.html", "frontend/*.js", "src/tessellate/**/*.py")
        for p in root.glob(pattern)
    )
    declared = set(re.findall(r"(?:^|[;{\s])(--[\w-]+)\s*:", text))
    read = set(re.findall(r"var\(\s*(--[\w-]+)", text))
    dead = sorted(d for d in declared if d not in read and d not in other)
    assert not dead, f"declared and never read: {dead}"




# --- layers (UI_MODERNISATION Phase 13 decision 12) ----------------------------------

#: Literal z-index values above 2, as Brief 57 measured them (49 distinct values
#: from 3 to 100000, about thirty of them global layers). Stage B1 folded the root
#: stacking context's values (30 up to 1042) onto the `--layer-*` tokens in one
#: order-preserving map, 105 down to 53. What is left is named below, and only the
#: stage B2 raises (INBOX-tracked) and the board and graph's own layers remain, so
#: the count may only fall. 33 once the board's chrome compressed into -2..4
#: (L-ui-modernisation-263: four levels, ties settled by document order); 18 once
#: stage B2 put the 1045 to 3100 band on the over-modal, menu and lock tiers
#: (L-ui-modernisation-262); 16 once the sidebar's collapse toggle (raised + 1)
#: and its peek (the panel tier) read the tokens (L-ui-modernisation-266). The
#: document dock's menu list stays at 5: raised + 2 is 4, which would drop it
#: under the other local 5s that share its stacking context.
Z_LITERALS_LEFT = 16

#: Layers that stay literal because they rank siblings inside one component's own
#: stacking context (the board's chrome and objects are ranked by script with
#: unbounded integers, the graph card and the sidebar are `.card` contexts), so a
#: root token means nothing there. Key `file:selector=value`; a family compresses to
#: -1..2 later, one component per commit (LEDGER, ui-modernisation).
LOCAL_LAYERS = {
    "02-chat-graph:.graph-minimap=5": "graph card, own context",
    "02-chat-graph:.graph-overlay=6": "graph card, own context",
    "02-chat-graph:.graph-legend-row=5": "graph card, own context",
    "02-chat-graph:.graph-node-menu=80": "graph card, own context: above its popups, and no root value sits between",
    "04-chat-dock-appearance:.doc-dock-menu-list=5": "inside the dock's own context, above its local 5s",
    "06-timeline-dialogs:#wb-back-to-boards=20": "board chrome",
    "06-timeline-dialogs:.wb-shape-menu=20": "board chrome",
    "07-whiteboard-misc:.wb-board-menu=30": "board chrome",
    "library-lazy:.wb-resize-handle=5": "board objects, ranked by script",
    "library-lazy:.wb-rotate-handle=5": "board objects, ranked by script",
    "library-lazy:.wb-map-resize-grip=5": "board objects, ranked by script",
    "library-lazy:.wb-object-grip=6": "board objects, ranked by script",
    "library-lazy:.wb-card:active=100": "board objects, ranked by script",
    "library-lazy:.wb-map-collapse=6": "board chrome",
    "library-lazy:.wb-map-count=5": "board chrome",
    "library-lazy:.wb-shape-label-editor=100000": "above every card: ranks against unbounded script integers",
}

#: Root-context layers above the B1 band waiting on a deliberate stage B2 change.
#: Empty since L-ui-modernisation-262 (2026-11-30): the 1045 to 3100 band is the
#: over-modal (62), menu (68) and lock (80) tiers; the list stays so a new raise
#: has to be named here first (docs/DESIGN.md, Layers).
B2_PENDING: dict[str, str] = {}


def _z_literals() -> list[str]:
    """Every `z-index` above 2 in absolute value, as `file:selector=value`."""
    from tests._css_paths import CSS_DIR

    keys = []
    for p in sorted(CSS_DIR.glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S)
        for m in re.finditer(r"\bz-index\s*:\s*(-?\d+)", text):
            if abs(int(m.group(1))) <= 2:
                continue
            brace = text.rfind("{", 0, m.start())
            start = max(text.rfind("}", 0, brace), text.rfind(";", 0, brace), text.rfind("{", 0, brace)) + 1
            selector = re.sub(r"\s+", " ", text[start:brace]).strip()[:60]
            keys.append(f"{p.stem}:{selector}={m.group(1)}")
    return keys


def test_layer_tokens_live_in_the_token_block():
    """`--layer-*` is the one scale (docs/DESIGN.md, Layers); a second place
    declaring a step is a second scale. Components read `var(--layer-*)`, with
    at most `calc(... +/- 1|2)` on it."""
    from tests._css_paths import CSS_DIR

    stray = []
    for p in sorted(CSS_DIR.glob("*.css")):
        if p.name == "00-tokens-shell.css":
            continue
        text = re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S)
        stray += [f"{p.name}: {m}" for m in re.findall(r"(?:^|[;{\s])(--layer-[\w-]+)\s*:", text)]
    assert not stray, f"--layer-* declared outside 00-tokens-shell.css: {stray}"
    text = _stylesheet()
    for v in re.findall(r"\bz-index\s*:\s*calc\(\s*var\(--layer-[\w-]+\)\s*([+-])\s*(\d+)\s*\)", text):
        assert int(v[1]) in (1, 2), f"layer offset {v[0]}{v[1]}: only +/- 1 or 2 on a component (token block takes more)"


def test_no_new_literal_layer():
    """A literal z-index above 2 outside the token block fails unless it is a
    named local layer or a pending stage B2 change. Both ways: a stale entry
    fails too, so the lists cannot outlive the layer they name."""
    found = _z_literals()
    named = set(LOCAL_LAYERS) | set(B2_PENDING)
    assert not (set(found) - named), (
        f"literal z-index values above 2 that are not named: {sorted(set(found) - named)}; "
        "a layer reads `var(--layer-*)` (docs/DESIGN.md, Layers)"
    )
    assert not (named - set(found)), f"allowlisted layers that no longer exist: {sorted(named - set(found))}"
    assert len(found) <= Z_LITERALS_LEFT == len(named), (len(found), Z_LITERALS_LEFT, len(named))


def test_no_integer_layer_hides_in_a_custom_property():
    """`--doc-focus-layer: 1000` was a literal the z-index scan could not see."""
    text = _stylesheet()
    hidden = [
        (n, v)
        for n, v in re.findall(r"(--[\w-]*-layer)\s*:\s*(-?\d+)\s*;", text)
        if abs(int(v)) > 2
    ]
    assert not hidden, f"an integer layer in a custom property (use var(--layer-*)): {hidden}"


#: JS that writes a z-index above 2 as a number (an inline style takes `var(--layer-*)`
#: too): the stage B2 drag ghost and grip (obj-drag.js) and the board map's own layer.
JS_LAYER_LITERALS: dict[str, int] = {}  # obj-drag.js's ghost and grip read --layer-lock since L-ui-modernisation-262


def test_no_new_literal_layer_in_script():
    from tests._css_paths import FRONTEND_DIR

    found: dict[str, int] = {}
    pat = re.compile(r"""(?:\.zIndex\s*=\s*|z-index:\s*)["'`]?(-?\d+)\b""")
    for p in sorted((FRONTEND_DIR / "js").glob("*.js")):
        text = re.sub(r"^\s*//.*$", "", p.read_text(encoding="utf-8"), flags=re.M)
        n = sum(1 for v in pat.findall(text) if abs(int(v)) > 2)
        if n:
            found[p.name] = n
    assert found == JS_LAYER_LITERALS, found


# --- shadows (UI_MODERNISATION Phase 13 decision 13) ---------------------------------

#: Outer, blurred shadows written by hand instead of `--shadow-sm`, `--shadow-md`
#: (`--glass-shadow`) or `--shadow-lg`. Inset edges and spread-only rings are
#: not elevation and are not counted. 19 when Brief 57 measured, 7 after the
#: 13a shadow pass (the hairline and accent-glow tokens), 3 after the scroll-edge,
#: tour-spot and reversed-hairline tokens, 2 once `.lightbox img` read
#: `--shadow-lg` (L-ui-modernisation-228). Left: the board's drawn glow and the
#: laser dot (drawn content, not elevation); may only fall.
DROP_SHADOWS_LEFT = 2
_SHADOW_LEN = r"(?:-?\d*\.?\d+(?:px|rem|em)?|var\(--[\w-]+\)|calc\((?:[^()]|\([^()]*\))*\))"


def _split_commas(value: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in value:
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
            continue
        cur += ch
    parts.append(cur)
    return parts


def test_a_drop_shadow_is_an_elevation_token():
    found = []
    for value in re.findall(r"(?<![-\w])box-shadow\s*:\s*([^;{}]+)", _stylesheet()):
        for item in _split_commas(value.replace("!important", "")):
            item = item.strip()
            if not item or item == "none" or re.fullmatch(r"var\(--[\w-]+\)", item) or "inset" in item:
                continue
            bare = re.sub(r"(rgba?|hsla?|color-mix|color)\((?:[^()]|\([^()]*\))*\)", "", item)
            lengths = re.findall(_SHADOW_LEN + r"(?=\s|$)", bare)
            if len(lengths) >= 3 and lengths[2] not in ("0", "0px"):
                found.append(item)
    assert len(found) <= DROP_SHADOWS_LEFT, (
        f"{len(found)} hand-written drop shadows (ratchet {DROP_SHADOWS_LEFT}); use --shadow-sm, "
        "--shadow-md or --shadow-lg (docs/DESIGN.md, Elevation):\n  " + "\n  ".join(found)
    )




# --- !important (UI_MODERNISATION Phase 13 decision 16) ------------------------------

#: 171 at the design review, 128 when Brief 57 measured, 117 after the 13a
#: full-screen pass (graph card, board, document focus now win by id and
#: class), 96 after the settings Peek, the folded rail, the board's ink swatch,
#: the ambient canvas, the status-bar slots and the print reset went by
#: specificity, 87 after the dead `.dock-native-hidden` rule (no markup or script
#: ever applied the class) and the emblem mark's size (the script already draws
#: it at the same 24px inline) went, then 13 outside IMPORTANT_ALLOWED (L-ui-modernisation-226: the legitimate switches and script-set overrides named by reason and count, the board's context-bar hide won by its two ids), 12 after the OCR dock's fold rule went by specificity (L-ui-modernisation-242: no display changed at any fold step). The count is of declarations outside comments (`grep -c` reads
#: the lines that explain them too, which is why it says 166). Most left are
#: the motion switches overriding every element's own animation (02, 08,
#: motion-still), the Appearance border-style and the `.hidden` utility they
#: answer, the native selects kept out of flow whose id rules outrank a class,
#: print, the companion's states and inline styles set by script; each goes by
#: specificity, and the count only falls. 9 (L-ui-modernisation-266): the OCR
#: menu-held buttons won by `button.ghost` at (0,3,1), and the two borderless
#: interiors (`#question`, `#ocr-find`) by `--border-style: none`, the token the
#: Appearance rule reads, instead of a second `!important`.
IMPORTANT_LEFT = 9

#: `!important` that is the right tool, by name, each with its reason and the
#: number of declarations it covers (L-ui-modernisation-226). The pattern is read
#: against the chain of enclosing selectors of a declaration; an entry whose
#: count moves, up or down, fails, so a pattern cannot widen or go stale unseen.
#: Everything else is the residual IMPORTANT_LEFT counts, and that only falls.
IMPORTANT_ALLOWED = [
    ("motion switches", r"data-motion=|data-progress-motion|data-ui-motion|data-buddy-motion", 46,
     "a motion switch has to beat every element's own animation and transition, whatever its specificity"),
    ("atlas pause", r"data-atlas-lite|data-atlas-hidden|atl-off|atl-calm|atl-lit|#nm-buddy\.nmb-away|#nm-buddy\.nm-buddy-dragging", 6,
     "the pause switches of the figure's loops (class and root flags) must beat the loops' own play-state and animation"),
    ("print", r"printing-pages|^@media print", 6,
     "print hides the app around the page and must beat every screen rule"),
    ("hidden utility", r"^\.hidden:where\(:not\(#settings-modal, \.page-ahead\)\)$|^\[hidden\]$", 2,
     "the utility that hides an element has to win over any display a component sets; closed Settings is skipped by content-visibility instead (L-general-1108), and a page made ready is laid out unseen (L-general-8150)"),
    ("glass off", r"data-glass=\"off\"", 2,
     "the glass switch removes every blur, whatever the component asked for"),
    ("perch inline style", r"nm-viewer-figure > #nm-buddy$", 3,
     "overrides inline style avatars.js writes on #nm-buddy (:5321 style.transform, :11251 style.translate, "
     ":4404 --nmb-scale), which is kept there for when it goes home"),
    ("editor column widths", r"doc-layout:has", 1,
     "overrides the inline grid-template-columns sheets-selects.js applySidebarWidth writes (:120, :124)"),
]


def _important_declarations():
    """(file name, chain of enclosing selectors) for each `!important` outside comments."""
    from tests._css_paths import CSS_FILES

    found = []
    for p in CSS_FILES:
        s = re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group(0)), p.read_text(encoding="utf-8"), flags=re.S)
        for m in re.finditer(r"!important", s):
            stack = []
            for b in re.finditer(r"[{}]", s[: m.start()]):
                if b.group() == "}":
                    stack.pop()
                else:
                    j = max(s.rfind("}", 0, b.start()), s.rfind(";", 0, b.start()), s.rfind("{", 0, b.start()))
                    stack.append(" ".join(s[j + 1 : b.start()].split()))
            found.append((p.name, " | ".join(stack)))
    return found


def test_important_only_falls():
    found = _important_declarations()
    for name, pattern, count, _reason in IMPORTANT_ALLOWED:
        got = sum(1 for _f, chain in found if re.search(pattern, chain))
        assert got == count, f"allowlist entry {name!r} covers {got} declarations, not {count}: name what it needs"
    rest = [(f, c) for f, c in found if not any(re.search(p, c) for _n, p, _k, _r in IMPORTANT_ALLOWED)]
    assert len(rest) <= IMPORTANT_LEFT, (
        f"{len(rest)} !important outside the allowlist (ratchet {IMPORTANT_LEFT}): win by specificity instead\n  "
        + "\n  ".join(f"{f}: {c[:100]}" for f, c in rest)
    )


#: **The px escape, closed** (L-ui-modernisation-12; UI_MODERNISATION_PLAN
#: 13.1 row 3: "spacing literals off the scale ... the scale lint allows them
#: because they are not in the spacing properties it reads"). The rem check
#: above never saw a px value. Above a 2px hairline offset, a px margin,
#: padding or gap is a --space-* step, or one of these, each with its reason.
PX_FILES_DRAWN = {
    # The companion's travel effects: sprites placed round a figure drawn in
    # px, so their offsets are the drawing's own geometry, not spacing.
    "companion-travel-lazy.css",
    # The diagram's resize and join handles: each margin is minus half the
    # handle's own px size, centring it on the point it marks.
    "diagram-lazy.css",
}
PX_ALLOWED = {
    # The help popover's caret: minus half its 10px square.
    ("03-dashboard-widgets.css", "margin-left: -5px"),
    # The companion's burst ring and dots: minus half their 56px and 9px.
    ("characters-lazy.css", "margin: -28px"),
    ("characters-lazy.css", "margin: -4.5px"),
    # The phone document bar's own height: a 44px touch target, its padding
    # and its rule, which the card's margin has to equal.
    ("07-whiteboard-misc.css", "margin-bottom: calc(44px + 2 * var(--space-1) + 1px)"),
    # Scroll room under a list, a share of the window capped in px.
    ("library-lazy.css", "padding-bottom: min(34dvh, 290px)"),
    ("library-lazy.css", "padding-bottom: min(52dvh, 460px)"),
}
PX = re.compile(r"(?<![\w.-])(-?[0-9]*\.?[0-9]+)px\b")
#: `overflow-clip-margin` is how far paint may spill, not space between things.
PX_SPACING = re.compile(
    r"(?<![\w-])((?:margin|padding|gap|row-gap|column-gap)"
    r"(?:-top|-right|-bottom|-left|-inline|-block)?\s*:\s*[^;{}]+);"
)


def test_no_spacing_is_written_in_px():
    from tests._css_paths import CSS_FILES

    found = []
    for path in CSS_FILES:
        name = path.name
        if name in PX_FILES_DRAWN:
            continue
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for declaration in PX_SPACING.findall(text):
            declaration = " ".join(declaration.split())
            if any(abs(float(v)) > 2 for v in PX.findall(declaration)) and (name, declaration) not in PX_ALLOWED:
                found.append(f"{name}: {declaration}")
    assert not found, "Spacing in px, off the --space-* scale:\n  " + "\n  ".join(found)


def test_every_px_exception_is_still_there():
    from tests._css_paths import CSS_FILES

    seen = set()
    for path in CSS_FILES:
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for declaration in PX_SPACING.findall(text):
            seen.add((path.name, " ".join(declaration.split())))
    assert not PX_ALLOWED - seen, PX_ALLOWED - seen


def test_a_shell_paragraph_takes_a_scale_step_not_the_browsers_em():
    """Settings drew about 60 paragraphs on the browser's 1em margin (13.6 and
    14.7px, deaf to density; UI pass 2026-12-21). The shell panes set one step
    at (0,0,1), so a paragraph's own class still wins."""
    rule = re.search(r":where\(([^)]*)\) p \{\s*margin-block: var\(--space-3\);", _stylesheet())
    assert rule, "the shell paragraph rule is gone"
    for pane in ("#settings-modal", "#tab-library", "#tab-dashboard", "#lock-overlay", "#onboarding-overlay"):
        assert pane in rule.group(1), pane


#: The rem values under the first --space-* step (0.25rem): sub-step nudges
#: (a chip's 0.1rem lift, a 0.15rem inner pad) that are drawing geometry, so
#: the density setting does not move them.
SUB_STEP = {0.05, 0.1, 0.15}


def test_an_on_scale_gap_is_a_token_not_a_literal():
    """L-ui-modernisation-484: 458 on-scale rem literals (0.4rem x105, 0.25rem
    x103, ...) sat in margin, padding and gap, so the density setting never
    moved them; the scale test above accepted them because they were on the
    scale. A gap on the scale is `var(--space-N)`; calc/min/max/clamp mix a
    length with a measurement and are read by the scale test only."""
    found: Counter = Counter()
    for declaration in SPACING.findall(_stylesheet()):
        if re.search(r"\b(?:calc|min|max|clamp)\(", declaration):
            continue
        for raw in VALUE.findall(declaration):
            size = abs(float(raw))
            if size and size not in SUB_STEP and size not in ALLOWED:
                found[size] += 1
    assert not found, (
        "These margin/padding/gap values are rem literals, not --space-* steps:\n  "
        + "\n  ".join(f"{size}rem: used {n}x" for size, n in sorted(found.items()))
    )


def test_every_tab_column_takes_the_one_page_width():
    """L-ui-modernisation-479: at 2560 the dashboard's hero ran 8 to 2552 (its
    `.dash-head` was `display: contents`, so `.tab-page > *` missed it; since
    2026-12-22 the head is a panel and that rule holds it) and the
    Timeline's table gave Title about 2,000px. The page's one cap holds
    both, and since L-general-3131 (the owner, 2026-12-22) the Timeline's
    feed too (rows ran 40 to 2510 at 2560); only the Graph stays a canvas."""
    text = _stylesheet()
    assert re.search(r"\.tab-page > \* \{\s*max-width: var\(--content-max\);", text)
    assert not re.search(r"\.dash-head \{[^}]*display: contents", text)
    assert re.search(r"(?m)^#tab-graph \{\s*--content-max: none;", text)
    assert not re.search(r"#tab-timeline[^{}]*\{[^}]*--content-max", text)


def _no_comments(text: str) -> str:
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def test_a_labels_case_is_a_token() -> None:
    """A group label is sentence case in the default look and capitals in Classic, through `--label-case`. Nineteen
    selectors once undid the capitals for one look, and every label the list forgot shouted."""
    from tests._css_paths import CSS_DIR

    for path in sorted(CSS_DIR.glob("*.css")):
        text = _no_comments(path.read_text(encoding="utf-8"))
        assert not re.search(r"text-transform:\s*uppercase", text), f"{path.name}: use var(--label-case)"
    tokens = (CSS_DIR / "00-tokens-shell.css").read_text(encoding="utf-8")
    assert "--label-case: uppercase;" in tokens and "--text-xs" not in tokens
    for path in sorted((CSS_DIR.parent / "js").rglob("*.js")):
        assert "--text-xs" not in path.read_text(encoding="utf-8"), f"{path.name}: --text-sm is the smallest size"


def test_the_dark_palette_is_written_once() -> None:
    """The system's dark, before any script, repeats only what the splash draws, at the same values."""
    from tests._css_paths import CSS_DIR

    text = _no_comments((CSS_DIR / "00-tokens-shell.css").read_text(encoding="utf-8"))
    dark = re.search(r':root\[data-mode="dark"\] \{\s*--page(.*?)\n\}', text, re.S).group(0)
    system = re.search(r"prefers-color-scheme: dark\) \{\s*:root:not\(\[data-mode\]\) \{(.*?)\n  \}", text, re.S).group(1)
    pairs = re.findall(r"(--[\w-]+): ([^;]+);", system)
    assert 0 < len(pairs) <= 12
    for name, value in pairs:
        assert f"{name}: {value};" in dark, name


def test_type_keeps_three_weights_and_four_line_heights() -> None:
    """400, 500, 600, and line heights 1, 1.3, 1.4, 1.5 (docs/DESIGN.md, Type). What is left off the scale is a
    document's own type, a diagram's measured label or a clock's digits: these caps only fall."""
    from tests._css_paths import CSS_DIR

    css = "\n".join(_no_comments(p.read_text(encoding="utf-8")) for p in CSS_DIR.glob("*.css"))
    leading = [v for v in re.findall(r"line-height:\s*(1\.\d+)\s*;", css) if v not in ("1.3", "1.4", "1.5")]
    # A face's file names its own weight in its `@font-face`; that is no rule for a title.
    bold = re.findall(r"font-weight:\s*700\s*;", re.sub(r"@font-face\s*\{[^}]*\}", "", css))
    assert len(leading) <= 47, f"{len(leading)} line heights off the scale: use 1.3, 1.4 or 1.5"
    assert len(bold) <= 11, f"{len(bold)} bold rules: a title is 600"


def test_a_neutral_tint_is_a_share_of_the_looks_own_ink() -> None:
    """Hover, chip, divider and edge tints were a fixed blue-grey, cold on every warm look. A look that sets its ink
    now gets its own greys."""
    from tests._css_paths import CSS_DIR

    text = _no_comments((CSS_DIR / "00-tokens-shell.css").read_text(encoding="utf-8"))
    # `--border` and `--chip-bg` are not here: every look sets its own, and Classic's are pinned (test_theme_pins.py).
    for name in ("row-hover-bg", "surface-2", "surface-3", "divider", "field-inset", "ghost-btn-border"):
        first = re.search(rf"--{name}:\s*([^;]+);", text).group(1)
        assert first.startswith("color-mix(in srgb, var(--ink) "), (name, first)


def test_every_native_control_takes_the_accent_from_the_page():
    """Hub list 2026-12-22: 10 radios, sliders and ticks drew in the browser's blue; `accent-color` is inherited,
    so it is set once on `html`."""
    sheet = (FRONTEND_DIR / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
    page = sheet[sheet.index("\nhtml {") :]
    assert "accent-color: var(--accent);" in page[: page.index("}")]


def test_goals_and_tasks_empty_states_leave_the_filled_button_to_the_dock():
    """Hub list 2026-12-22: both blank pages showed New goal or New task filled twice, in the dock and under the words.
    Since 2026-12-26 neither is under the words at all (DESIGN.md, "At rest"; `tests/test_said_once.py`)."""
    goals = (FRONTEND_DIR / "js" / "goals-view.js").read_text(encoding="utf-8")
    tasks = (FRONTEND_DIR / "js" / "tasks-view.js").read_text(encoding="utf-8")
    assert "accent" not in goals.split("function emptyState(", 1)[1].split("\n  }\n", 1)[0]
    assert 'first.classList.add("accent")' not in tasks
