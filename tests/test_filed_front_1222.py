"""Source text: node lifts the functions out of their files, and what is only wired (a menu row, a bundle) is read there.

The browser's half of "tags, categories and properties work everywhere": the Notes box finds and sorts by a property
(L-general-4637), the sidebar folds categories named "Uni/Biology" under Uni and opens to the tags most used
(L-general-4619, 4620, 4622), and every kind's card reads what it is filed under from one place (L-general-4609, 4613,
4617). The code runs under node, lifted from its files."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
NOTES = [
    {"id": 1, "tags": ["uni/bio", "reading"], "properties": {"Status": ["reading"], "Rating": ["2"], "Due": "2026-03-01"}},
    {"id": 2, "tags": ["uni/bio"], "properties": {"Status": ["to read"], "Rating": ["10"]}},
    {"id": 3, "tags": ["uni"], "properties": {}},
]


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _lift(name: str, *wanted: str) -> str:
    source, out = _read(name), []
    for one in wanted:
        found = re.search(rf"^( *)(?:function {one}\(.*?\n\1}}|const {one} = (?:[^\n]*;|\{{\n.*?\n\1\}};))\n", source, re.M | re.S)
        assert found, f"{one} not in {name}"
        out.append(found.group(0))
    return "\n".join(out)


def _node(body: str):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    ran = subprocess.run(["node", "-e", body], capture_output=True, text=True, timeout=30)
    assert ran.returncode == 0, ran.stderr[-1500:]
    return json.loads(ran.stdout)


def _props(expression: str):
    #: The lift of `name:value` alone: the replace `parseNoteQuery` starts with, as it stands in the file.
    lift = re.search(r'raw = \(raw \|\| ""\)\.replace\(\n.*?\n  \);', _read("notes-list.js"), re.S)
    assert lift
    pieces = _lift("notes-list.js", "noteProps")
    return _node(f"""
const allEntries = {json.dumps(NOTES)};
{pieces}
function asked(raw) {{ const query = {{ props: [] }}; {lift.group(0)} return {{ props: query.props, rest: raw.trim() }}; }}
const ids = (raw) => {{ const {{ props }} = asked(raw); return allEntries.filter((e) => props.every((p) => noteProps.says(e, p))).map((e) => e.id); }};
console.log(JSON.stringify({expression}));
""")


@pytest.mark.parametrize(("typed", "ids"), [
    ("status:reading", [1]), ("Status:READ", [1, 2]), ('status:"to read"', [2]), ("rating:>2", [2]), ("rating:<=2", [1]),
    ("-status:reading", [2, 3]), ("due:<2026-04-01", [1]), ("rating:2 status:reading", [1]),
])
def test_the_notes_box_finds_by_a_property(typed: str, ids: list[int]) -> None:
    assert _props(f"ids({json.dumps(typed)})") == ids


def test_only_a_property_some_note_has_is_taken_from_the_box() -> None:
    """`tag:` and the like keep their own meaning, and a colon in plain words is words."""
    for typed in ("tag:uni", "is:pinned", "note: ring the dentist", "at 10:30", "https://example.com/a"):
        assert _props(f"asked({json.dumps(typed)})") == {"props": [], "rest": typed}
    assert _props('asked("cells status:reading")')["rest"] == "cells"


def test_a_sort_by_a_property_goes_by_size_with_the_notes_without_it_last() -> None:
    assert _props('[...allEntries].sort(noteProps.order("rating")).map((e) => e.id)') == [1, 2, 3]
    assert _props('[...allEntries].sort(noteProps.order("due")).map((e) => e.id)') == [1, 3, 2]


def _nest(names: list[str]):
    return _node(f"""
{_lift("sidebar-more.js", "parentsOf", "nestOrder")}
const names = {json.dumps(names)};
const by = (a, b) => a.localeCompare(b);
console.log(JSON.stringify(nestOrder(names, parentsOf(names), by).map((r) => [r.name, r.under])));
""")


def test_nested_categories_are_drawn_under_their_parent() -> None:
    assert _nest(["Uni/History", "Unit", "Uni", "Home", "Uni/Biology/Cells", "Uni/Biology"]) == [
        ["Home", []], ["Uni", []], ["Uni/Biology", ["Uni"]], ["Uni/Biology/Cells", ["Uni", "Uni/Biology"]], ["Uni/History", ["Uni"]], ["Unit", []],
    ]


def test_a_slash_in_one_name_alone_is_only_a_name() -> None:
    assert _nest(["AI/ML", "Home"]) == [["AI/ML", []], ["Home", []]]
    assert _nest(["Work/B", "Work/A"]) == [["Work", []], ["Work/A", ["Work"]], ["Work/B", ["Work"]]]


def test_the_sidebar_counts_a_nested_tag_under_its_parent_once_a_note() -> None:
    assert _node(f"""
