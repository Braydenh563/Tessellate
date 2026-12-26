"""HTML as Markdown, once: a clipped web page, a saved page opened as a document, and the notes
Evernote, Apple Notes and Notion write as HTML.

There were two writers, each losing different things: one ran the cells of a table together ("AB"),
put a listing on one line and flattened a nested list; the other flattened the list and read a page
laid out in a table as one. The callers differ in what they keep of a page and which addresses
they allow, so they build the tree and pass `link` and `image`; how it is written is here.

Nothing here fetches or runs anything: text in, text out.
"""

from __future__ import annotations

import html
import logging
import re
from collections.abc import Callable
from html.parser import HTMLParser

from tessellate.core import task_line

logger = logging.getLogger(__name__)

#: No closing tag, so nothing can be inside one.
VOID = {"br", "hr", "img", "meta", "link", "input", "source", "wbr", "area", "base", "col", "embed", "param", "track"}
#: Contents that are never prose.
NOT_PROSE = {"script", "style", "head", "noscript", "template", "svg", "iframe"}

_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
#: Written as one piece of Markdown of their own.
_OWN = _HEADINGS | {"blockquote", "pre", "ul", "ol", "table", "hr"}
#: Start on a new line, whatever is in them.
_BLOCKS = _OWN | {
    "p", "li", "td", "th", "dt", "dd", "figcaption", "caption", "tr", "tbody", "thead", "tfoot", "div", "section",
    "article", "main", "header", "footer", "aside", "nav", "figure", "dl", "details", "summary", "address", "form",
    "fieldset", "html", "body",
}
_MARKS = {
    "strong": ("**", "**"), "b": ("**", "**"), "em": ("*", "*"), "i": ("*", "*"), "s": ("~~", "~~"), "del": ("~~", "~~"),
    "strike": ("~~", "~~"), "mark": ("==", "=="), "u": ("<u>", "</u>"), "sup": ("<sup>", "</sup>"), "sub": ("<sub>", "</sub>"),
}
#: Elements deeper than this are read as if beside their parent: the writer calls itself once a level,
#: and a hostile page can nest a hundred thousand.
_DEEPEST = 120
#: Google Docs wraps everything it copies in a `<b>` that is not bold.
_NOT_BOLD = re.compile(r"font-weight:\s*(?:normal|400)")
_LANGUAGE = re.compile(r"\b(?:language|lang|highlight-source)-([\w+#.-]+)")
_SECTIONS = {"thead", "tbody", "tfoot"}
#: HTML's optional end tags: the start tag, what it ends if left open, and where the search for that stops
#: (so a list in a list, or a table in a cell, is left alone). `<body>` ends an open `<head>`.
_ENDS = {
    "li": ({"li"}, {"ul", "ol", "menu", "table"}),
    "dt": ({"dt", "dd"}, {"dl", "table"}),
    "dd": ({"dt", "dd"}, {"dl", "table"}),
    "td": ({"td", "th"}, {"tr", "table"}),
    "th": ({"td", "th"}, {"tr", "table"}),
    "tr": ({"tr"}, {"table"}),
    **{section: (_SECTIONS, {"table"}) for section in _SECTIONS},
    "option": ({"option"}, {"select", "datalist", "optgroup"}),
    "optgroup": ({"optgroup"}, {"select"}),
    "body": ({"head"}, set()),
}
#: Start tags that end an open `<p>`.
_ENDS_P = _OWN | (_BLOCKS - _SECTIONS - {"td", "th", "tr", "caption", "html", "body"}) | {"menu"}
#: Not looked past for that `<p>`. A link is one: a browser carries it on into the block, and ending the
#: paragraph from inside it would leave the block outside the link and lose the address.
_P_STOPS = {"a", "button", "caption", "table", "td", "th"}
#: A stray end tag closes nothing beyond these: the list or table it is in is as far as it reaches.
_CLOSE_STOPS = {
    "p": {"button", "caption", "table", "td", "th", "ul", "ol"},
    "li": {"ul", "ol", "table"},
    "dt": {"dl", "table"},
    "dd": {"dl", "table"},
    "td": {"table"},
    "th": {"table"},
    "tr": {"table"},
    "option": {"select"},
}
#: A wider table's short rows are left short (Markdown reads them the same): padding each of thousands
#: of rows out to one very wide one turns 60 KB into 12 MB.
_PADDED = 32
#: Whitespace, controls and the marks that would end an address in `[words](address)`.
_UNSAFE_IN_ADDRESS = re.compile(r"[\s\x00-\x1f\x7f-\x9f()<>]")
#: A piece a link can go round: one line of words, or a heading, holding no link or picture already.
_LINKABLE = re.compile(r"(#{1,6} |)(?![-*>|] |\d+\. |---)([^\[\]\n]+)")


