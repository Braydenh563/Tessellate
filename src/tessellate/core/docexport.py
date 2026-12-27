"""Turning a document's markdown into something to hand somebody else.

DOCUMENTS_PLAN Phase 5 item 1 and Phase 7. Two jobs live here:

* **Comments as footnotes.** A document's remarks are `==words== %%about
  them%%` in its own text (the model, and the reasons for that syntax, are in
  `frontend/js/documents.js` between `DOC-COMMENT-BEGIN` and `DOC-COMMENT-END`).
  Read view hides them; an export turns each one into a footnote, so a file
  handed to somebody carries the remarks rather than dropping them.
* **The markdown bundle**, a document with its images beside it (Phase 7).
  Word files are written in the browser (`frontend/js/documents-word.js`),
  which retired the python-docx extra (Brief 42).

**The comment conversion exists twice**, here and in documents.js, because the
browser renders Read view and the server writes the downloads and neither can
call the other. `tests/test_doc_comments.py` runs both over one fixture and
fails if their output differs by a byte, which is the only thing that keeps two
implementations of one rule honest.
"""

from __future__ import annotations

import hashlib
import json
import io
import re
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from tessellate.core import citations, docrefs, first_line, sealed_files
from tessellate.core.note_marks import HEADING_MARK

#: Where a `%%…%%` is not a comment: inside a fence or inline code it is an
#: example of the syntax, and in frontmatter it is a property's value. Same
#: three as `DOC_COMMENT_SKIP` in documents.js.
_SKIP = [
    re.compile(r"(^|\n)[ \t]*(```|~~~)[^\n]*\n[\s\S]*?(\n[ \t]*\2[^\n]*|$)"),
    re.compile(r"`[^`\n]+`"),
    re.compile(r"^---\n[\s\S]*?\n---"),
]

_COMMENT = re.compile(r"%%([^\n]*?)%%")
_TARGET = re.compile(r"==([^=\n]{1,400})==$")


@dataclass(frozen=True)
class Comment:
    """One remark, with the spans the editor's own model hands back."""

    start: int
    end: int
    body: str
    target: str
    target_start: int


def _skip_mask(text: str) -> bytearray:
    mask = bytearray(len(text))
    for pattern in _SKIP:
        for match in pattern.finditer(text):
            if match.start() == match.end():
                continue
            mask[match.start() : match.end()] = b"\x01" * (match.end() - match.start())
    return mask


def parse_comments(text: str, marks: bool = False) -> list[Comment]:
    """Every remark in the document, in document order. An index mark is not a remark unless `marks`."""
    body = text or ""
    if not body:
        return []
    mask = _skip_mask(body)
    out: list[Comment] = []
    for match in _COMMENT.finditer(body):
        start, end = match.start(), match.end()
        if mask[start]:
            continue
        note = match.group(1).strip()
        #: `%%%%` is a typo, not an empty remark.
        if not note or (not marks and match.group(1).startswith("index:")):
            continue
        head = re.sub(r"[ \t]$", "", body[:start])
        gap = start - len(head)
        target = _TARGET.search(head)
        #: At most one space between the words and the remark about them, the
        #: same rule the editor's model states.
        anchored = target is not None and gap <= 1
        out.append(
            Comment(
                start=start,
                end=end,
                body=note,
                target=target.group(1) if anchored else "",
                target_start=(start - len(target.group(0)) - gap) if anchored else start,
            )
        )
    return out


def without_comments(text: str) -> str:
    """The words as a reader has them: a remark is not part of a card's
    preview, which showed "water butt %%Check it still holds water%%"."""
    if "%%" not in text:
        return text
    for remark in reversed(parse_comments(text, marks=True)):
        text = text[: remark.target_start] + remark.target + text[remark.end :]
    return text


def heading_of(content: str) -> str | None:
    """The words of the heading `content` opens on, or None."""
    opening = first_line.of(content)
    # String steps, not a regex: `(.*?)\s*#*\s*` over a line of spaces is
    # polynomial backtracking on user text (CodeQL, PR 204).
    return opening[1:].strip().rstrip("#").strip() if opening.startswith("#") and opening[1:2].isspace() else None


def title_prefix(content: str, title: str) -> str:
    """The heading an export puts above `content`: "" when its first line is already the title
    as an H1 (the editor's habit), so there is never a second one."""
    heading = heading_of(content)
    if heading is not None and heading.casefold() == title.strip().casefold():
        return ""
    return f"# {title}\n\n"


def with_title(content: str, title: str) -> str:
    """`content` under its title, as a download carries it."""
    prefix = title_prefix(content, title)
    return prefix + content if prefix else content.lstrip("\n")


def written_out(content: str | None) -> str:
    """Comments as footnotes, then references and citations as words. References first: an index mark is not a comment."""
    return citations.for_export(comments_to_footnotes(docrefs.written(content or "")))


def bundle_markdown(source: str, title: str) -> str:
    """The Markdown a bundle carries for a document (before its picture links move): what its import compares with."""
    converted = written_out(source)
    return title_prefix(converted, title) + converted


