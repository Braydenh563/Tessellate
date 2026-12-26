"""Source text: the rule is that no file draws a category its own way, which no one screen can show.

A category's mark is drawn by one painter (brief w-caticons-1222; the owner, 2026-12-22: "can categories have not
just colours but icons I can set as well??").

Before it, the icon showed in two places and nine others drew a dot, a folder or nothing. `paintCategoryDot` and
`categoryMark` (notes-list-view.js) are the only code that knows how a category looks, and this file finds a new
place that names one without them. DESIGN.md, "A category's mark"."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
#: `{ fact, category }` is a connection row's second line, which wears the mark (connections.js).
PAINTER = re.compile(r"\b(?:paintCategoryDot|categoryMark)\(|\{ fact: [^}\n]*category: ")

#: Every place the brief named, and the file that draws it.
PLACES = {
    "entry-card.js": "the badge on a note's card",
    "notes-sidebar.js": "the sidebar's rows",
    "categories-panel.js": "Manage categories, and the move and merge lists",
    "category-look.js": "the colour and icon sheet's preview",
    "notes-list-view.js": "the painter, and the repaint after a change",
    "note-groups.js": "Also file under",
    "note-edit-panels.js": "the edit form's category menu",
    "note-cards-late.js": "a waiting card's File in chips",
    "library-bulk.js": "the Library's Move to category",
    "skills.js": "the selection bar's Move to category",
    "library-contents.js": "the Library's contents",
    "chat-picker.js": "chat's note picker",
    "rich-picker.js": "a picker row's second line",
    "app-features.js": "the command palette's rows",
    "search-suggest.js": "search suggestions",
    "search.js": "search results' headings",
    "timeline.js": "the Timeline's rows",
    "timeline-scrubber.js": "the Timeline's scrubber",
    "graph-canvas-legend.js": "the graph's legend",
    "graph-canvas-card.js": "the graph's hover card",
    "graph-popup.js": "the graph's note card",
    "dash-art.js": "the dashboard art's legend",
    "dashboard-cards.js": "the dashboard's Categories bars",
    "dashboard-focus.js": "the dashboard's focus card",
    "whiteboard-boards.js": "a note's row beside a board",
    "reply-kit.js": "chat's note cards",
    "answer-ground.js": "an answer's sources",
    "answer-kit.js": "an answer's source cards",
    "citation-peek.js": "a citation's peek",
    "extract-preview.js": "notes taken out of a document",
    "tag-suggest.js": "Could also go in",
    "capture-save.js": "the capture line's File it under",
    "connections.js": "a linked note's second line",
    "status.js": "a toast's File it under buttons",
}

#: A category named with no mark, and why that is right.
WORDS_ONLY = {
    "graph-3d-tour.js": "a sentence read aloud, and the same words in a hidden list for a screen reader",
    "graph-trace.js": "a tooltip's sentence",
    "answer-cite.js": "a title standing in for a note with none: a heading, not a category",
    "gesture-kit.js": "a sentence read aloud",
    "graph-canvas-regions.js": "a sentence about a group of notes",
    "entry-menu.js": "a tooltip's sentence",
    "quickadd.js": "an option in a native list; its menu paints it",
    "palette.js": "a row's tooltip",
    "palette-notes.js": "the palette's own rows are painted by app-features.js",
    "library-pick.js": "the picker's rows are painted by rich-picker.js",
    "note-edit-kept.js": "a kept draft's fields, not drawn",
    "graph-layout.js": "the canvas's numbers",
    "graph-tessellate.js": "the canvas's numbers",
    "web-copy.js": "a saved page is outside the app: it draws the category's colour with its own dotOf",
}

#: A category's name on its way to the screen: a text, a label, a chip, a line of facts.
NAMED = re.compile(
    r"(?:textContent|label|about|title|facts|createTextNode|chip|append|push|sub)\b[^;\n]{0,60}"
    r"\b(?:entry|note|row|node|full|e|item)\??\.category\b(?!\w|\()"
)


def _code(path: Path) -> str:
    return re.sub(r"^\s*//.*$", "", path.read_text(encoding="utf-8"), flags=re.M)


def test_every_named_place_uses_the_painter() -> None:
    missing = [f"{name}: {where}" for name, where in PLACES.items() if not PAINTER.search(_code(JS / name))]
    assert not missing, "no longer drawn by paintCategoryDot or categoryMark:\n  " + "\n  ".join(missing)


def test_a_new_place_that_names_a_category_paints_it() -> None:
    bare = []
    for path in sorted(JS.rglob("*.js")):
        code = _code(path)
        if NAMED.search(code) and not PAINTER.search(code) and path.name not in WORDS_ONLY:
            bare.append(f"{path.name}: {NAMED.search(code).group(0)[:90]}")
    assert not bare, (
        "a category is named with no mark; use categoryMark(name) or paintCategoryDot(el, name) "
        "(DESIGN.md, A category's mark):\n  " + "\n  ".join(bare)
    )


def test_a_category_row_never_wears_a_folder() -> None:
    """The list rows drew one grey folder for every category, so ten rows looked the same."""
    folder = re.compile(r"ph:folder(?:-simple)? \$\{(?:name|option\.name|c\.name|category)\}|\"ph ph-folder\", (?:name|`\$\{name\})")
    wrong = [path.name for path in JS.rglob("*.js") if folder.search(_code(path))]
    assert not wrong, f"use categoryMark(name) as the row's icon: {wrong}"


def test_only_the_painter_sets_a_categorys_colour_on_an_element() -> None:
    #: note-properties.js draws note types with the same mark.
    allowed = {"notes-list-view.js", "note-properties.js"}
    wrong = [p.name for p in JS.rglob("*.js") if '"--category-dot"' in _code(p) and p.name not in allowed]
    assert not wrong, f"the colour is paintCategoryDot's: {wrong}"


def test_the_mark_is_decoration_and_the_name_is_beside_it() -> None:
    view = _code(JS / "notes-list-view.js")
    assert 'ariaHidden: "true"' in view and 'mark.setAttribute("aria-hidden", "true")' in view
    assert "mark.dataset.emoji" in view, "an emoji is drawn by CSS, so a chip's words stay the category's name"
