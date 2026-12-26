"""A question about a button by its name, answered from the pages themselves (L-general-3111).

The Guide's topics name the controls people ask about most. Asked "where is Full screen?" or "what does Arrange
do?" it called 270 of the app's own 1,101 labels "outside the app". Nothing about them is written here: the label,
the menu it sits in and the tooltip that says what it does are read from the pages the app ships, once, the first
time a question matches no topic.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path
from typing import NamedTuple

from tessellate.ai import AI_NAME
from tessellate.core import paths
from tessellate.core.lazyre import lazy_compile

#: What each page is called in a sentence, the topic that tells more, and the open tab it answers for.
_PAGES = {
    "index": ("on every page", "tabs-overview", ""),
    "agent-monitor": ("in the Activity panel", "activity", ""),
    "chat": ("in Chat", "ask-chat", "chat"),
    "documents": ("in a document", "documents", "documents"),
    "graph": ("on the Graph", "graph", "graph"),
    "library": ("in the Library", "library", "library"),
    "notes": ("in Notes", "capture", "notes"),
    "ocr": ("where you read text from a picture", "ocr-workspace", "ocr"),
    "reminders": ("in Reminders", "reminders", "reminders"),
    "settings": ("in Settings", "settings-overview", "settings"),
    "timeline": ("on the Timeline", "timeline", "timeline"),
}
#: Parts of a page that are a place of their own, by the id of the box that holds them.
_PARTS = {
    "library-view-whiteboard": ("on a board or map", "whiteboard", "library"),
    "settings-modal": _PAGES["settings"],
    "tab-dashboard": ("on the Dashboard", "dashboard", "dashboard"),
    "top-bar": ("in the bar at the top", "tabs-overview", ""),
    "status-bar": ("in the bar at the bottom", "statusbar", ""),
}
#: A button a script makes is where that script's part of the app is, by the first word of its file name (or the whole name).
_SCRIPTS = {
    name: place
    for place, names in {
        _PARTS["library-view-whiteboard"]: "whiteboard",
        _PAGES["documents"]: "diagram doc documents image math",
        _PAGES["graph"]: "graph",
        _PAGES["chat"]: "answer ask chat reply",
        _PAGES["notes"]: "capture categories entry note notes tag tidy",
        _PAGES["library"]: "boards contact contacts library meetings",
        _PAGES["reminders"]: "reminder tasks shell-reminders",
        _PAGES["timeline"]: "timeline",
        _PAGES["settings"]: "settings",
        _PARTS["tab-dashboard"]: "clock dash dashboard",
        _PARTS["status-bar"]: "status",
        _PAGES["agent-monitor"]: "activity",
    }.items()
    for name in names.split()
}
#: The one way a script names a button: its picture and words, then the tooltip that says what it does.
_MADE = lazy_compile(r'\b(?:smallButton|makeMenuItem|buildMenuGroupButton)\(\s*"ph:[\w-]+ ([^"]+)",.{0,60}?"([^"]{6,})"', re.S)
_VOID = frozenset("area base br col embed hr img input link meta source track wbr".split())
_KEYS = lazy_compile(r"\s*\([^()]*\)\s*$")
_LEAD = lazy_compile(
    r"^\s*(?:please\s+)?(?:where (?:can|do) i (?:find|see|open)|(?:where|what)(?:'s|\s+is|\s+are|\s+does|\s+do)|"
    r"how (?:do|can) i (?:use|press|find|open|get to|turn on)|tell me about|explain)\s+(?:the\s+)?",
    re.I,
)
_TAIL = lazy_compile(r"(?:\s+(?:button|menu|option|setting|tab|control|command))?(?:\s+(?:do|does|for|mean|used for|at))?[\s?.!…]*$", re.I)
#: Places named in one answer: more is a list nobody reads.
MAX_PLACES = 3


class Label(NamedTuple):
    place: str  # empty for a button of no one page
    topic: str
    tab: str
    part: str  # the menu or panel it is in, as its own label says it
    words: str
    says: str  # its tooltip, when that says more than the label


class _Page(HTMLParser):
    """Every button of one page, with the labelled boxes round it."""

    def __init__(self, stem: str, names: dict[str, str]) -> None:
        super().__init__()
        self.stem, self.names = stem, names
        self.open: list[tuple[str, dict[str, str]]] = []
        self.depth = 0
        self.text = ""
        self.found: list[tuple[str, dict[str, str], list[dict[str, str]]]] = []
        self.heads: dict[str, str] = {}  # the words of each named element, for `aria-labelledby`

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _VOID:
            return
        self.open.append((tag, {k: v or "" for k, v in attrs}))
        if tag == "button":
            self.depth, self.text = len(self.open), ""

    def handle_data(self, data: str) -> None:
        if (held := self.open[-1][1].get("id") if self.open else "") and data.strip():
            self.heads[held] = " ".join(f"{self.heads.get(held, '')} {data}".split())
        if self.open and self.open[-1][0] in ("h1", "h2", "h3") and data.strip():
            for _tag, box in self.open:
                box.setdefault("_heading", " ".join(data.split()))
        if self.depth and not any(tag == "kbd" or "shortcut" in a.get("class", "") for tag, a in self.open[self.depth:]):
            self.text += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "button" and self.depth and len(self.open) >= self.depth:
            self._keep(self.open[self.depth - 1][1])
            self.depth = 0
        while self.open and self.open.pop()[0] != tag:
            pass

    def _keep(self, button: dict[str, str]) -> None:
        words = " ".join(self.text.split()) or button.get("aria-label", "")
        for held in (button.get("aria-controls"), button.get("data-target")):
            if held:
                self.names.setdefault(held, words)
        if section := button.get("data-section"):
            self.names.setdefault(f"settings-{section}", words)
        #: The "?" beside a heading is help itself, and a label with no word in it is a picture.
        if "data-help-for" not in button and re.search(r"[^\W\d_]{2}", words):
            self.found.append((words, button, [a for _tag, a in self.open[: self.depth - 1]]))


def _key(words: str) -> str:
    return " ".join(_KEYS.sub("", words).strip(" …?!.").casefold().split()).removeprefix("the ")


def _boxed(page: _Page, box: dict[str, str]) -> str:
    """What a box round a button is called: its tab's word, its own label, or the heading that names it."""
    return page.names.get(box.get("id", "")) or box.get("aria-label", "") or page.heads.get(box.get("aria-labelledby", ""), "")


