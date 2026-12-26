"""Source text: a rule or list the app holds in one place is not written out a second time.

Each check names the place a reader imports from. Two copies drift: before this
file, the month names were typed in forty modules and the picture file types in
twenty, and the picture ones no longer agreed.
"""

from __future__ import annotations

import ast
import functools
import re
from pathlib import Path

import pytest

from tessellate.api import routes_files
from tessellate.core import picture_kinds, webimage
from tessellate.core.calendar_words import MONTHS, WEEKDAYS

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "tessellate"
JS = ROOT / "frontend" / "js"

#: The names one after another, however they are held apart: a table, an alternation, a list in a sentence.
_SEP = r"[|,)(?:]+"
CALENDAR = re.compile(_SEP.join(MONTHS) + "|" + _SEP.join(WEEKDAYS), re.I)


@functools.cache
def _trees() -> dict[str, ast.Module]:
    return {p.relative_to(SRC).as_posix(): ast.parse(p.read_text(encoding="utf-8")) for p in sorted(SRC.rglob("*.py"))}


def _strings(node: ast.AST) -> str:
    """The text one literal holds: a string, or a list, set or map of them."""
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else ""
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return ",".join(_strings(item) for item in node.elts)
    if isinstance(node, ast.Dict):
        return ",".join(_strings(item) for item in (*node.keys, *node.values) if item is not None)
    return ""


def _literals(source: str):
    """(module, line, text) of every literal in `src`, but the ones in `source`."""
    for name, tree in _trees().items():
        if name == source:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.Constant, ast.List, ast.Tuple, ast.Set, ast.Dict)):
                text = _strings(node)
                if text:
                    yield name, node.lineno, text


def test_the_month_and_weekday_names_are_written_once():
    again = sorted({f"{name}:{line}" for name, line, text in _literals("core/calendar_words.py") if CALENDAR.search(text)})
    assert not again, f"take the names from core/calendar_words.py: {again}"


def test_no_module_says_a_day_or_a_month_its_own_way():
    """`calendar`'s names follow the machine's locale; "8 December, and the year when it is not this one" is `day_said`."""
    local = re.compile(r"\bcalendar\.(?:month|day)_(?:name|abbr)\b")
    year = re.compile(r"(?:MONTHS\[|%B).*\.year (?:==|!=)|\.year (?:==|!=).*(?:MONTHS\[|%B)")
    found = [
        f"{name}:{n}"
        for name in _trees() if name != "core/calendar_words.py"
        for n, line in enumerate((SRC / name).read_text(encoding="utf-8").splitlines(), 1)
        if local.search(line) or year.search(line)
    ]
    assert not found, f"use day_said or month_said of core/calendar_words.py: {found}"


def test_the_picture_kinds_are_written_once_in_python():
    three = [re.compile(rf"\.?\b{kind}\b") for kind in ("png", "gif", "webp")]
    again = sorted({
        f"{name}:{line}" for name, line, text in _literals("core/picture_kinds.py")
        if len(text) < 400 and "image/" not in text and all(rx.search(text) for rx in three) and re.search(r"\.png|\|gif", text)
    })
    assert not again, f"take the kinds from core/picture_kinds.py: {again}"


#: The kinds each script may list, and why it is not simply `isPictureName`.
JS_PICTURE_LISTS = {
    "att-chip.js": picture_kinds.PICTURES,
    #: A page the reader can open; the OCR workspace also opens a PDF.
    "lightbox-read.js": picture_kinds.READABLE,
    "library-ocr-pages.js": picture_kinds.READABLE | {".pdf"},
    #: What the viewer draws; anything else goes to the document reader.
    "lightbox-view.js": picture_kinds.DRAWN,
    #: What `/media/upload` takes from a drop: an SVG only comes from a board, a video from a document.
    "chat-docs.js": routes_files.MEDIA_SUFFIXES - {".svg", ".mp4", ".webm"},
    #: A web address the board keeps as a picture: what the server fetches, and an SVG.
    "whiteboard-pointer-more.js": set(webimage._SUFFIX.values()) | {".jpeg", ".svg"},
}


