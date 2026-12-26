"""The notes offered under an answer as "Elsewhere in your notebook" (L-chat-494, L-chat-8506).

They are linked to the notes the answer cited, and each says why it is worth opening. A link earns its place only with
a line that says something (`entry/link_worth.py` holds the rule); nothing earns one, nothing is shown. Best first:

1. it contradicts or replaces a cited note;
2. the reason written on the link, when it names what either note is about;
3. one that does not ("The third workstream"), after the cited note's name;
4. another kind of link a person chose ("Continues");
5. a sentence, in either note, that names the other;
6. what it says of a person, or of a thing the reason calls shared, that few notes name.

A date list or a count list carries none: it answered "which notes" already, and a linked note outside the window
reads as a wrong row.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

from sqlalchemy.orm import Session

from tessellate.ai import note_rank
from tessellate.entry import link_worth
from tessellate.repo import entities as entities_repo
from tessellate.repo import relation_types, visible_notes
from tessellate.repo import relations as relations_repo

#: The shapes that answer "which notes" by date or by number (L-chat-494).
LIST_SHAPES = frozenset({"recall", "count", "digest:count", "digest:recall", "digest:recent"})
#: How many are worth a look at once.
MOST = 3
#: A hub's newest links are read, not all of its hundreds.
_READ = 60
#: A person more notes than this name is in the notebook's everyday, and says nothing about two of them.
_FEW = 5
_FIRST = {"contradicts": "Contradicts", "supersedes": "Replaces"}
_KIND_WORDS = {"context": "Extra context for"}


class Link(NamedTuple):
    other: int
    mine: int
    reason: str | None
    kind: str | None
    #: Whether the link runs from the other note to the cited one.
    from_other: bool


def no_panel(result: dict) -> bool:
    """A date list or a count list: the answer is the list, nothing beside it."""
    return result.get("shape") in LIST_SHAPES


def items(
    session: Session, cited: set[int], named: Callable[[str], str], asked: str = "", shown: frozenset[int] = frozenset(),
    only: set[int] | None = None,
) -> list[dict]:
    """The notes worth a look beside `cited`, best first, each with its `reason`; `named(text)` is what a note is called.
    One in `shown` is on the screen already. Among equals, the one that speaks to `asked` goes first, then the newest
    link; beside an answer from several notes, a link that neither speaks to it nor comes from a note that
    does is left out: it is about one of the others. `only` are the ones a saved answer showed."""
    links, texts = _worth_reading(session, cited, shown, only)
    names = {n: named(text) for n, text in texts.items()}
    people = _few_named(session, set(names))
    kinds = relation_types.kinds(session) if links else {}
    wanted = link_worth.own_words(" ".join(note_rank.asked_about(asked)))
    best = _best(links, names, texts, people, kinds, wanted)
    if len(cited) > 1 and wanted:
        best = {other: row for other, row in best.items() if row[1]}
    picked = sorted(best.items(), key=lambda item: item[1][:2])[:MOST]
    return [{"kind": "note", "id": other, "label": names[other], "reason": why} for other, (_, _, why) in picked]


def _worth_reading(
    session: Session, cited: set[int], shown: frozenset[int], only: set[int] | None,
) -> tuple[list[Link], dict[int, str]]:
    """The links to notes not on the screen, with what both ends say; a private note or a board is neither."""
    links = [link for link in linked(session, cited) if link.other not in shown and (only is None or link.other in only)][:_READ]
    texts = visible_notes.note_texts(session, {n for link in links for n in (link.other, link.mine)})
    return [link for link in links if link.other in texts and link.mine in texts], texts


def _best(
    links: list[Link], names: dict[int, str], texts: dict[int, str], people: dict, kinds: dict, wanted: set[str],
) -> dict[int, tuple[int, int, str]]:
    """`{note: (its place in the order above, how little it speaks to the question, the line)}`, its best link's."""
    best: dict[int, tuple[int, int, str]] = {}
    for link in links:
        rank, why = _why(link, names[link.other], names[link.mine], texts, people, kinds)
        speaks = 2 * len(wanted & link_worth.own_words(f"{names[link.other]} {why}")) + len(wanted & link_worth.own_words(names[link.mine]))
        if why and (link.other not in best or (rank, -speaks) < best[link.other][:2]):
            best[link.other] = (rank, -speaks, why)
    return best


def linked(session: Session, cited: set[int]) -> list[Link]:
    """Every link from a cited note to one that is not, newest first."""
    out = []
    for source, target, reason, kind in relations_repo.links_touching(session, cited):
        if (source in cited) != (target in cited):
            other, mine = (target, source) if source in cited else (source, target)
            out.append(Link(other, mine, reason, kind, other == source))
    return out


def _why(link: Link, name: str, cited: str, texts: dict[int, str], people: dict, kinds: dict) -> tuple[int, str]:
    """(its place in the order above, the line), or (0, "") when the link says nothing."""
    said = link_worth.said(link.reason, name)
    overlap = said if link_worth.is_overlap(said) else ""
    if first := _first(link):
        return 1, f"{first} “{cited}”{f': {said}' if said else ''}"
    if said and not overlap:
        return _written(said, name, cited)
    if chosen := _chosen_kind(link, kinds):
        return 4, f"{chosen} “{cited}”"
    if line := _names_the_other(texts[link.other], texts[link.mine], name, cited):
        return 5, line
    shared = [*link_worth.names_in(overlap), *(people.get(link.other, set()) & people.get(link.mine, set()))]
    lines = (link_worth.line_about(texts[link.other], thing, name) for thing in shared)
    line = next((f"“{line}”" for line in lines if line), overlap)
    return (6, line) if line else (0, "")


def _first(link: Link) -> str:
    """What a link that corrects a cited note is called; one the cited note replaced is no news."""
    return "" if link.kind == "supersedes" and not link.from_other else _FIRST.get(link.kind or "", "")


def _written(said: str, name: str, cited: str) -> tuple[int, str]:
    """"The third workstream" is of something: a reason that names neither note says which it goes with."""
    names_one = link_worth.own_words(said) & link_worth.own_words(f"{name} {cited}")
    return (2, said) if names_one else (3, f"Linked to “{cited}”: {said}")


def _names_the_other(other: str, mine: str, name: str, cited: str) -> str:
    """The sentence, in either note, that names the other one."""
    if line := link_worth.line_about(other, cited, name):
        return f"“{line}”"
    line = link_worth.line_about(mine, name, cited)
    return f"“{cited}” says: “{line}”" if line else ""


def _chosen_kind(link: Link, kinds: dict) -> str:
    """What a link somebody gave a kind to is called from the other note's end; "" for a plain one."""
    kind = kinds.get(link.kind or "")
    if kind is None or link.kind in ("related", "supersedes"):
        return ""
    if link.from_other or not (kind["directed"] and kind["inverse"]):
        return _KIND_WORDS.get(link.kind or "", kind["name"])
    return kind["inverse"]


def _few_named(session: Session, ids: set[int]) -> dict[int, set[str]]:
    """`{note: names}` of the people each note names, those few notes name."""
    pairs = entities_repo.mention_pairs(session, list(ids)) if ids else []
    found = entities_repo.by_ids(session, sorted({e for e, _ in pairs}))
    held = entities_repo.held_by(session, [e for e, entity in found.items() if entity.kind == "person"])
    out: dict[int, set[str]] = {}
    for entity, note in pairs:
        if 1 < held.get(entity, 0) <= _FEW:
            out.setdefault(note, set()).add(found[entity].name)
    return out
