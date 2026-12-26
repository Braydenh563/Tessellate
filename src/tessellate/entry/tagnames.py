"""The one rule for what a list of tags may hold.

Its own module, with no imports from the app, because two layers need the
same rule and neither may import the other: `entry/schemas.py` (every HTTP
write of tags) and `entry/manager.py` (every in-process write: the AI tools,
the librarian, imports, renames). A rule kept in two copies is how this bug
happened in the first place: the schema already dropped blanks while the
manager and the tag rename did not, so a blank tag still reached four notes
through `POST /tags/rename`.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable

from tessellate.core import task_line
from tessellate.entry.cleantext import is_blank, strip_invisible

#: A tag is a label. 50,000 characters was once accepted as one, which is a
#: chip 50,000 characters wide in every list the note appears in. 60 is twice
#: what `librarian.py` already allows itself when it suggests one.
MAX_TAG_LENGTH = 60


#: A comma ends a tag, ASCII or full-width: "work, home" typed into one box
#: is two tags, never one tag with a comma in it (audit 1029 N6).
_COMMA = re.compile(r"[,\uff0c]")


def normalise_tags(tags: Iterable[object] | None, *, split: bool = True) -> list[str]:
    """Trimmed, clipped, blank-free, and each tag once regardless of case.

    A comma splits one entry into several, so "work, home" is two tags;
    `split=False` is for matching tags already stored (a removal, an old name
    in a rename), where a legacy tag that holds a comma must still be found.

    The first spelling wins: a note tagged "Idea" that is then sent "idea" as
    well keeps "Idea", because that is the spelling the person chose first
    and the one already on screen. Folding by `casefold` rather than `lower`
    so "Straße" and "STRASSE" are the same label, as a reader would take
    them. Stored as sent, ['Idea', 'idea', 'IDEA'] was three chips and three
    rows in the tag list for one idea (measured 2026-10-03).

    Clipped rather than refused: a save that fails because one tag was long
    throws away the note, which is a worse answer than a shortened tag.
    """
    out: list[str] = []
    seen: set[str] = set()
    for raw in tags or ():
        if raw is None:
            continue
        for piece in _COMMA.split(str(raw)) if split else (str(raw),):
            #: "#biology" is the tag "biology": the mark is how a tag is drawn and
            #: written, not part of its name (it was stored as "##biology").
            tag = strip_invisible(piece).strip().lstrip("#").strip()[:MAX_TAG_LENGTH].strip()
            key = tag.casefold()
            if is_blank(tag) or key in seen:
                continue
            seen.add(key)
            out.append(tag)
    return out


#: `#word` written in a note's own text (INBOX 434: "tag with #", the way
#: Bear, Obsidian and Drafts all read a note). A tag starts with a letter, so
#: `#42` (an issue number) and `# Heading` (a space after the mark) are not
#: tags; the mark must follow the start of a line, a space or an opening
#: bracket, so a URL's `page#section`, an HTML entity's `&#39;` and the
#: second `#` of `##` are not either. Letters, digits, `_`, `-` and `/` after
#: that, so `#project/garden` nests the way the tag list already draws it.
_INLINE_TAG = re.compile(r"(?:(?<=^)|(?<=[\s\[]))#([^\W\d_][\w/-]*)", re.MULTILINE)
#: Code is quoted text, never the writer's labels: a fenced block's
#: `#include` or a `#define` in backticks must not become a tag.
_FENCED = re.compile(r"^(`{3,}|~{3,})[^\n]*\n.*?^\1[ \t]*$", re.MULTILINE | re.DOTALL)
_CODE_SPAN = re.compile(r"`[^`\n]*`")
#: A colour (`#3b82f6`, `#ff0000`) is a value, not a label. Only hex with a
#: digit in it: `#cafe` and `#bed` are words a person may well tag with.
_HEX_COLOUR = re.compile(r"^(?=[0-9a-fA-F]*\d)(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


#: `#someday` on a tick box parks that one task (`entry/task_lines.py`). As the note's own tag it parks every task in it.
_PARKED_BOX = re.compile(rf"^([ \t]*{task_line.BULLET}[ \t]+\[{task_line.EITHER}\][^\n]*?)(?<=\s)#someday\b", re.MULTILINE | re.IGNORECASE)


def inline_tags(text: str | None) -> list[str]:
    """The `#tags` written in `text`, in the order they appear, each once.

    The marks stay in the text (as in Bear): the note reads as it was
    written, and the tag list is where the label is kept and searched."""
    return _written(_PARKED_BOX.sub(r"\1", text)) if text else []


def _written(text: str) -> list[str]:
    body = _CODE_SPAN.sub(" ", _FENCED.sub(" ", text))
    found = []
    for match in _INLINE_TAG.finditer(body):
        tag = match.group(1).rstrip("-/")
        if tag and not _HEX_COLOUR.match(tag):
            found.append(tag)
    return normalise_tags(found)


def follow_words(tags: Iterable[object], before: str | None, after: str | None) -> list[str]:
    """`tags` as an edit from `before` to `after` leaves them (L-general-4616): a `#tag` newly written is put on, one
    whose words went is taken off. One already in the text is left as the person has it, so a chip taken off by hand
    stays off, and a half-typed `#swi` that was saved goes when `#swimming` replaces it."""
    now = inline_tags(after)
    #: Every mark counts as having been there, a parked task's too: a note tagged by one before `_PARKED_BOX` loses the
    #: tag when its last parked task comes back.
    had, has = ({t.casefold() for t in _written(text or "")} for text in (before, after))
    return retagged([str(t) for t in tags], [t for t in now if t.casefold() not in had], had - has)


def follow_edit(tags: list[str] | None, held: list[str], before: str | None, after: str | None) -> list[str] | None:
    """The tags an edit is saved with: `follow_words` over what it sent, or over what the note holds when it sent none
    (then None when nothing moves, so the edit is not one of tags)."""
    followed = follow_words(held if tags is None else tags, before, after)
    return None if tags is None and followed == held else followed


def retagged(tags: list[str], add: Iterable[object], remove_folded: set[str]) -> list[str]:
    """`tags` less the removed ones (already case-folded), plus the added ones not there yet (compared case-folded)."""
    kept = [t for t in tags if t.casefold() not in remove_folded]
    for tag in add:
        if str(tag).casefold() not in {t.casefold() for t in kept}:
            kept.append(str(tag))
    return kept


def renamed(tags: list[str], olds: Iterable[str], new: str) -> list[str]:
    """`tags` once `olds` are renamed or merged to `new`: a nested one keeps its place under its parent (`uni/bio`
    under `uni` becomes `school/bio`), and what changed goes last, in the order it was. One already at or under `new`
    stays, so `uni` can become `uni/2024` twice. Letter for letter, as a tag's name is everywhere it is written."""
    longest = sorted(olds, key=len, reverse=True)

    def carried(tag: str) -> str:
        if tag == new or tag.startswith(f"{new}/"):
            return tag
        old = next((o for o in longest if tag == o or tag.startswith(f"{o}/")), None)
        return tag if old is None else new + tag[len(old):]

    pairs = [(tag, carried(tag)) for tag in tags]
    return [now for was, now in pairs if was == now] + [now for was, now in pairs if was != now]


def families(lists: Iterable[Iterable[str]]) -> dict[str, int]:
    """Every tag that has others nested under it, and how many of the things in `lists` carry it or one of them."""
    totals: Counter[str] = Counter()
    parents: set[str] = set()
    for tags in lists:
        held: set[str] = set()
        for tag in tags:
            parts = tag.split("/")
            above = {"/".join(parts[:n]) for n in range(1, len(parts)) if all(parts[:n])}
            parents |= above
            held |= {tag, *above}
        totals.update(held)
    return {name: totals[name] for name in parents}


def without_tags(line: str) -> str:
    """A line's words with its hashtags put away, for a title made from it: the tags it starts or ends with go, and
    one inside the sentence keeps its word. Nothing but tags stays as their words."""
    words = line.split()
    tags = [word.startswith("#") and bool(inline_tags(word)) for word in words]
    if not any(tags):
        return line
    plain = [i for i, tag in enumerate(tags) if not tag] or [0, len(words) - 1]
    return " ".join(word[1:] if tag else word for word, tag in list(zip(words, tags, strict=True))[plain[0] : plain[-1] + 1])