def _label(page: _Page, words: str, button: dict[str, str], boxes: list[dict[str, str]]) -> Label:
    if button.get("data-section"):
        return Label(*_PAGES["settings"], "", words, "a page of its own")
    place, topic, tab, parts = _around(page, words, boxes)
    says = button.get("aria-description") or button.get("title", "")
    if _key(says) == _key(words) or len(says) <= len(words):
        says = ""
    return Label(place, topic, tab, ", ".join(parts[:2]), _KEYS.sub("", words).rstrip("…"), says.rstrip("."))


def _around(page: _Page, words: str, boxes: list[dict[str, str]]) -> tuple[str, str, str, list[str]]:
    """Where a button is: its page, the page's topic and tab, and the named boxes round it, outermost first."""
    place, topic, tab = _PAGES[page.stem]
    parts: list[str] = []
    for box in boxes:
        if (held := box.get("id", "")) in _PARTS:
            place, topic, tab = _PARTS[held]
            parts = []
        elif page.stem == "index" and not tab and (box.get("role") == "dialog" or "space-dialog" in box.get("class", "")):
            name = _boxed(page, box) or box.get("_heading", "")
            place, parts = f"in the window named “{name}”" if name else place, []
        elif (name := _boxed(page, box)) and name not in parts and _key(name) != _key(words):
            parts.append(name)
    return place, topic, tab, parts