def _expand(alternation: str) -> set[str]:
    """".png", ".jpg" and ".jpeg" of "png|jpe?g"."""
    kinds: set[str] = set()
    for word in alternation.replace("hei[cf]", "heic|heif").split("|"):
        kinds |= {"." + word.replace("?", ""), "." + re.sub(r".\?", "", word)}
    return kinds


def test_the_page_lists_the_picture_kinds_the_server_does():
    found = {
        path.name: _expand(m[1])
        for path in sorted(JS.glob("*.js"))
        for m in re.finditer(r"\\\.\((?:\?:)?((?:[a-z?]+(?:\[cf\])?\|)+[a-z?]+(?:\[cf\])?)\)", path.read_text(encoding="utf-8"))
        if "webp" in m[1]
    }
    assert found == JS_PICTURE_LISTS


def test_a_list_is_said_one_way():
    """"A, B and C" is `core/listing.listed`; `realise.join_items` adds the comma an item with its own "and" needs."""
    own = re.compile(r"""['"], ['"]\.join\((\w+)\[:-1\]\).*\b\1\[-1\]""")
    found = [f"{name}:{n}" for name in _trees() for n, line in enumerate((SRC / name).read_text(encoding="utf-8").splitlines(), 1) if own.search(line)]
    allowed = {"core/listing.py", "ai/realise.py", "ai/composer_compose.py"}  # the last joins in the voice's own way ("plus")
    assert not [f for f in found if f.split(":")[0] not in allowed], f"use listed() of core/listing.py: {found}"


def test_the_first_line_of_a_note_is_read_one_way():
    own = re.compile(r"""l?strip\(\)\.split(?:lines)?\((?:"\\n"(?:, 1)?)?\)\[0\]|next\(\((\w+)(?:\.strip\(\))? for \1 in .*split(?:lines)?\((?:"\\n")?\) if \1\.strip\(\)\), ""\)""")
    found = [
        f"{name}:{n}" for name in _trees() if name != "core/first_line.py"
        for n, line in enumerate((SRC / name).read_text(encoding="utf-8").splitlines(), 1)
        if own.search(line) and "reversed(" not in line and 'startswith("%%")' not in line  # a last line, and a diagram's first word
    ]
    assert not found, f"use core/first_line.py: {found}"


def test_who_is_on_this_computer_is_decided_in_one_place():
    """The network ranges and the proxy headers guard sign-in, so a second copy is a door left open."""
    found = sorted({
        f"{name}:{line}" for name, line, text in _literals("core/netbind.py")
        if re.fullmatch(r"x-forwarded-for|x-real-ip|192\.168\.0\.0/16|169\.254\.0\.0/16|fc00::/7", text)
    })
    assert not found, f"take the list from core/netbind.py: {found}"


def test_moments_change_to_and_from_utc_in_one_place():
    """A copy that only strips the zone is hours out, and it reads just like the ones that convert."""
    said = re.compile(
        r"(?P<a>[\w.]+) if (?P=a)\.tzinfo else (?P=a)\.replace\(tzinfo=(?:timezone\.utc|UTC)\)"
        r"|(?P<b>[\w.]+)\.replace\(tzinfo=(?:timezone\.utc|UTC)\) if (?P=b)\.tzinfo is None else (?P=b)"
        r"|if (?P<c>[\w.]+)\.tzinfo is None:\n +(?P=c) = (?P=c)\.replace\(tzinfo=(?:timezone\.utc|UTC)\)\n"
        r"|\.astimezone\((?:timezone\.utc|UTC)\)\.replace\(tzinfo=None\)(?: if |$)")
    found = sorted({
        f"{path.relative_to(SRC)}:{text[: hit.start()].count(chr(10)) + 1}"
        for path in SRC.rglob("*.py") if path.name != "clock.py"
        for text in [path.read_text(encoding="utf-8")] for hit in said.finditer(text)
    })
    assert not found, f"use clock.naive_utc or clock.aware_utc: {found}"


