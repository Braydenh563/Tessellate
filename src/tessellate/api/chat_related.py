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
) -> list[dict]:
    """The notes worth a look beside `cited`, best first, each with its `reason`; `named(text)` is what a note is called.
    One in `shown` is on the screen already. Among equals, the one that speaks to `asked` goes first, then the newest
    link; beside an answer from several notes, a link that neither speaks to it nor comes from a note that
    does is left out: it is about one of the others."""
    links = [link for link in linked(session, cited) if link.other not in shown][:_READ]
    texts = visible_notes.note_texts(session, {n for link in links for n in (link.other, link.mine)})
    links = [link for link in links if link.other in texts and link.mine in texts]
    names = {n: named(texts[n]) for link in links for n in (link.other, link.mine)}
    people = _few_named(session, set(names))
    kinds = relation_types.kinds(session) if links else {}
    wanted = link_worth.own_words(" ".join(note_rank.asked_about(asked)))
    best: dict[int, tuple[int, int, str]] = {}
    for link in links:
        rank, why = _why(link, names[link.other], names[link.mine], texts, people, kinds)
        speaks = 2 * len(wanted & link_worth.own_words(f"{names[link.other]} {why}")) + len(wanted & link_worth.own_words(names[link.mine]))
        if why and (link.other not in best or (rank, -speaks) < best[link.other][:2]):
            best[link.other] = (rank, -speaks, why)
    if len(cited) > 1 and wanted:
        best = {other: row for other, row in best.items() if row[1]}
    picked = sorted(best.items(), key=lambda item: item[1][:2])[:MOST]
    return [{"kind": "note", "id": other, "label": names[other], "reason": why} for other, (_, _, why) in picked]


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
    first = _FIRST.get(link.kind or "") if link.kind != "supersedes" or link.from_other else None
    if first:
        return 1, f"{first} “{cited}”{f': {said}' if said else ''}"
    overlap = bool(said) and link_worth.is_overlap(said)
    if said and not overlap:
        #: "The third workstream" is of something: a reason that names neither note says which it goes with.
        alone = not link_worth.own_words(said) & link_worth.own_words(f"{name} {cited}")
        return (3, f"“{cited}”: {said}") if alone else (2, said)
    if chosen := _chosen_kind(link, kinds):
        return 4, f"{chosen} “{cited}”"
    if line := link_worth.line_about(texts[link.other], cited, name):
        return 5, f"“{line}”"
    if line := link_worth.line_about(texts[link.mine], name, cited):
        return 5, f"“{cited}” says: “{line}”"
    shared = [*(link_worth.names_in(said) if overlap else []), *(people.get(link.other, set()) & people.get(link.mine, set()))]
    for thing in shared:
        if line := link_worth.line_about(texts[link.other], thing, name):
            return 6, f"“{line}”"
    return (6, said) if overlap else (0, "")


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
