"""How often the app's no-model suggestions are right, on one varied notebook (audit 2026-12-22, a1, b1 and c1).

`tests/fixtures/filing/notes_varied.json`: 65 notes over twelve categories, each labelled with its `topic`
(two notes are related when it is the same one) and the tags a careful person would take beside its own
(`also`). `probes_varied.json`: 38 new notes labelled with the categories and tags a careful person would
accept; one with no category should wait. Each number is (right, offered): a wrong suggestion costs more
than none, so what is wrong is read before what is missed."""

from __future__ import annotations

import json
from pathlib import Path

_FIXTURES = Path(__file__).parent / "fixtures" / "filing"
NOTES = json.loads((_FIXTURES / "notes_varied.json").read_text(encoding="utf-8"))
PROBES = json.loads((_FIXTURES / "probes_varied.json").read_text(encoding="utf-8"))

#: The shelf names "Sort them" may give a note, by the note's own category.
SHELVES = {
    "Work": {"work", "harbor", "support", "meetings", "planning", "booking flow", "ferry api"},
    "Health": {"health & fitness", "health", "running", "cycling"},
    "Travel": {"travel", "portugal", "japan", "cabin", "documents"},
    "Cooking": {"food & cooking", "cooking", "sourdough", "recipe"},
    "Garden": {"garden", "plants"},
    "Reading": {"books", "reading"},
    "University": {"study", "statistics", "uni", "stat 201"},
    "Money": {"money", "tax", "budget"},
    "Home": {"home", "kitchen"},
    "Car": {"car", "car & transport"},
    "Family": {"family", "family & friends", "friends"},
    "Ideas": {"ideas", "app idea", "quotes"},
    "Learning": {"study", "spanish", "guitar", "music"},
}


def seed(session, filed: bool = True) -> dict[int, dict]:
    from tessellate.ai import lexical_filing
    from tessellate.entry import manager

    lexical_filing.forget_corpus()
    out = {}
    for note in NOTES:
        category = note["category"] if filed else None
        out[manager.create_entry(session, note["content"], category_name=category, tags=note["tags"]).id] = note
    session.commit()
    return out


def pairs(session, notes: dict[int, dict]) -> tuple[list, list]:
    """(right, wrong) pairs "Link related notes" offers."""
    from tessellate.ai import starter_acts

    entries = session.scalars(starter_acts._listed()).all()
    right, wrong = [], []
    for _score, a, b, _shared in starter_acts._best_pairs(entries, starter_acts._vectors(entries), set()):
        same = notes[a.id]["topic"] == notes[b.id]["topic"]
        (right if same else wrong).append((notes[a.id]["content"][:50], notes[b.id]["content"][:50]))
    return right, wrong


def offered_links(session, notes: dict[int, dict]) -> tuple[list, list]:
    """(right, wrong) links filing offers on each note's card."""
    from tessellate.core.database import Entry
    from tessellate.entry import filing_offer

    right, wrong = [], []
    for entry_id, note in notes.items():
        for link in filing_offer.related(session, session.get(Entry, entry_id), note["content"]):
            same = notes[link["id"]]["topic"] == note["topic"]
            (right if same else wrong).append((note["content"][:50], link["name"], link["why"]))
    return right, wrong


def filing(session) -> dict[str, list]:
    """Each probe by what filing did with it: right, wrong, or it waits (`missed` when a category was wanted)."""
    from tessellate.ai import lexical_filing

    out: dict[str, list] = {"right": [], "wrong": [], "waits": [], "missed": []}
    for probe in PROBES:
        call = lexical_filing.filing_call(session, probe["content"])
        if call.category is None:
            out["missed" if probe["categories"] else "waits"].append(probe["content"][:60])
        else:
            key = "right" if call.category in probe["categories"] else "wrong"
            out[key].append((probe["content"][:60], call.category, call.why))
    return out


def tags(session, notes: dict[int, dict]) -> tuple[list, list, int]:
    """(right, wrong, wanted) tags offered: the notebook's own and new ones, on the probes and on each
    note as if it carried none of its own (leave one out)."""
    from tessellate.ai import tagging

    asked = [(p["content"], None, set(p["tags"])) for p in PROBES]
    asked += [(note["content"], entry_id, {*note["tags"], *note["also"]}) for entry_id, note in notes.items()]
    right, wrong, wanted = [], [], 0
    for content, entry_id, good in asked:
        own = tagging.suggest(session, content, [], exclude_entry_id=entry_id)
        given = tagging.filled(session, content, own, [])
        wanted += len(good)
        for tag in given:
            said = tagging.reason(tag, content)
            (right if tag in good else wrong).append((content[:60], tag, said))
    return right, wrong, wanted


def shelves(session, notes: dict[int, dict]) -> tuple[list, list, int]:
    """(right, wrong, left) placements of "Sort them" over the same notes, unfiled."""
    from tessellate.entry import shelves as sorter

    right, wrong = [], []
    found = sorter.suggest(session)
    for group in found["groups"]:
        for row in group["notes"]:
            note = notes[row["id"]]
            ok = group["name"].casefold() in SHELVES[note["category"]]
            (right if ok else wrong).append((note["content"][:50], group["name"], row.get("why")))
    return right, wrong, found["left"]