#: A name in a file format: the backup keeps it whatever the notebook's own file is called.
_ONLY_LOOKS_THE_SAME = {"core/backup_bundle.py": "DB_MEMBER"}


def _named_values(name: str, tree: ast.Module):
    """(module, name, value) of each table, text or pattern long enough to be a rule and not a coincidence."""
    for node in tree.body:
        target = node.targets[0] if isinstance(node, ast.Assign) else getattr(node, "target", None)
        value = getattr(node, "value", None)
        if not isinstance(target, ast.Name) or value is None or _ONLY_LOOKS_THE_SAME.get(name) == target.id:
            continue
        call = getattr(value.func, "attr", getattr(value.func, "id", "")) if isinstance(value, ast.Call) else ""
        if call and call not in ("compile", "lazy_compile", "frozenset", "set", "tuple", "dict"):
            continue
        held = value.args[0] if call and value.args else value
        entries = len(getattr(held, "elts", getattr(held, "keys", (1, 2))))
        if entries > 1 and len(_strings(held)) >= (30 if "compile" in call else 12):
            yield name, target.id, ast.unparse(value).replace("lazy_compile", "re.compile")


def test_a_named_value_is_written_in_one_module():
    homes: dict[str, set[str]] = {}
    for module, tree in _trees().items():
        for name, target, value in _named_values(module, tree):
            homes.setdefault(value, set()).add(f"{name}:{target}")
    again = [sorted(places) for places in homes.values() if len({p.split(":")[0] for p in places}) > 1]
    assert not again, f"import the value from the module that owns the rule: {again}"


#: A note link's shape as a pattern: the find, the brackets off, and a block's safe address.
JS_LINK = re.compile(r"\\\[\\\[\(?\[\^\[\\\]\]\{1,120\}|\\\[\\\[\(\?:\[\^\[\\\]\|\]|/\^\\\[\\\[\|\\\]\\\]\$/|https\?:\\/\\/\[\^\\s\"\]\+\|\\\[\\\[")


def test_the_page_reads_a_note_link_one_way():
    again = {p.name: len(found) for p in JS.glob("*.js") if (found := JS_LINK.findall(p.read_text(encoding="utf-8")))}
    home, mermaid = again.pop("shell-reminders.js"), again.pop("documents-mermaid.js")
    assert home == 4, "the pattern, the words shown, a written link and the embed line"
    assert mermaid == 1, "a block's safe address, which its grammar gives out as `diagramModel.safeTarget`"
    assert not again, f"`wikiLinks` (shell-reminders.js) finds, names and checks a note link: {again}"


#: What the page reads one way, the pattern a second copy would hold, and the files with a rule of their own: the diagram
#: writer's colours are lower case in its own text, and the companion's pages have no menus.js (L-general-3732).
#: The sketch pad runs on its own page too (`tools/sketch-standalone/`), with none of the app's scripts beside it.
_PAD = {"sketch-colour.js", "sketch-file.js"}
_PAGE_HELPERS = {
    "`hexRgb.six(colour)`": (r"/\^#\[0-9a-f\]\{6\}\$/i?\.test\(", {"prefs.js", "documents-mermaid.js", *_PAD}),
    "`escapeForFind(words)`": (re.escape(r"[.*+?^${}()|[\]\\]"), {"wiring.js"}),
    "`nearestScrollParent.scrolls(box)`": (r"auto\|scroll\)?/\.test\((?!across\.overflowX)", {"menus.js", "avatars-place.js"}),
    "`hexRgb(colour)`": (r">> 16\) & 255", {"prefs.js", *_PAD}),
}


@pytest.mark.parametrize("helper", _PAGE_HELPERS)
def test_a_small_page_helper_is_written_once(helper: str):
    pattern, own = _PAGE_HELPERS[helper]
    found = {p.name for p in JS.glob("*.js") if re.search(pattern, p.read_text(encoding="utf-8"))}
    assert found and found <= own, f"use {helper} here: {sorted(found - own)}"