def safe_address(href: str) -> str:
    """`href` as it can be written into `[words](...)`: nothing in it can close the address early."""
    return _UNSAFE_IN_ADDRESS.sub(lambda found: "".join(f"%{byte:02X}" for byte in found[0].encode()), href)


class Node:
    """An element: `children` are nodes and strings. `holds` is true when a block is somewhere inside."""

    __slots__ = ("tag", "attrs", "children", "parent", "depth", "holds")

    def __init__(self, tag: str, attrs: dict, parent: Node | None) -> None:
        self.tag = tag
        self.attrs = attrs
        self.children: list[Node | str] = []
        self.parent = parent
        self.depth = parent.depth + 1 if parent else 0
        self.holds = False

    def add(self, tag: str, attrs: dict) -> Node:
        """A new element here, or above if it ends one left open; the one to go on reading into."""
        at = self.opening(tag)
        node = Node(tag, attrs, at)
        at.children.append(node)
        above = at if tag in _BLOCKS else None
        while above is not None and not above.holds:
            above.holds = True
            above = above.parent
        return at if tag in VOID or node.depth > _DEEPEST else node

    def opening(self, tag: str) -> Node:
        """The element a `tag` starting now belongs in."""
        at = self._outside(*_ENDS[tag]) if tag in _ENDS else self
        if tag in _ENDS_P:
            at = at._outside({"p"}, _P_STOPS)
        # A cell straight in a table has a row all the same; without one it was never written.
        if tag in {"td", "th"} and (at.tag == "table" or at.tag in _SECTIONS):
            at = at.add("tr", {})
        return at

    def close(self, tag: str) -> Node:
        """The element to go on in once `tag` closes; a tag nobody opened closes nothing."""
        return self._outside({tag}, _CLOSE_STOPS.get(tag, set()))

    def _outside(self, tags: set[str], stops: set[str]) -> Node:
        """What holds the nearest open one of `tags`, looking no further than `stops`; else this one."""
        node = self
        while node.parent is not None:
            if node.tag in tags:
                return node.parent
            if node.tag in stops:
                break
            node = node.parent
        return self


def text_of(node: Node | str) -> str:
    if isinstance(node, str):
        return node
    return "".join(text_of(child) for child in node.children)


