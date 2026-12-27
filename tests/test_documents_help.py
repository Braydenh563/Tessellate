"""Every part of the Documents tab has its '?', and the Guide names its controls (OPEN 1054).

The Documents tab carries a '?' for the list, the outline tab, the dock with its
menus and the AI panel. The test holds two things: each '?' sits inside its
section and points at a card that exists, and the Guide page that card opens
names each control in the section. Until 2026-12-22 the popover itself named
them, 937 words for the dock; now the card is short (tests/test_help_short.py)
and the page holds the rest. The dock's menu rows are read from the page, so a
row added to the ⋯ menu without a word in the Guide fails here.
"""

from __future__ import annotations

import re

from tests._app_js import index_html_text
from tests._guide import guide

INDEX = index_html_text()

#: The one phrase the Guide uses for each ⋯ menu row, by id.
DOCK_MENU_WORDS = {
    "doc-phone-refs": "References",
    "doc-format-toggle": "formatting toolbar",
    "doc-filed-menu": "Tags, category and space",
    "doc-paste-special": "Paste special",
    "doc-connections": "Connections",
    "doc-history": "History",
    "doc-replace-everywhere": "Replace in every document",
    "doc-copy-link": "Copy app link",
    "doc-ai-model": "Model for this feature",
    "doc-extract": "Extract notes",
    "doc-map-headings": "Map the headings",
    "doc-export-md": ".md",
    "doc-export-txt": ".txt",
    "doc-export-word": "Word",
    "doc-export-svg": ".svg",
    "doc-export-picture": ".png",
    "doc-copy-picture": "Copy as picture",
    "doc-export-slides": "slides",
    "doc-export-zip": "with images",
    "doc-export-pdf": "PDF",
    "doc-width-menu": "page width",
    "doc-page-view-menu": "Page view",
    "doc-text-size": "text size",
    "doc-line-spacing": "line spacing",
    "doc-toolbar-mode": "toolbar row",
    "doc-line-numbers-row": "line numbers",
    "doc-code-wrap-row": "wrap",
    "doc-whitespace-row": "whitespace",
    "doc-minimap-row": "minimap",
    "doc-vim-row": "Vim keys",
    "doc-dim-others": "Dim all but this paragraph",
    "doc-typewriter": "Keep this line centred",
    "doc-margin-reader": "Margin reader",
    "doc-serif": "Serif for reading",
    "doc-autocorrect-row": "Autocorrect",
    "doc-autocorrect-here-row": "Autocorrect in this document",
    "doc-complete-row": "Suggest words",
    "doc-suggest-row": "Suggest changes",
    "doc-suggest-next": "Review the next change",
    "doc-suggest-accept-all": "Accept all changes",
    "doc-suggest-reject-all": "Reject all changes",
    "doc-read-aloud": "Read aloud",
}
VIEW_WORDS = ("Live", "Source", "Split", "Plain", "Read", "Formatting", "AI edit", "Focus", "Run", "Format", "Assistant", "Snippets", "Find and replace", "Replace all", "Replace in every document", "Shift+Enter", "Esc")

#: popover id -> (the section it is in, the words it must carry)
SECTIONS = {
    "doc-list-help": (
        'id="doc-sidebar-list"',
        ("Recent", "New", "template", "All in Library", "rename", "archive", "delete"),
    ),
    "doc-outline-help": (
        'id="doc-sidebar-outline"',
        ("Outline", "Comments", "Linked from", "Notes it draws on", "References", "Attach a bookmark", "Where are my documents kept?"),
    ),
    "doc-dock-help": ('class="row space-between dock doc-dock"', VIEW_WORDS),
    "doc-ai-verb-help": (
        'id="doc-ai-panel"',
        ("Edit", "Write", "Remove", "Suggest an edit", "Stop", "Replace with this", "Cancel", "History"),
    ),
}


#: popover id -> the Guide pages that hold what the card leaves out, the one it links to first
PAGES = {
    "doc-list-help": ("documents-sidebar", "documents"),
    "doc-outline-help": ("documents-sidebar", "documents", "documents-comments"),
    "doc-dock-help": ("documents-toolbar", "documents-more-menu", "documents-controls", "documents-replace"),
    "doc-ai-verb-help": ("documents-agent-edit", "document-ai-edit"),
}


def _section_with_trigger(marker: str, pid: str) -> bool:
    """The '?' for `pid` sits after `marker` and before the section's own end:
    the nearest trigger above the popover must come after the section opens."""
    trigger = INDEX.find(f'data-help-for="{pid}"')
    start = INDEX.find(marker)
    return trigger != -1 and start != -1 and start < trigger


def test_each_documents_section_has_its_question_mark_and_popover():
    for pid, (marker, _words) in SECTIONS.items():
        assert INDEX.count(f'data-help-for="{pid}"') == 1, pid
        assert f'aria-controls="{pid}"' in INDEX, pid
        assert _section_with_trigger(marker, pid), f"{pid}: the '?' is not inside {marker}"


def test_the_guide_names_the_controls_of_each_section():
    for pid, (_marker, words) in SECTIONS.items():
        linked = re.search(rf'id="{pid}"[^>]*data-guide="([\w-]+)', INDEX)
        assert linked and linked.group(1) in PAGES[pid], pid
        text = guide(*PAGES[pid]).lower()
        missing = [word for word in words if word.lower() not in text]
        assert not missing, f"the Guide's {PAGES[pid]} do not name {missing}"


def test_the_dock_menu_rows_are_all_named_in_the_guide():
    start = INDEX.index('class="doc-dock-menu-list"')
    end = INDEX.index('id="doc-delete"', start)
    ids = []
    for tag in re.findall(r"<(?:button|label)\b[^>]*>", INDEX[start:end]):
        if "doc-dock-menu-item" not in tag:
            continue
        found = re.search(r'\bid="([^"]+)"', tag)
        if found:
            ids.append(found.group(1))
    assert ids, "no menu rows found: the markup moved"
    unnamed = [row for row in ids if row not in DOCK_MENU_WORDS]
    assert not unnamed, f"a new menu row needs a word in the Guide's documents-more-menu and a row here: {unnamed}"
    text = guide("documents-more-menu", "documents-toolbar").lower()
    missing = [word for word in DOCK_MENU_WORDS.values() if word.lower() not in text]
    assert not missing, f"the Guide's documents-more-menu does not name {missing}"
    assert "delete document" in text and "file type" in text
