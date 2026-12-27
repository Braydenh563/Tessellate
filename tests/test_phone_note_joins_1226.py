"""Source text: the pages are drawn by lazy scripts with no DOM here; each was measured in the app at 390.

A note on a phone, its category in the editor, and its name elsewhere (free roam, 2026-12-26).

The other notes about one person were four taps from an open note on a phone; the list said "Needs a category" over an
editor that said "Uncategorised"; and a joined note's name stopped in the middle of a word."""

from __future__ import annotations

import json
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from tessellate.entry import service
from tests._app_js import app_js_text

JS = app_js_text()


def _body(start: str, end: str) -> str:
    at = JS.index(start)
    return JS[at : JS.index(end, at)]


def _entry(content: str) -> SimpleNamespace:
    return SimpleNamespace(id=1, content=content, title=None, is_private=False, sealed_placeholder=False)


def test_a_joined_notes_name_ends_at_a_word() -> None:
    text = "Met Priya for coffee at Lark Lane. She is moving to Leeds in March and wantsaverylongword help"
    label = service.connection_label(_entry(text), 80)
    assert label.endswith("…") and len(label) <= 81
    kept = label.rstrip("…").rstrip()
    assert text.startswith(kept) and not text[len(kept)].isalnum(), label


def test_a_short_name_is_whole() -> None:
    assert service.connection_label(_entry("Wifi: network Larkhouse"), 80) == "Wifi: network Larkhouse"


def test_the_phones_note_page_draws_the_columns_own_groups() -> None:
    page = _body("function openNotePage(", "\n}\n")
    assert "drawNotesRail.page(joins, entry, leave," in page
    #: A row turns the page with this note kept on the way, and Back goes to the last of them.
    assert "[...via, entry.id]" in page and "turnTo(via.at(-1), via.slice(0, -1))" in page
    joined = _body("drawNotesRail.page = async", "\n};\n")
    assert "buildConnectionGroups(" in joined and "!(links || again)" in joined


NODE = r"""
const events = [];
globalThis.document = {};
globalThis.Event = class { constructor(type) { this.type = type; } };
globalThis.categoryMark = (name) => name;
globalThis.filingChoiceChips = { of: async (entry) => { events.push("asked"); return entry.offers; } };
const renderEditForm = { pickCategory: (select, name) => { select.value = name; } };
__BODY__
(async () => {
  const select = { value: "Uncategorised", options: [{ value: "Uncategorised" }, { value: "People" }], dispatchEvent: (e) => events.push(e.type) };
  const waits = { matches: () => true }, filed = { matches: () => false };
  const offers = { categories: [{ name: "People", why: "It names Priya" }], new: { name: "Fitness", why: "It says run" } };
  const rows = await renderEditForm.offered({ offers }, select, waits);
  rows[1].run();
  const made = { ...select, options: [...select.options, { value: "Fitness" }] };
  const again = await renderEditForm.offered({ offers }, made, waits);
  const before = events.length;
  const none = await renderEditForm.offered({ offers }, select, filed);
  console.log(JSON.stringify({ labels: rows.map((r) => r.label), value: select.value, events, again: again.length, none: none.length, quiet: events.length === before }));
})();
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_editors_menu_leads_with_the_cards_offers() -> None:
    body = _body("renderEditForm.offered = async", "\n};\n") + "\n};\n"
    done = subprocess.run(["node", "-e", NODE.replace("__BODY__", body)], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-600:]
    got = json.loads(done.stdout)
    assert got["labels"] == ["File in People", "ph:folder-plus New: Fitness"]
    assert got["value"] == "Fitness" and got["events"][:2] == ["asked", "change"]
    assert got["again"] == 1, "one already made is an option, not an offer to make it twice"
    assert got["none"] == 0 and got["quiet"], "a filed note asks nothing"


def test_the_editors_chip_takes_the_lists_words_from_the_list() -> None:
    form = _body("const drawCategoryChip = (picked) => {", "drawCategoryChip(null);")
    assert "entryItem.heldMark(entry, categoryChip)" in form and "Needs a category" not in form
    assert "entryItem.heldMark = heldCategoryMark;" in JS


def test_a_phones_note_card_spends_no_row_on_a_gap() -> None:
    """Sixteen everyday notes were 2,286px of list at 390 and are 1,840: the rows' 20px gap already keeps two presses 44px
    apart, so an offer adds no margin of its own, and the time fits beside "+1" and Add tags."""
    from tests._app_js import FRONTEND_DIR as FRONTEND  # noqa: PLC0415

    css = (FRONTEND / "css/07-whiteboard-misc.css").read_text(encoding="utf-8")
    at = css.index("#entry-list:not(.is-rows) .note-meta > .chip.suggested-tag {")
    assert "margin-block: 0;" in css[at : css.index("}", at)]
    forms = (FRONTEND / "css/01-forms-settings.css").read_text(encoding="utf-8")
    assert "calc(var(--target-min) - 1.5rem)" in forms, "the row gap that makes the margin unneeded"