def _made(scripts: Path) -> Iterator[tuple[str, Label]]:
    """The buttons the scripts make, which no page has: each needs a tooltip, the only thing said of it there."""
    for script in sorted(scripts.glob("*.js")):
        place, topic, tab = _SCRIPTS.get(script.stem) or _SCRIPTS.get(script.stem.split("-")[0], ("", "tabs-overview", ""))
        for made in _MADE.finditer(script.read_text(encoding="utf-8")):
            yield _key(made[1]), Label(place, topic, tab, "", _KEYS.sub("", made[1]).rstrip("…"), made[2].rstrip("."))


@functools.lru_cache(maxsize=1)
def labels() -> dict[str, tuple[Label, ...]]:
    """Every button's label in the app's pages, folded, with each place that has it."""
    names: dict[str, str] = {}
    read = []
    root = paths.bundle_root() / "frontend"
    for page in [root / "index.html", *sorted((root / "surfaces").glob("*.html"))]:
        if page.stem not in _PAGES or not page.exists():
            continue
        parser = _Page(page.stem, names)
        parser.feed(page.read_text(encoding="utf-8"))
        read.append(parser)
    out: dict[str, dict[Label, None]] = {}
    for parser in read:
        for words, button, boxes in parser.found:
            out.setdefault(_key(words), {})[_label(parser, words, button, boxes)] = None
    paged = frozenset(out)
    for key, label in _made(root / "js"):
        if key not in paged and re.search(r"[^\W\d_]{2}", key):
            out.setdefault(key, {})[label] = None
    return {key: tuple(found) for key, found in out.items() if key}


def asked(question: str) -> str:
    """The label a question names: "what does the Arrange menu do?" is "arrange"."""
    return _key(_TAIL.sub("", _LEAD.sub("", question or "", count=1), count=1))


def _says(label: Label) -> str:
    says = label.says
    #: A tooltip's own capital goes after the colon, never a name's ("Atlas", "PDF") or a sentence's of several.
    if says[1:2].islower() and not says.startswith(AI_NAME) and ". " not in says:
        return says[0].lower() + says[1:]
    return says


def _line(label: Label) -> str:
    where = f"{label.place}, under {label.part}" if label.part else label.place
    says = _says(label)
    return f"{where}: {says}." if says else f"{where}."


def unsaid(question: str, topics: list[dict]) -> bool:
    """Whether a question is a button's whole name, of two words or more, that none of the topics found for it says:
    "where is Panel layouts?" found the note templates by the one word they share."""
    name = asked(question)
    return " " in name and name in labels() and not any(name in str(topic).casefold() for topic in topics)


def find(question: str, tab: str | None = None) -> tuple[str, str] | None:
    """What a button by this name is and the topic to read on, or None when the app has no such button."""
    #: The second is a name that ends in a word a question does ("Open to look at").
    names = (asked(question), _key(_LEAD.sub("", question or "", count=1)), _key(question))
    found = next((known for name in names if (known := labels().get(name))), None)
    if not found:
        return None
    #: One line a menu: of two buttons in it the one whose tooltip says what it does.
    menus: dict[tuple[str, str], Label] = {}
    for label in sorted(found, key=lambda one: one.tab != (tab or "-")):
        kept = menus.setdefault(key := (label.place, label.part.split(", ")[0]), label)
        if label.says and not kept.says:
            menus[key] = label
    places = list(menus.values())
    first = places[0]
    if not first.place:
        return f"**{first.words}**: {_says(first)}.", first.topic
    if len(places) == 1:
        return f"**{first.words}** is {_line(first)}", first.topic
    rows = "\n".join(f"- {line[0].upper()}{line[1:]}" for line in map(_line, places[:MAX_PLACES]))
    lead = "in more than one place" if len(places) <= MAX_PLACES else f"in {len(places)} places, these first"
    return f"**{first.words}** is {lead}:\n\n{rows}", first.topic


def named(question: str) -> str:
    """The question as it was typed when it names a button, else nothing: a button's name is not a misspelling."""
    return question if find(question) else ""