def markdown_download(content: str | None, title: str) -> str:
    """A markdown document as it leaves the app: titled, comments as footnotes, citations in its own style.

    A comment leaves as a footnote (DOCUMENTS_PLAN Phase 5 item 1): the remarks
    in `==words== %%about them%%` are part of the work, and a download that
    dropped them would be the one copy of this document that silently says less
    than the editor does. Markdown only, for the same reason the `# Title`
    preamble is markdown only: `%%` is not a comment in python, so in a code
    file it is text somebody typed.
    """
    return with_title(written_out(content), title)


def comments_to_footnotes(text: str, prefix: str = "c") -> str:
    """The document with its remarks as footnotes: what an export carries."""
    body = text or ""
    if not body:
        return ""
    comments = parse_comments(body)
    if not comments:
        return body
    out = body
    notes: list[str] = []
    for index in range(len(comments) - 1, -1, -1):
        comment = comments[index]
        label = f"{prefix}{index + 1}"
        notes.insert(0, f"[^{label}]: {comment.body}")
        #: The reference replaces the remark and nothing else, so the marker
        #: sits against the words it is about.
        out = f"{out[: comment.start]}[^{label}]{out[comment.end :]}"
    tail = "" if out.endswith("\n") else "\n"
    return f"{out}{tail}\n" + "\n".join(notes) + "\n"


_FENCE = re.compile(r"\s{0,3}(`{3,}(?=[^`]*$)|~{3,})")
_QUOTE = re.compile(r"^(\s{0,3}>)+\s?")
_PICTURE = re.compile(r"!\[([^\]\n]{0,200})\]\([^)\n]{0,500}\)")
_LINK = re.compile(r"\[([^\]\n]{0,200})\]\(([^)\n]{0,500})\)")
_WIKI = re.compile(r"\[\[([^\]\n|]{0,200})(?:\|([^\]\n]{0,200}))?\]\]")
_HIGHLIGHT_COLOUR = re.compile(r"(?<![\w=])==(?:yellow|green|blue|pink|purple|orange|red|grey)\|")
#: A pair is a mark only with words hard against it on the inside, so `x == 1 and y == 2`
#: keeps both; `__` and `==` inside a word (`a__b__c`, `a==b`) are not marks either.
_STRONG = (
    re.compile(r"(\*\*|~~)(?!\s|\1)([^\n]{1,400}?)(?<!\s)\1"),
    re.compile(r"(?<![\w=_])(__|==)(?!\s|\1)([^\n]{1,400}?)(?<!\s)\1(?![\w=_])"),
)
_EMPHASIS = re.compile(r"(?<![\w*_])([*_])(?!\s)([^*_\n]{1,300})(?<!\s)\1(?![\w*_])")
#: A note's mark in the line, or the start of the note itself.
_NOTE = re.compile(r"^\[\^([^\]\s]{1,40})\](:)[ \t]*|\[\^([^\]\s]{1,40})\]")
#: What no other mark applies to: a code span (any run of backticks) and an escaped character.
_LITERAL = re.compile(r"(?<!`)(`{1,3})(?!`)([^\n]{1,300}?)(?<!`)\1(?!`)|\\([\\`*_{}\[\]()#+\-.!|>~=])")


def _plain_line(line: str, number: Callable[[re.Match[str]], str]) -> str:
    """One line outside a fence, without its marks. Literals are set aside first and put back."""
    kept: list[str] = []

    def lift(found: re.Match[str]) -> str:
        kept.append(found.group(3) or found.group(2))
        return f"\x00{len(kept) - 1}\x00"

    line = _LITERAL.sub(lift, line.replace("\x00", ""))
    line = _NOTE.sub(number, line)
    line = HEADING_MARK.sub("", line)
    line = _QUOTE.sub("", line)
    line = _PICTURE.sub(r"\1", line)
    line = _LINK.sub(lambda m: f"{m.group(1)} ({m.group(2)})" if m.group(2) != m.group(1) else m.group(1), line)
    line = _WIKI.sub(lambda m: m.group(2) or m.group(1), line)
    line = _HIGHLIGHT_COLOUR.sub("==", line)
    for strong in _STRONG:
        line = strong.sub(r"\2", line)
    line = _EMPHASIS.sub(r"\2", line)
    return re.sub("\x00(\\d+)\x00", lambda m: kept[int(m.group(1))], line)


def to_plain_text(markdown: str) -> str:
    """The words of a markdown document without its marks (L-documents-316).

    Headings lose their `#`, emphasis its stars, a link reads `text (address)`, a picture is its
    caption, a `[[wikilink]]` its name and a quote its `>`. Code, fenced or inline, stays as typed,
    and so does a `>`, `#`, `*` or `==` that is not a mark. Every pattern is bounded, so a long run
    of marks in a document cannot make the export slow.
    """
    out: list[str] = []
    fence = ""
    numbers: dict[str, int] = {}
    defined = {found.group(1) for found in re.finditer(r"^\[\^([^\]\s]{1,40})\]:", markdown or "", re.M)}

    def number(found: re.Match[str]) -> str:
        """A note's mark and the note itself by one number, in the order they are met: `[^smith]: ` is `[1] `."""
        if (found.group(1) or found.group(3)) not in defined:
            return found.group(0)
        return f"[{numbers.setdefault(found.group(1) or found.group(3), len(numbers) + 1)}]" + (" " if found.group(2) else "")

    for line in (markdown or "").split("\n"):
        found = _FENCE.match(line)
        if found and not fence:
            fence = found.group(1)
        elif found and found.group(1).startswith(fence) and not line[found.end():].strip():
            fence = ""
        else:
            out.append(line if fence else _plain_line(line, number))
    return "\n".join(out)