class _Tree(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = self.cur = Node("root", {}, None)
        self.skip = 0

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        if tag == "body":
            self.skip = 0  # a `<head>` may be left open
        if tag in NOT_PROSE:
            self.skip += 1
        elif not self.skip:
            self.cur = self.cur.add(tag, {k: v or "" for k, v in attrs})

    def handle_endtag(self, tag: str) -> None:
        if tag in NOT_PROSE:
            self.skip = max(0, self.skip - 1)
        elif not self.skip:
            self.cur = self.cur.close(tag)

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.cur.children.append(data)


def tree(page: str) -> Node:
    """The page as nodes; one that breaks part way is read up to there."""
    parser = _Tree()
    try:
        parser.feed(page)
        parser.close()
    except Exception:  # noqa: BLE001  # a malformed page is still a page
        logger.debug("html tree: the page did not parse to the end; keeping what was read", exc_info=True)
    return parser.root


class Writer:
    """`link(href)` gives the address to keep, or "" to keep only the words. `image(attrs)` gives the
    Markdown of a picture, or ""."""

    def __init__(self, link: Callable[[str], str], image: Callable[[dict], str]) -> None:
        self.link = link
        self.image = image
        #: Inside a table's cell, which is one line: no list, heading or quote marks.
        self.flat = False

    def write(self, node: Node) -> str:
        """What is in `node`, as Markdown."""
        return self._joined(self._pieces(node)).strip()

    @staticmethod
    def _joined(pieces: list[str], gap: str = "\n\n") -> str:
        out: list[str] = []
        last = ""
        for piece in pieces:
            if out:
                # Tasks one under another are one list. Only the last line is looked at: a page can hold 100,000.
                near = task_line.TASK.match(piece) and task_line.TASK.match(last, last.rfind("\n") + 1)
                out.append("\n" if near else gap)
            out.append(piece)
            last = piece
        return "".join(out)

    def _pieces(self, node: Node) -> list[str]:
        pieces: list[str] = []
        loose: list[str] = []

        def flush() -> None:
            text = _tidy("".join(loose))
            if text:
                pieces.append(text)
            loose.clear()

        for child in node.children:
            if isinstance(child, str) or not (child.tag in _BLOCKS or child.holds):
                loose.append(self.inline(child))
                continue
            flush()
            if child.tag == "a":
                pieces += self._linked(child)
            elif child.tag not in _OWN:
                pieces += self._pieces(child)
            elif child.tag != "hr":
                pieces += filter(None, [self._own(child)])
            elif pieces and not self.flat:  # one that opens a note would open its `---` block
                pieces.append("---")
        flush()
        return pieces

    def _address(self, node: Node) -> str:
        href = self.link(html.unescape(node.attrs.get("href", "")).strip())
        return safe_address(href) if href else ""

    def _linked(self, node: Node) -> list[str]:
        """A link round blocks (a card). Every block is kept and the address written once: round the
        first heading or line of words, so it reads as the card's title, else after the blocks."""
        pieces = self._pieces(node)
        href = self._address(node)
        if not href or not pieces:
            return pieces
        for at, piece in enumerate(pieces):
            found = _LINKABLE.fullmatch(piece)
            if found:
                pieces[at] = f"{found[1]}[{found[2]}]({href})"
                return pieces
        return [*pieces, f"[{href}]({href})"]

    def _own(self, node: Node) -> str:
        if node.tag in _HEADINGS:
            text = _line(self.inline(node))
            return text if self.flat or not text else f"{'#' * int(node.tag[1])} {text}"
        if node.tag == "blockquote":
            return self.write(node) if self.flat else _under(self.write(node), "> ", "> ")
        if node.tag == "pre":
            return _listing(node)
        return self._table(node) if node.tag == "table" else self._list(node)

    def _list(self, node: Node) -> str:
        lines: list[str] = []
        start = node.attrs.get("start", "")
        # Nine digits is as far as Markdown numbers, and the number's width indents every line under it.
        number = int(start) if len(start) <= 9 and start.isdecimal() else 1
        for child in node.children:
            if isinstance(child, str):
                continue
            if child.tag in {"ul", "ol"}:  # a list put straight in a list, as Word and Google Docs write one
                inner = self._list(child)
                lines.append(inner if self.flat else _under(inner, "  ", "  "))
                continue
            text = self._item(child, "--en-todo:true" in _style(node))
            if not text:
                continue
            marker = f"{number}. " if node.tag == "ol" else "- "
            number += 1
            lines.append(text if self.flat or task_line.TASK.match(text) else _under(text, marker, " " * len(marker)))
        return ("; " if self.flat else "\n").join(filter(None, lines))

    def _item(self, node: Node, task: bool) -> str:
        pieces = self._pieces(node)
        if task and pieces:
            box = f"[{'x' if '--en-checked:true' in _style(node) else ' '}] "
            box = box if self.flat else f"- {box}"
            pieces[0] = pieces[0] if task_line.TASK.match(pieces[0]) else box + pieces[0]
        if self.flat:
            return "; ".join(pieces)
        if pieces and task_line.TASK.match(pieces[0]):
            pieces[1:] = [_under(piece, "  ", "  ") for piece in pieces[1:]]
        # Its own list follows on the next line; a second paragraph needs the gap.
        out = pieces[0] if pieces else ""
        for piece in pieces[1:]:
            out += ("\n" if re.match(r"\s*(?:[-*]|\d+\.) ", piece) else "\n\n") + piece
        return out

    def _table(self, node: Node) -> str:
        captions = [p for child in node.children if isinstance(child, Node) and child.tag == "caption" for p in self._pieces(child)]
        rows = _filled(node)
        across = max(map(len, rows), default=0)
        if across < 2 or _lays_out(rows):
            return self._joined(captions + [piece for row in rows for cell in row for piece in self._pieces(cell)])
        lines = []
        for row in rows:
            # The first row has to be as wide as the rule under it, or it is no table.
            short = across - len(row) if not lines or across <= _PADDED else 0
            lines.append("| " + " | ".join(self._cell(cell) for cell in row) + " |" + "  |" * short)
        table = "\n".join([lines[0], "|" + " --- |" * across, *lines[1:]])
        return self._joined([*captions, table])

    def _cell(self, cell: Node) -> str:
        self.flat = True
        text = _line(self._joined(self._pieces(cell), "\n")).replace("|", "\\|")
        self.flat = False  # no table is written inside a cell: one there makes the outer one layout
        return text

    def inline(self, node: Node | str) -> str:
        if isinstance(node, str):
            return re.sub(r"\s+", " ", node)
        tag = node.tag
        if tag == "br":
            return "\n"
        if tag == "img":
            return self.image(node.attrs)
        if tag == "input":
            box = _box(node.attrs)
            return box.replace("\n- ", " ") if self.flat else box
        if tag == "code":
            return _code(text_of(node))
        return self._marked(node, "".join(self.inline(child) for child in node.children))

    def _marked(self, node: Node, inner: str) -> str:
        """A link or a mark round what was in it."""
        tag = node.tag
        words = inner.strip()
        if tag == "a":
            href = self._address(node)
            return _around(inner, "[", f"]({href})") if href and words else inner or href
        if tag in _MARKS and words and "\n" not in words and not (tag == "b" and _NOT_BOLD.search(node.attrs.get("style", ""))):
            return _around(inner, *_MARKS[tag])
        return inner


def _around(inner: str, before: str, after: str) -> str:
    """`inner` in its mark, the space at its ends kept outside: `** a**` is not bold."""
    words = inner.strip()
    at = inner.index(words)
    return f"{inner[:at]}{before}{words}{after}{inner[at + len(words):]}"


def _box(attrs: dict) -> str:
    """A checkbox starts a task on a line of its own; any other field is nothing to read."""
    return f"\n- [{'x' if 'checked' in attrs else ' '}] " if attrs.get("type", "").lower() == "checkbox" else ""


def _code(text: str) -> str:
    words = " ".join(text.split())
    if not words:
        return ""
    return f"`` {words} ``" if "`" in words else f"`{words}`"


def _tidy(text: str) -> str:
    """Loose text as a piece: one space between words, none at the ends of a line."""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(line + " " if line in {"- [ ]", "- [x]"} else line for line in lines)).strip("\n")


