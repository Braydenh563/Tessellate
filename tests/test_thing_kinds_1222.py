"""Source text: the rule is about what files may contain (no second table), which no behaviour shows.

One icon, one name and one opener for each kind of thing (L-general-3334, and the way in to 3324 and 3325).

`frontend/js/things.js` is the table. The app had eighteen of its own: a reminder was a bell in the palette, an alarm in
the day and a check in the search; a note was a sheet or a pencil; opening a goal from a chip and from a search ran two
different functions, and one of them did not know private goals. A list that types an icon for a kind of thing, or a
table of its own of how to open them, is what these tests refuse.
"""
import re
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
TABLE = (FRONTEND / "js" / "things.js").read_text(encoding="utf-8")
KINDS = dict(re.findall(r'^    (\w+): \{(?:\n)?\s*icon: "ph:([a-z-]+)"', TABLE, re.M))
ALIASES = dict(re.findall(r'(\w+): "(\w+)"', re.search(r"THING_ALIASES = \{([^}]+)\}", TABLE).group(1)))
FILES = [p for p in sorted((FRONTEND / "js").glob("*.js")) if p.name not in ("things.js", "things-open.js")]

#: Rows whose key is a kind's word and whose subject is not that kind of thing.
NOT_THE_THING = {
    ("quickadd.js", "link"),  # the quick bar's "save this address", an action
    ("library-create-skills.js", "map"),  # a board template drawn as a graph, not a mind map
    ("library-create-skills.js", "file"),  # Upload, an action
}


def _wanted(kind: str) -> str | None:
    return KINDS.get(ALIASES.get(kind, kind))


def test_the_table_covers_the_kinds_the_app_keeps():
    assert {
        "note", "document", "board", "map", "diagram", "code", "file", "image", "sketch", "recording", "bookmark",
        "reminder", "goal", "contact", "meeting", "chat", "space", "view", "template",
    } <= set(KINDS)
    css = (FRONTEND / "vendor" / "phosphor" / "style.css").read_text(encoding="utf-8")
    for kind, icon in KINDS.items():
        assert f".ph.ph-{icon}:before" in css, (kind, icon)
    assert len(set(KINDS.values())) == len(KINDS), "two kinds share an icon"


def test_no_list_types_an_icon_of_its_own_for_a_kind():
    row = re.compile(r'[\s{,](\w+): (?:\[|\{ (?:icon|glyph|label): )?"ph[: ](?:ph-)?([a-z-]+)')
    wrong = []
    for path in FILES:
        for kind, icon in row.findall(path.read_text(encoding="utf-8")):
            want = _wanted(kind)
            if want and icon != want and (path.name, kind) not in NOT_THE_THING:
                wrong.append(f"{path.name}: {kind} wears ph:{icon}, the table says ph:{want}")
    assert not wrong, "\n".join(wrong)


#: A menu row that makes or opens one names the thing after its verb.
VERBS = r"(?:New|Open|Open the|Open this|Add a|Make a|Make it a)"
WORDS = {
    "note": "note", "document": "document", "board": "board", "mind map": "map", "reminder": "reminder", "goal": "goal",
    "bookmark": "bookmark", "contact": "contact", "meeting": "meeting", "chat": "chat", "sketch": "sketch", "space": "space",
}


@pytest.mark.parametrize("source", ["js", "surfaces"])
def test_a_button_that_makes_or_opens_one_wears_its_icon(source):
    names = "|".join(sorted(WORDS, key=len, reverse=True))
    label = re.compile(rf'"ph:([a-z-]+) {VERBS} ({names})"')
    paths = FILES if source == "js" else [*sorted((FRONTEND / "surfaces").glob("*.html")), FRONTEND / "index.html"]
    if source == "surfaces":
        label = re.compile(rf'<i class="ph ph-([a-z-]+)[^"]*"[^>]*></i>\s*(?:<span>)?{VERBS} ({names})<')
    #: The plus of a "New …" button and the way-out arrow of an "Open …" say the verb.
    verbs = {"plus", "plus-circle", "arrow-square-out", "arrow-up-right", "arrow-right", "eye", "pencil-simple", "lock-simple", "user-plus", "folder-open"}
    wrong = []
    for path in paths:
        for icon, word in label.findall(path.read_text(encoding="utf-8")):
            if icon not in verbs and icon != KINDS[WORDS[word]]:
                wrong.append(f"{path.name}: “{word}” wears ph-{icon}")
    assert not wrong, "\n".join(wrong)


def test_a_chip_that_only_says_the_kind_wears_its_icon():
    """"Board" on a card, "Mind map" in a menu: the icon beside the bare word is the table's."""
    names = "|".join(sorted(WORDS, key=len, reverse=True))
    label = re.compile(rf'"ph:([a-z-]+) ({names})s?"', re.I)
    wrong = [
        f"{path.name}: “{word}” wears ph:{icon}"
        for path in FILES
        for icon, word in label.findall(path.read_text(encoding="utf-8"))
        if icon != KINDS[WORDS[word.lower()]]
    ]
    assert not wrong, "\n".join(wrong)


def test_no_second_table_of_how_things_open():
    opener = r"(?:openDocument|flashEntry|flashReminder(?:\.one)?|openConversation|openWhiteboardBoard|flashLibraryItem|openMeetingSheet)"
    row = re.compile(rf"[\s{{,](?:{'|'.join([*KINDS, *ALIASES])}): (?:async )?\(?\w*\)? => (?:void )?{opener}\(")
    found = [f"{p.name}: {hit.strip()}" for p in FILES for hit in row.findall(p.read_text(encoding="utf-8"))]
    assert not found, "openThing(kind, id) opens them all:\n" + "\n".join(found)


def test_a_picture_is_an_image_everywhere_it_is_a_kind():
    """Pictures were Photos in the timeline and Images in the Library."""
    named = [p.name for p in FILES if re.search(r'(?:label|many|one|name|title): "Photos?"', p.read_text(encoding="utf-8"))]
    assert not named, named