#: Where an image goes inside the bundle. A folder rather than the root so the
#: markdown file is the first thing a person sees when they open the zip, and
#: a name that says what is in it without being clever about it.
ASSET_DIR = "assets"
#: The document as written, carried when the Markdown had to say it differently (footnotes).
BUNDLE_SOURCE = f"{ASSET_DIR}/.document.md"

#: The address may be followed by a quoted caption, which stays.
_IMAGE_LINK = re.compile(r"(!?\[[^\]]*\]\()(/media/([A-Za-z0-9._-]+))((?:[ \t]+(?:\"[^\"\n]*\"|'[^'\n]*'))?\))")


def rewrite_media_links(text: str, names: set[str]) -> str:
    """`/media/x.png` becomes `assets/x.png`, for the files that travel.

    Only for the names actually put in the bundle: a link to a file that is no
    longer on disk keeps its original address rather than pointing at a folder
    entry that does not exist, which is the difference between a bundle with a
    missing picture and one with a broken relative link in it.
    """
    if not text:
        return ""

    def swap(match: re.Match[str]) -> str:
        name = match.group(3)
        if name not in names:
            return match.group(0)
        return f"{match.group(1)}{ASSET_DIR}/{name}{match.group(4)}"

    return _IMAGE_LINK.sub(swap, text)


def bundle(title: str, text: str, media_dir: Path, names: set[str], shown: str | None = None) -> tuple[bytes, list[str]]:
    """The document and its pictures as one zip, and what went into it.

    Phase 7's "markdown with assets". The markdown a person gets out of this is
    the same markdown `export.md` gives them (title as an H1, comments as
    footnotes), with one difference: every image link that resolves to a file
    in this notebook now points at `assets/` beside it, so the bundle opens in
    any markdown reader with its pictures showing and nothing else installed.

    A name that is not on disk is skipped and its link left alone rather than
    rewritten to nothing: a bundle that lies about what is in it is worse than
    one that is honestly short of a picture. The caller decides which names are
    even candidates (the document's own `/media/` references, through
    `media_gc.referenced_names`, which is the same parse the collector uses to
    decide what is not an orphan).

    `shown` is the text with an added citation style's wording put in (`citations.worded`); the document as written
    still travels beside it.

    Returns the zip's bytes and the asset names it carries, in the order they
    were written, so a route or a test can say what travelled.
    """
    root = Path(media_dir)
    carried: list[str] = []
    files: list[tuple[str, bytes]] = []
    for name in sorted(names):
        #: `resolve()` and the containment check together: the names come out
        #: of a document's own text, which is user input, and `..` in one of
        #: them must not reach a file outside the media folder. The name regex
        #: already refuses a slash; this is the belt to that braces.
        path = (root / name).resolve()
        try:
            inside = path.is_relative_to(root.resolve())
        except (OSError, ValueError):
            continue
        if not inside or not path.is_file():
            continue
        try:
            files.append((name, sealed_files.read(path)))
        except (OSError, sealed_files.SealedError):
            continue
        carried.append(name)
    source = text or ""
    converted = written_out(source if shown is None else shown)
    prefix = title_prefix(converted, title)
    body = prefix + rewrite_media_links(converted, set(carried))
    #: What the import reads to take off only what was added here (`document_bundle`).
    said = {"title": title, "added": len(prefix), "sha": hashlib.sha256(body.encode("utf-8")).hexdigest()}
    buffer = io.BytesIO()
    #: Deflate, and one archive written in memory: a document with its images
    #: is a handful of megabytes at the outside, and streaming a zip to disk
    #: first would need a temporary file whose cleanup is one more thing to get
    #: wrong on a crash.
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.comment = json.dumps(said).encode("utf-8")
        archive.writestr(f"{_stem(title)}.md", body)
        #: The document as written, whenever the Markdown alone cannot say it: footnotes, a heading of its own that is
        #: the title, leading blank lines. A re-zipped export loses the comment above, and this is what is left.
        if converted != source or not prefix or source.startswith("\n"):
            archive.writestr(BUNDLE_SOURCE, rewrite_media_links(source, set(carried)))
        for name, data in files:
            archive.writestr(f"{ASSET_DIR}/{name}", data)
    return buffer.getvalue(), carried


def _stem(title: str) -> str:
    """The markdown file's own name inside the zip. Same shape as the route's
    `_safe_filename`, and here rather than imported from it because a core
    module must not depend on the API layer."""
    cleaned = re.sub(r"[^\w\s-]", "", title or "").strip() or "document"
    return re.sub(r"[\s_]+", "-", cleaned)[:60]