const allEntries = {json.dumps(NOTES + [{"id": 4, "tags": ["uni/bio", "uni/art"]}])};
const noteListed = () => true; const compareCategoryNames = (a, b) => a.localeCompare(b); const TAGS_SHOWN = 3;
{_lift("sidebar-more.js", "mostUsedTags")}
console.log(JSON.stringify(mostUsedTags()));
""") == [["uni", 4], ["uni/bio", 3], ["reading", 1]]


def test_a_category_chosen_shows_the_notes_nested_under_it() -> None:
    body = _lift("notes-list-view.js", "inCategory")
    assert _node(body + """
console.log(JSON.stringify(["Uni", "uni/Biology", "Uni/Biology", "Unit", null].map((category) => inCategory({ category }, "Uni"))));
""")[::2] == [True, True, False]


def test_a_category_made_now_stays_shown_while_it_is_empty() -> None:
    panel = _read("categories-panel.js")
    assert "foldSide.made" in panel and re.search(r"foldSide\.made\.(add|has)\(", panel)


def test_every_kind_reads_what_it_is_filed_under_from_one_place() -> None:
    said = _node(f"""
{_lift("filed.js", "tagWords", "filedWords")}
console.log(JSON.stringify([filedWords({{ tags: ["holiday", "beach"], category: "Travel" }}), filedWords({{ tags: [], category: null }})]));
""")
    assert said == ["Travel · #holiday #beach", ""]
    for name in ("library.js", "library-docs-images.js", "meetings-recordings-more.js", "documents-subpages.js"):
        assert re.search(r"\bfiledLine(?:\.\w+)?\(", _read(name)), name


def test_every_kind_has_a_way_to_another_space() -> None:
    for name, kind in (("shell-reminders.js", "reminder"), ("contacts.js", "contact"), ("chat-list.js", "chat")):
        assert f'moveThingsToSpace("{kind}", [' in _read(name), name
    assert 'filedLine.menu("bookmark", ' in _read("library-links.js")
    assert "moveNotesToSpace([entry.id])" in _read("entry-menu.js")


def test_a_row_that_only_shows_more_rows_leaves_the_phone_drawer_open() -> None:
    """Tags and Show empty add rows to the list the drawer holds: closing it hid what the press had just shown."""
    pick = re.search(r"closeOnChoose = \(asideId, ids, pick = (.*?)\) => \{\n", _read("phone-shell.js"))
    assert pick and '[data-row="tags"]' in pick.group(1) and ".category-empty-toggle" in pick.group(1)


def test_an_empty_filed_line_says_what_its_button_adds() -> None:
    """The viewer's "Filed under" over a file with no tag was a lone ⋯: it names what it adds until there is something."""
    line = _read("filed.js").split("async function filedLine")[1].split("filedFilter.has")[0]
    empty = line.split("if (!filedWords(row) && !props.length) {")[1].split("}")[0]
    assert 'setLabel(opener, "ph:tag Add a tag or category")' in empty and 'removeAttribute("aria-label")' in empty


def test_a_picture_has_one_name_on_all_and_on_images() -> None:
    card = _read("library-cards.js").split("function libraryCard(item)")[1]
    assert 'item.kind === "image" && pictureName({ original_name: item.title })' in card
