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
_TASK = re.compile(r"- \[[ x]\] ")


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
        """A new element in this one; the one to go on reading into."""
        node = Node(tag, attrs, self)
        self.children.append(node)
        above = self if tag in _BLOCKS else None
        while above is not None and not above.holds:
            above.holds = True
            above = above.parent
        return self if tag in VOID or node.depth > _DEEPEST else node

    def close(self, tag: str) -> Node:
        """The element to go on in once `tag` closes; a tag nobody opened closes nothing."""
        node: Node | None = self
        while node is not None and node.tag != tag:
            node = node.parent
        return node.parent if node is not None and node.parent is not None else self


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

    def write(self, node: Node) -> str:
        """What is in `node`, as Markdown."""
        return self._joined(self._pieces(node)).strip()

    @staticmethod
    def _joined(pieces: list[str], gap: str = "\n\n") -> str:
        out = ""
        for piece in pieces:
            # Tasks one under another are one list.
            near = _TASK.match(piece) and _TASK.match(out.rsplit("\n", 1)[-1])
            out += (("\n" if near else gap) if out else "") + piece
        return out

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
            if child.tag not in _OWN:
                pieces += self._pieces(child)
            elif child.tag != "hr":
                pieces += filter(None, [self._own(child)])
            elif pieces:  # one that opens a note would open its `---` block
                pieces.append("---")
        flush()
        return pieces

    def _own(self, node: Node) -> str:
        if node.tag in _HEADINGS:
            text = _line(self.inline(node))
            return f"{'#' * int(node.tag[1])} {text}" if text else ""
        if node.tag == "blockquote":
            return _under(self.write(node), "> ", "> ")
        if node.tag == "pre":
            return _listing(node)
        return self._table(node) if node.tag == "table" else self._list(node)

    def _list(self, node: Node) -> str:
        lines: list[str] = []
        number = int(node.attrs["start"]) if node.attrs.get("start", "").isdecimal() else 1
        for child in node.children:
            if isinstance(child, str):
                continue
            if child.tag in {"ul", "ol"}:  # a list put straight in a list, as Word and Google Docs write one
                lines.append(_under(self._list(child), "  ", "  "))
                continue
            text = self._item(child, "--en-todo:true" in _style(node))
            if not text:
                continue
            marker = f"{number}. " if node.tag == "ol" else "- "
            number += 1
            lines.append(text if _TASK.match(text) else _under(text, marker, " " * len(marker)))
        return "\n".join(lines)

    def _item(self, node: Node, task: bool) -> str:
        pieces = self._pieces(node)
        if task and pieces:
            box = f"- [{'x' if '--en-checked:true' in _style(node) else ' '}] "
            pieces[0] = pieces[0] if _TASK.match(pieces[0]) else box + pieces[0]
        if pieces and _TASK.match(pieces[0]):
            pieces[1:] = [_under(piece, "  ", "  ") for piece in pieces[1:]]
        # Its own list follows on the next line; a second paragraph needs the gap.
        out = pieces[0] if pieces else ""
        for piece in pieces[1:]:
            out += ("\n" if re.match(r"\s*(?:[-*]|\d+\.) ", piece) else "\n\n") + piece
        return out

    def _table(self, node: Node) -> str:
        rows = _filled(node)
        across = max(map(len, rows), default=0)
        # One column, or a cell with a table or a listing in it, is a page's layout and not data.
        if across < 2 or any(_lays_out(cell) for row in rows for cell in row):
            return self._joined([piece for row in rows for cell in row for piece in self._pieces(cell)])
        lines = ["| " + " | ".join(self._cell(cell) for cell in row) + " |" + "  |" * (across - len(row)) for row in rows]
        return "\n".join([lines[0], "|" + " --- |" * across, *lines[1:]])

    def _cell(self, cell: Node) -> str:
        return _line(self._joined(self._pieces(cell), "\n")).replace("|", "\\|")

    def inline(self, node: Node | str) -> str:
        if isinstance(node, str):
            return re.sub(r"\s+", " ", node)
        tag = node.tag
        if tag == "br":
            return "\n"
        if tag == "img":
            return self.image(node.attrs)
        if tag == "input":
            return _box(node.attrs)
        if tag == "code":
            return _code(text_of(node))
        return self._marked(node, "".join(self.inline(child) for child in node.children))

    def _marked(self, node: Node, inner: str) -> str:
        """A link or a mark round what was in it."""
        tag = node.tag
        words = inner.strip()
        if tag == "a":
            href = self.link(html.unescape(node.attrs.get("href", "")).strip())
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


def _lays_out(cell: Node) -> bool:
    return cell.holds and any(
        isinstance(child, Node) and (child.tag in _OWN - {"hr"} or _lays_out(child)) for child in cell.children
    )