def _line(text: str) -> str:
    return " ".join(text.split())


def _under(text: str, first: str, rest: str) -> str:
    """`text` with `first` before its first line and `rest` before the others."""
    if not text:
        return ""
    return first + "\n".join([(rest + line).rstrip() if n else line for n, line in enumerate(text.split("\n"))])


def _style(node: Node) -> str:
    return node.attrs.get("style", "").replace(" ", "")


def _listing(node: Node) -> str:
    code = _listed(node).strip("\n")
    if not code.strip():
        return ""
    inside = [child.attrs.get("class", "") for child in node.children if isinstance(child, Node)]
    language = _LANGUAGE.search(" ".join([node.attrs.get("class", ""), *inside]))
    fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", code)), default=0))
    return f"{fence}{language.group(1) if language else ''}\n{code}\n{fence}"


def _listed(node: Node | str) -> str:
    if isinstance(node, str):
        return node
    if node.tag == "br":
        return "\n"
    text = "".join(_listed(child) for child in node.children)
    return f"{text}\n" if node.tag in {"div", "p", "li"} and not text.endswith("\n") else text


def _filled(table: Node) -> list[list[Node]]:
    """The cells of each row that says anything."""
    rows = [[c for c in row.children if isinstance(c, Node) and c.tag in {"td", "th"}] for row in _rows(table)]
    return [row for row in rows if any(text_of(cell).strip() for cell in row)]


def _rows(node: Node):  # noqa: ANN202
    """A table's own rows, not those of a table inside it."""
    for child in node.children:
        if isinstance(child, Node) and child.tag == "tr":
            yield child
        elif isinstance(child, Node) and child.tag != "table":
            yield from _rows(child)


def _lays_out(rows: list[list[Node]]) -> bool:
    """A page's layout and not data: a table or a listing in a cell, or a single row (a side column
    beside the text) with a list, heading or quote in it."""
    blocks = _OWN - {"hr"} if len(rows) == 1 else {"table", "pre"}
    return any(_has(cell, blocks) for row in rows for cell in row)


def _has(node: Node, tags: set[str]) -> bool:
    return node.holds and any(isinstance(child, Node) and (child.tag in tags or _has(child, tags)) for child in node.children)
