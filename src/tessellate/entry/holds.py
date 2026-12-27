"""What a note holds besides words (L-ui-modernisation-8504): "A sketch", "2 pictures, 1 file", "A table".

A small preview reads a note's words, so a note that is only a sketch or a recording read as empty. One sentence,
made here from the whole text and sent as `holds`, so no list fetches anything per row to say it."""

from __future__ import annotations

import re

from tessellate.core.picture_kinds import PICTURES

#: What the sketch pad names the picture it uploads (`sketch-host.js`, `parts.pictureForm`): the one mark a sketch carries.
_SKETCH_NAME = re.compile(r"sketch-\d{4}(?:-\d\d){5}\.png")
_FENCE = re.compile(r"^[ \t]*(```|~~~)([^\n]*)\n.*?(?:^[ \t]*\1[^\n]*$|\Z)", re.M | re.S)
_CODE = re.compile(r"`[^`\n]*`")
_IMAGE = re.compile(r"!\[[^\]\n]{0,300}\]\(([^)\s\n]{1,1500})(?:[ \t][^)\n]{0,300})?\)")
_EMBED = re.compile(r"!\[\[([^\]\n]{1,300})\]\]")
_BOARD = re.compile(r"(board|whiteboard|map|mindmap)\s*:\s*\d{1,9}\s*(?:\|[^|]*)?", re.I)
#: A table's divider row: dashes in cells, with at least one bar.
_RULE = re.compile(r"(?=[^\n]*\|)[ \t]*\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*")

_SOUNDS = (".webm", ".ogg", ".oga", ".m4a", ".mp3", ".wav", ".flac", ".aac", ".opus")

_PICTURE_ENDINGS = tuple(PICTURES)

#: In the order they are said. The first of a pair is one of it; "A" for the things a note usually holds one of.
_WORDS = (
    ("sketch", "A sketch", "sketches"),
    ("picture", "1 picture", "pictures"),
    ("recording", "1 recording", "recordings"),
    ("file", "1 file", "files"),
    ("table", "A table", "tables"),
    ("diagram", "A diagram", "diagrams"),
    ("board", "A board", "boards"),
    ("map", "A mind map", "mind maps"),
    ("embed", "1 embed", "embeds"),
)


def is_sketch_name(name: str) -> bool:
    return bool(_SKETCH_NAME.fullmatch(name or ""))


def _media_name(url: str) -> str:
    return url.partition("/media/")[2].split("?")[0] if url.startswith("/media/") else ""


def media_files(content: str) -> set[str]:
    """The uploads a note's text shows, by stored name, for asking once which of them are sketches."""
    if "/media/" not in content:
        return set()
    return {name for url in _IMAGE.findall(content) if (name := _media_name(url))}


def _kind_of(name: str) -> str | None:
    lower = name.lower()
    if lower.endswith(_PICTURE_ENDINGS):
        return "picture"
    if lower.endswith(_SOUNDS):
        return "recording"
    return "file" if re.search(r"\.[a-z0-9]{1,8}$", lower) else None


def _tables(text: str) -> int:
    lines = text.split("\n")
    return sum(1 for above, line in zip(lines, lines[1:]) if "|" in above and "-" in line and _RULE.fullmatch(line))


def _count_attachments(attachments: list, counts: dict) -> set[str]:
    """Counts the attached files and returns what `![[ ]]` may call them."""
    attached: set[str] = set()
    for item in attachments:
        mime = item.mime or ""
        counts["picture" if mime.startswith("image/") else "recording" if mime.startswith("audio/") else "file"] += 1
        name = (item.filename or "").strip().lower()
        attached.update((name, name.rpartition(".")[0]))
    return attached - {""}


def _count_shown(text: str, attached: set[str], sketches, counts: dict) -> None:  # noqa: ANN001
    """Counts the pictures and embeds the text writes."""
    for url in dict.fromkeys(_IMAGE.findall(text)):
        counts["sketch" if _media_name(url) in sketches else _kind_of(url.split("?")[0]) or "picture"] += 1
    for said in dict.fromkeys(_EMBED.findall(text)):
        board = _BOARD.fullmatch(said.strip())
        name = said.split("|")[0].split("#")[0].strip()
        if board:
            counts["board" if board[1].lower().endswith("board") else "map"] += 1
        #: An embed of a file attached to this note is that file, counted once.
        elif name.lower() not in attached:
            counts[_kind_of(name) or "embed"] += 1


def _outside_code(text: str, counts: dict) -> str:
    """`text` without its code, a mermaid fence counted as the diagram it draws."""
    for _, language in _FENCE.findall(text):
        counts["diagram"] += language.strip().lower() == "mermaid"
    return _CODE.sub("", _FENCE.sub("", text))


def holds(content: str, attachments: list, sketches: frozenset[str] | set[str] = frozenset()) -> str:
    """`content` is the whole note, readable; `attachments` rows with a `filename` and a `mime`; `sketches` the
    stored names among its uploads that the sketch pad made. "" when it holds words only, or nothing."""
    #: Each reader below runs only on a note that carries its mark: most rows of a list carry none, and return here.
    text = content or ""
    pictured, barred, fenced = "![" in text, "|" in text, "`" in text or "~~~" in text
    if not (attachments or pictured or barred or fenced):
        return ""
    counts = dict.fromkeys((key for key, _, _ in _WORDS), 0)
    if text.startswith("---\n"):
        head, found, rest = text[4:].partition("\n---")
        text = rest if found else text
    text = _outside_code(text, counts) if fenced else text
    attached = _count_attachments(attachments, counts)
    if pictured:
        _count_shown(text, attached, sketches, counts)
    counts["table"] = _tables(text) if barred else 0
    return _sentence(counts)


def of_document(document, preview: str, sketches: frozenset[str] | set[str] = frozenset()) -> dict:  # noqa: ANN001
    """What to merge over a document's row whose `preview` says nothing past its title: what it holds, as `holds`
    and as the preview, so every list that draws a preview says it. Nothing for a private one. A document has no
    attached files."""
    if document.is_private or re.search(r"\w", preview.replace(document.title or "", "", 1)):
        return {}
    said = holds(document.content or "", [], sketches)
    return {"holds": said, "preview": said} if said else {}


def _sentence(counts: dict) -> str:
    said = [one if counts[key] == 1 else f"{counts[key]} {many}" for key, one, many in _WORDS if counts[key]]
    #: One sentence: only its first word keeps its capital.
    return ", ".join([*said[:1], *(part[0].lower() + part[1:] for part in said[1:])])
