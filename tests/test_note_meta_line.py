"""Source text: the one-line details row is a CSS and JS layout rule, and pytest has no layout engine.

A note's details line is one line (INBOX 455 (1)).

The owner: "note metadata wraps now and needs a better redesign and
structure. also I think the note date should be consistent in where it is on
the notes." Measured at 1100 before (`scratchpad/ui-sweeps/notemeta.js`, ten
seeded cards): six lines wrapped and the time sat on a line of its own on
some cards and beside the facts on others. The line is `nowrap` now; tags and
suggestions that do not fit fold into one "+N" chip, then the word facts keep
only their icon, then ellipsise; the time is always the line's last fact.
The browser half (no wrap at 1440, 1100, 820 and 390, one date x per width)
is the sweep's; this holds the shape so it cannot drift back.
"""

from __future__ import annotations

import re

from tests._app_js import JS_DIR
from tests._app_js import frontend_text
from tests._css_paths import FORMER_10, sheets

CSS_DIR = JS_DIR.parent / "css"


def _read(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _css(name: str) -> str:
    return (CSS_DIR / name).read_text(encoding="utf-8")



def _fit_text() -> str:
    """The fit and the helpers it measures and decides with (`noteMetaFit.measure`, `.decide`, L-general-1114)."""
    cards = _read("note-cards.js") + _read("note-cards-late.js")
    body = cards[cards.index("noteMetaFit.key = ") :]
    return body[: body.index("\n}\n", body.index("function fitNoteMetas("))]

def test_the_line_never_wraps():
    css = "\n".join(_css(n) for n in ("01-forms-settings.css", "05-sidebars-themes.css", "07-whiteboard-misc.css"))
    rules = re.findall(r"\n\.entry-meta\.note-meta \{([^}]*)\}", css)
    assert any("flex-wrap: nowrap" in rule for rule in rules)
    # Measuring sees every fact at its own width; only then may some shrink.
    assert ".entry-meta.note-meta > * {\n  flex-shrink: 0;" in css
    assert ".entry-meta.note-meta:not(.is-measuring) > :is(" in css
    assert ".entry-meta.note-meta > .chip.is-icon > .ph-text {\n  display: none;" in css


def test_what_does_not_fit_folds_into_one_more_chip():
    cards = (_read("note-cards.js") + _read("note-cards-late.js") + _read("entry-card.js"))
    assert "const noteMetaFit = new ResizeObserver(" in cards
    assert "noteMetaFit.observe(meta);" in cards
    assert "meta.appendChild(noteMetaMore(entry));" in cards
    fit = cards[cards.index("function fitNoteMetas("):]
    fit = fit[: fit.index("\n}\n")]
    # Reset, read and fold in three passes over every line, so a long list
    # costs two layouts rather than one per card.
    assert fit.count("for (const") >= 3 and 'classList.add("is-measuring")' in fit
    assert "el.hidden = true" in fit and 'classList.add("is-icon")' in fit
    # The "+N" opens the rest, each row doing what its chip does.
    more = cards[cards.index("function noteMetaMore("):]
    assert "openMenuAtPoint(items" in more[:1500]
    assert "filterNotesByTag(tag)" in more[:1500] and "answerTags(entry, { take: [tag] })" in more[:1500]
    # A card off screen is fitted when it is drawn, not measured alone; a
    # line that fits as drawn is left alone.
    assert 'addEventListener("contentvisibilityautostatechange"' in fit
    assert "const lines = drawn.filter(" in fit
    # A count chip patched in later is fitted again (INBOX 1446: once for the
    # batch, after every chip is in, not once per card).
    assert "fitNoteMetas(fitted)" in frontend_text("notes-list.js")


def test_the_time_is_the_lines_last_fact_everywhere():
    cards = (_read("note-cards.js") + _read("note-cards-late.js") + _read("entry-card.js"))
    block = cards[cards.index('date.className = "entry-date";'):]
    assert "meta.appendChild(date);" in block[:2000]
    # The imported file's chip goes before it, not after (since L-general-13
    # one provenance chip carries the file, the page, the document section
    # and the recording).
    assert "meta.insertBefore(provenance, before);" in cards and "sourceProvenanceChip(entry, meta, date);" in cards
    # One auto margin on the phone's line (the time's), not two: two split the
    # room and moved the time on every card.
    phone = sheets(*FORMER_10)
    actions = phone[phone.index("#entry-list > li :is(.entry-actions, .entry-meta-end) {\n    position: static;"):][:120]
    assert "margin-left: 0;" in actions
    assert "#entry-list > li .entry-meta > .entry-date {\n  margin-inline-start: auto;" in "\n".join(_css(n) for n in ("01-forms-settings.css", "05-sidebars-themes.css", "07-whiteboard-misc.css"))


def test_the_time_and_the_menu_wrap_together_on_every_pointer():
    # fontmatrix arial at 390: the time fit with 3px to spare, the zero-width
    # menu item then needed the line's column gap and wrapped alone, its
    # pulled-back button 4px off the left edge. The time reserves the button
    # plus that gap, and the wrapper is out of the box tree for mouse and touch.
    phone = sheets(*FORMER_10)
    # fontmatrix system (DejaVu Sans) at 390: the room counted --space-5 while
    # the line's column gap is --space-6, 3.2px more, so the pair needed room the
    # line lacked and the menu wrapped alone to x -17. The room is read from the
    # gap's own rule so the two cannot drift apart again.
    gap = re.search(r"\.entry-meta\.note-meta \{\s*column-gap: (var\(--space-\d\));", sheets("03-dashboard-widgets.css"))
    assert gap, "the note line's column-gap rule moved"
    room = f"calc(var(--target-min) + {gap.group(1)})"
    assert f"#entry-list > li .entry-meta > .entry-date {{\n    margin-inline-end: {room};" in phone
    assert f"margin-left: calc(-1 * ({room[5:-1]}));" in phone
    assert "#entry-list > li .entry-meta-end {\n    display: contents;" in phone


def test_the_low_score_sits_with_the_category():
    cards = (_read("note-cards.js") + _read("note-cards-late.js") + _read("entry-card.js"))
    #: The score is gone (the owner, 2026-12-22, L-general-3201); the doubt that took its place sits there.
    assert "categoryChip ? categoryChip.after(checkChip) : meta.appendChild(checkChip)" in cards


def test_the_match_reason_folds_last_like_the_low_score():
    # INBOX 728: an icon-only "70% similar" beside a worded one read as two
    # different facts, so the reason chip gives up its words after the rest.
    cards = (_read("note-cards.js") + _read("note-cards-late.js") + _read("entry-card.js"))
    # The Atlas tag offer joined the last group (a gallery card folded it to
    # a lone icon, tagoffer sweep), so the match is read as a prefix.
    assert 'text.parentElement.matches(".review, .result-reason-chip' in cards
    assert ".sort((x, y) => isLast(x) - isLast(y))" in cards


def test_the_atlas_tag_offer_keeps_its_words_longest():
    # INBOX 292: the offer is an action named by its words; on a 398px gallery
    # card it folded to a 24px sparkle while "Untagged" kept its words.
    cards = _read("note-cards.js") + _read("note-cards-late.js")
    assert '.review, .result-reason-chip, .untagged-ai")' in cards


def test_the_facts_line_of_a_card_with_links_can_shrink():
    """At shrink 0 the line kept its content width inside a 272px card, `fitNoteMetas`
    saw no overflow to fold, and a suggested tag's buttons sat 43px past the viewport
    (fonts-a, system font, 1440: errors.js 'off-screen: .suggested-tag-take')."""
    css = sheets("07-whiteboard-misc.css")
    # The intent held, the means moved (L-general-1300): the card with links is a column again, so the line is no longer a
    # flex item that must shrink along a row. It takes the card's width (no flex basis of its own) and every part of the
    # card has `min-width: 0`, so the line is never wider than the card and `fitNoteMetas` sees the overflow to fold.
    part = re.search(r"#entry-list:not\(\.is-rows\) > li:not\(\.list-window-sentinel\) > \* \{(.*?)\}", css, re.S)
    assert part and re.search(r"^\s*min-width:\s*0;", part.group(1), re.M), "the card's parts can shrink to its width"
    meta = re.search(r"li:not\(\.list-window-sentinel, :has\(textarea\)\) > \.entry-meta \{(.*?)\}", css, re.S)
    assert meta, "the card-with-links meta rule moved"
    assert "flex:" not in meta.group(1), "the line takes the card's width"


def test_the_edited_suffix_goes_before_any_fact_loses_its_words():
    # tagoffer.js in CI (system-ui is DejaVu Sans there): a 362px line was 61px
    # over, "Add tags" folding freed 57, so the Atlas offer folded to a 24px
    # icon while " · edited", which the time's title also says, kept its place.
    # The suffix goes first on any width, as the phone rule already had it
    # (UX-13), and a line that hid it is refitted when it widens.
    body = _fit_text()
    assert ':scope > .entry-date > .entry-edited[hidden]' in body, "a hidden suffix brings the line back to a refit"
    first_fold = body.index("for (let i = line.folds.length - 1")
    assert body.index("line.edited") < first_fold, "the suffix is counted before any tag folds"
    assert "edited.hidden = false" in body and "line.edited.hidden = true" in body


def test_the_category_folds_to_its_dot_before_the_atlas_offer_loses_its_words():
    """L-ui-modernisation-454: on a 273px card (tagoffer scenario, Connections rail off) the offer was a 24px
    icon beside a 104px "Uncategorised"; the category now folds after the other facts and before the last ones
    (offer 24 to 105px, category 104 to 24px), and keeps its own aria-label."""
    body = _fit_text()
    assert "words.splice(lastAt < 0 ? words.length : lastAt, 0," in body and ":scope > .chip.category > .ph-text" in body
    assert '!el.matches(".category[aria-label]")' in body, "the category keeps its richer name"


def test_a_refit_replays_the_kept_widths_without_measuring_again():
    """L-general-1114: a view switch refitted 22 to 41 fitted lines by showing every tag again and measuring, a forced
    style and layout of the list (327 to 425 ms over 6 switches at 4x). Chips do not wrap, so a line's widths are kept
    and a new width is one read; kept only while the window, fonts, the root's look, the list's view and the line's own
    words (not its "+N", which the fit rewrites) are the same."""
    body = _fit_text()
    fit = body[body.index("function fitNoteMetas(") :]
    assert fit.index("replays.push(") < fit.index('meta.classList.add("is-measuring")'), "a kept line is decided before any reset"
    # the kept-fit check moved into noteMetaFit.keptFor (complexity ratchet); it still compares the line's words
    assert "noteMetaFit.keptFor(meta, more, key)" in fit and "noteMetaFit.key()" in fit
    assert "noteMetaFit.text(meta, more)" in body[body.index("noteMetaFit.keptFor = ") :]
    key = body[body.index("noteMetaFit.key = ") : body.index("noteMetaFit.text = ")]
    assert "innerWidth" in key and "document.fonts" in key and "root.attributes" in key
    assert "el === more" in body[body.index("noteMetaFit.text = ") :], "the +N the fit writes is not part of the words"
