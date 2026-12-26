"""What connects a contact: the promises open with them, who they are named with, what they have in common with
others, and the contacts web (every one of those, for everyone at once, as the graph draws it).

Promises and names are read from the notes as they stand by the pages that own them (Notes, Promises; the person's
own page), so the contact says the same thing they do. What two have in common is read from their details, by one
set of rules (`_shares`) for the contact page, the contact list and the web. A locked contact says none of it, and
a private one is never drawn, counted or named beside another.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import promises
from tessellate.ai.promises_read import MINE, THEIRS, who_key
from tessellate.api import routes_entities
from tessellate.entry import contact_people, meeting_people
from tessellate.entry import people_names as said
from tessellate.repo import contact_relations, contacts, other_names
from tessellate.repo import entities as entities_repo

#: Rows of each on the page; the pages they come from list them all.
MOST_PROMISES = 12
MOST_NAMED_WITH = 12
MOST_IN_COMMON = 8
#: A longer value is a remark about one person, not something two share.
MOST_SHARED_CHARS = 80
#: More than this many sharing one thing are drawn around it, as a hub, not each to each (n squared lines).
HUB_OVER = 8
#: The words people use for where somebody works, and for the groups they put people in.
_COMPANY = frozenset({"company", "employer", "work", "works at", "workplace", "organisation", "organization", "place of work", "business"})
_GROUPS = frozenset({"tag", "tags", "group", "groups", "circle", "circles"})
#: Fields that are one person's own, and mail anybody can have.
_OWN = re.compile(r"birth|born|bday|nick|pronoun|note|phone|mobile|email|passw|\bid\b", re.IGNORECASE)
_PUBLIC = re.compile(
    r"(?:gmail|googlemail|outlook|hotmail|live|msn|yahoo|ymail|icloud|me|mac|aol|proton|protonmail|pm|gmx|zoho|fastmail|mail|yandex|qq|163|126)"
    r"\.[a-z.]{2,8}$"
)


def open_promises(session: Session, names: list[str]) -> list[dict]:
    """The promises open with whoever goes by any of `names`."""
    book = promises.ledger(session)
    keys = {who_key(name) for name in names if name}
    open_now = [
        promise
        for state in ("open", "quiet")
        for side in (MINE, THEIRS)
        for promise in book.of(state, side)
        if keys & {key for owing in promise.owing for key in (owing, who_key(book.name(owing)))}
    ]
    rows = [(promise, book.as_json(promise)) for promise in open_now[:MOST_PROMISES]]
    return [
        {**{key: row[key] for key in ("id", "side", "what", "state", "due", "overdue", "guess")}, **row["said"][-1]}
        for _promise, row in rows
    ]


def _named_with(session: Session, entity_id: int | None) -> list[dict]:
    if entity_id is None or (entity := entities_repo.find(session, entity_id)) is None:
        return []
    visible = entities_repo.visible_note_ids(session)
    notes = [i for i in entities_repo.note_ids_naming(session, entity.id) if i in visible]
    return routes_entities.related_rows(session, entity, notes)[:MOST_NAMED_WITH] if notes else []


def _field_shares(label: str, value: str) -> list[tuple[str, str]]:
    """The `(kind, value)` pairs one field gives: a workplace under any of its names, each tag of a list on its own."""
    name = label.casefold()
    kind = "company" if name in _COMPANY else "tag" if name in _GROUPS else name
    parts = re.split(r"[,;]", value) if kind == "tag" else [value]
    cleaned = (part.strip().lstrip("#") for part in parts)
    return [(kind, part) for part in cleaned if 1 < len(part) <= MOST_SHARED_CHARS]


def _shares(details: list[dict], fields: list[dict]) -> dict[tuple[str, str], tuple[str, str]]:
    """What a contact can have in common with another, by `(kind, folded value)`: the label and value to show.
    A field by its own name (School, Team), a workplace, a tag or group, an address, and an email's domain where it
    is not a public one."""
    out: dict[tuple[str, str], tuple[str, str]] = {}
    for item in fields:
        label, value = item["label"].strip(), " ".join(item["value"].split())
        if label and not _OWN.search(label):
            for kind, part in _field_shares(label, value):
                out.setdefault((kind, part.casefold()), (label, part))
    for detail in details:
        value = " ".join(detail["value"].split())
        if detail["kind"] == "address" and value:
            out.setdefault(("address", value.casefold()), ("Address", value))
        elif detail["kind"] == "email" and (domain := value.rpartition("@")[2].casefold()) and not _PUBLIC.match(domain):
            out.setdefault(("email", domain), ("Email at", domain))
    return out


def _in_common(session: Session, page: dict) -> list[dict]:
    """The other contacts who share a field, an address or a workplace's email with this one, the smallest group first.
    A private contact is in nobody's list, and its own page is not compared: what it shares would name it."""
    mine = {} if page["is_private"] else _shares(page["details"], page["fields"])
    if not mine:
        return []
    who: dict[tuple[str, str], list[dict]] = {}
    hidden = contact_people.left_out(session)
    for other, _entity in contacts.everyone(session):
        if other.id == page["id"] or hidden(other):
            continue
        for key in mine.keys() & _shares(*contacts.kept_lists(other)).keys():
            who.setdefault(key, []).append({"id": other.id, "name": other.name})
    rows = [{"label": mine[key][0], "value": mine[key][1], "contacts": people[:MOST_NAMED_WITH], "total": len(people)} for key, people in who.items()]
    return sorted(rows, key=lambda row: (row["total"], row["label"].casefold()))[:MOST_IN_COMMON]


def between(session: Session, page: dict) -> dict:
    """`page` with `meetings`, `promises`, `named_with` and `in_common`."""
    if page["locked"]:
        return {**page, "meetings": [], "promises": [], "named_with": [], "in_common": [], "relations": [], "relation_kinds": []}
    names = [page["name"], page.get("entity_name") or "", *page["also_called"]]
    return {
        **page,
        "meetings": meeting_people.with_contact(session, page["id"]),
        "promises": open_promises(session, names),
        "named_with": _named_with(session, page["entity_id"]),
        "in_common": _in_common(session, page),
        "relations": contact_relations.listing(session, contacts.get(session, page["id"])),
        "relation_kinds": contact_relations.kinds(),
    }


# ---- the contacts web ------------------------------------------------------------------------------------------

#: The ways two can be linked, in the order the legend lists them.
WAYS = {
    "company": "Same company",
    "tag": "Same tag or group",
    "email": "Same email domain",
    "address": "Same address",
    "field": "Same detail",
    "note": "Named in the same note",
    "event": "Same event",
    "promise": "Same promise",
    "linked": "Linked by you",
}
#: A hub's own words, then a line to it: `{v}` the value, `{n}` the people, `{o}` the others.
_HUB_SAYS = {
    "company": ("{n} people work at {v}", "Works at {v}, with {o} others"),
    "tag": ("{n} people tagged {v}", "Tagged {v}, with {o} others"),
    "email": ("{n} people have email at {v}", "Has email at {v}, with {o} others"),
    "address": ("{n} people share the address {v}", "At {v}, with {o} others"),
    "field": ("{n} people with {v}", "{v}, with {o} others"),
    "event": ("{n} people in “{v}”", "In “{v}”, with {o} others"),
    "promise": ("{n} people in one promise", "In one promise, with {o} others"),
}
#: What a person's group says when they have none of the trait grouped by.
_NO_GROUP = {"company": "No company", "tag": "No tag", "email": "No email domain"}


@dataclass
class _Person:
    contact: object
    entity: object
    shares: dict
    names: list[str]


@dataclass
class _Group:
    """Everyone one thing connects: a value they share, or an event or promise they are both in."""

    way: str
    key: str
    value: str
    members: list[int] = field(default_factory=list)


def _people(session: Session) -> list[_Person]:
    """Every contact that may be drawn: private ones are left out whether or not the key is loaded."""
    hidden = contact_people.left_out(session)
    found = [(c, e) for c, e in contacts.everyone(session) if not hidden(c)]
    others = other_names.of_contacts(session, [c for c, _ in found])
    return [
        _Person(c, e, _shares(*contacts.kept_lists(c)), [c.name, *([e.name] if e is not None else []), *others.get(c.id, [])])
        for c, e in sorted(found, key=lambda pair: (pair[0].name.casefold(), pair[0].id))
    ]


def _trait_groups(people: list[_Person]) -> list[_Group]:
    groups: dict[tuple[str, str], _Group] = {}
    for person in people:
        for (kind, folded), (label, value) in person.shares.items():
            way = kind if kind in WAYS else "field"
            said_as = f"{label}: {value}" if way == "field" else value
            group = groups.setdefault((kind, folded), _Group(way, f"{kind}:{folded}", said_as))
            #: One spelling for everyone: a capitalised one over "harbour".
            if group.value.islower() and not said_as.islower():
                group.value = said_as
            group.members.append(person.contact.id)
    return list(groups.values())


def _matched(people: list[_Person], key_of) -> dict[str, set[int]]:  # noqa: ANN001  # str -> str
    """`{folded name: contact ids}` under one folding of names."""
    out: dict[str, set[int]] = {}
    for person in people:
        for name in person.names:
            out.setdefault(key_of(name), set()).add(person.contact.id)
    return out


def _event_groups(session: Session, people: list[_Person]) -> list[_Group]:
    by_name = _matched(people, said.folded)
    groups = []
    for reminder, who in contacts.people_events(session):
        members = sorted({cid for name in who for cid in by_name.get(name, ())})
        if len(members) > 1:
            groups.append(_Group("event", f"event:{reminder.id}", reminder.text, members))
    return groups


def _promise_groups(session: Session, people: list[_Person]) -> list[_Group]:
    by_key = _matched(people, who_key)
    book = promises.ledger(session)
    open_now = [p for state in ("open", "quiet") for side in (MINE, THEIRS) for p in book.of(state, side)]
    groups = []
    for promise in open_now:
        keys = {key for owing in promise.owing for key in (owing, who_key(book.name(owing)))}
        members = sorted({cid for key in keys for cid in by_key.get(key, ())})
        if len(members) > 1:
            groups.append(_Group("promise", f"promise:{promise.id}", promise.what, members))
    return groups


def _linked_groups(session: Session, people: list[_Person]) -> list[_Group]:
    pairs = contact_relations.open_pairs(session, {p.contact.id for p in people})
    return [_Group("linked", f"linked:{a}:{b}", said_as, [a, b]) for a, b, said_as in pairs]


def _groups(session: Session, people: list[_Person]) -> list[_Group]:
    traits = [g for g in _trait_groups(people) if len(g.members) > 1]
    return [*traits, *_event_groups(session, people), *_promise_groups(session, people), *_linked_groups(session, people)]


def _named_pairs(session: Session, people: list[_Person]) -> Counter:
    """`{(contact id, contact id): notes naming both}`, by the graph's own rule: a note naming a crowd says nothing
    about any one pair."""
    by_note: dict[int, list[int]] = {}
    for cid, notes in contacts.mentions(session, [(p.contact, p.entity) for p in people]).items():
        for note in notes:
            by_note.setdefault(note, []).append(cid)
    together: Counter = Counter()
    for named in by_note.values():
        if 1 < len(named) <= entities_repo.COMENTION_NOTE_CAP:
            named = sorted(named)
            together.update((a, b) for i, a in enumerate(named) for b in named[i + 1 :])
    return together


def _pair_why(way: str, values: list[str]) -> str:
    """Why two are linked this way, in words; `values` are what they share of it."""
    count = len(values)
    if way == "note":
        return f"Named together in {count} {'note' if count == 1 else 'notes'}"
    if way == "event":
        return f"Both in “{values[0]}”" if count == 1 else f"In {count} events together"
    if way == "promise":
        return "In the same promise" if count == 1 else f"In {count} promises together"
    if way == "linked":
        return values[0]
    said = {"company": "Both work at {}", "tag": "Both tagged {}", "email": "Both have email at {}", "address": "Same address: {}", "field": "Both have {}"}
    return said[way].format(", ".join(values))


def _lines(groups: list[_Group], named: Counter) -> tuple[list[dict], list[_Group]]:
    """A line for each way two are linked, and the groups too big for that (each becomes a hub)."""
    pairs: dict[tuple[int, int, str], list[str]] = {}
    hubs = []
    for group in groups:
        if len(group.members) > HUB_OVER:
            hubs.append(group)
            continue
        members = sorted(group.members)
        for i, a in enumerate(members):
            for b in members[i + 1 :]:
                pairs.setdefault((a, b, group.way), []).append(group.value)
    for (a, b), count in named.items():
        pairs[(a, b, "note")] = [""] * count
    order = list(WAYS)
    edges = [
        {"source": f"contact:{a}", "target": f"contact:{b}", "kind": "contact", "way": way, "why": _pair_why(way, values)}
        for (a, b, way), values in sorted(pairs.items(), key=lambda item: (order.index(item[0][2]), item[0][:2]))
    ]
    return edges, hubs


def _ways(groups: list[_Group], named: Counter) -> list[dict]:
    """Each way present, with how many people it connects."""
    who: dict[str, set[int]] = {}
    for group in groups:
        who.setdefault(group.way, set()).update(group.members)
    for pair in named:
        who.setdefault("note", set()).update(pair)
    #: `slot` is the way's place in the list, so a way keeps its colour whichever others are there.
    return [{"way": way, "label": label, "people": len(who[way]), "slot": slot} for slot, (way, label) in enumerate(WAYS.items()) if way in who]


def _category(person: _Person, group: str, shown: dict[str, str]) -> str:
    """The person's group under the trait grouped by; one spelling per value, so a case difference is one colour."""
    if group == "initial":
        first = person.contact.name.strip()[:1].upper()
        return first if first.isalpha() else "#"
    if group not in _NO_GROUP:
        return "People"
    for (kind, folded), (_label, value) in person.shares.items():
        if kind == group:
            return shown.setdefault(folded, value)
    return _NO_GROUP[group]


def _stamp(at: datetime | None) -> str | None:
    return at.isoformat() if at else None


def _person_node(person: _Person, category: str) -> dict:
    contact = person.contact
    return {
        "id": f"contact:{contact.id}",
        "type": "contact",
        "kind": "contact",
        "contact_id": contact.id,
        "preview": contact.name,
        "category": category,
        #: What the search box finds besides the name.
        "tags": [value for (_kind, _folded), (_label, value) in person.shares.items()],
        "created_at": _stamp(contact.created_at),
    }


def _hub_nodes(hubs: list[_Group], group: str, shown: dict, born: dict) -> tuple[list[dict], list[dict]]:
    nodes, edges = [], []
    for hub in hubs:
        about, spoke = _HUB_SAYS[hub.way]
        count = len(hub.members)
        node_id = f"trait:{hub.key}"
        folded = hub.key.partition(":")[2]
        nodes.append(
            {
                "id": node_id,
                "type": "trait",
                "kind": "trait",
                "way": hub.way,
                "preview": hub.value,
                "about": about.format(n=count, v=hub.value),
                "category": shown.get(folded, hub.value) if hub.way == group else "",
                "created_at": min(filter(None, (born.get(cid) for cid in hub.members)), default=None),
            }
        )
        edges.extend(
            {"source": f"contact:{cid}", "target": node_id, "kind": "contact", "way": hub.way, "why": spoke.format(v=hub.value, o=count - 1)}
            for cid in hub.members
        )
    return nodes, edges


def web(session: Session, group: str = "") -> dict:
    """The contacts web in the graph's own shape: a node each for people (and for a trait too many share), a line
    for each way two are linked with the reason in words, each person's group as their category."""
    people = _people(session)
    groups = _groups(session, people)
    named = _named_pairs(session, people)
    edges, hubs = _lines(groups, named)
    shown: dict[str, str] = {}
    nodes = [_person_node(p, _category(p, group, shown)) for p in people]
    categories = sorted({n["category"] for n in nodes}, key=str.casefold)
    hub_nodes, spokes = _hub_nodes(hubs, group, shown, {p.contact.id: _stamp(p.contact.created_at) for p in people})
    return {
        "nodes": nodes + hub_nodes,
        "edges": edges + spokes,
        "categories": categories,
        "ways": _ways(groups, named),
        "total": len(people),
    }


def _connections(session: Session) -> Counter:
    """`{contact id: how many other contacts it is linked to}`, by any way."""
    people = _people(session)
    others: dict[int, set[int]] = {}
    for members in [*(g.members for g in _groups(session, people)), *_named_pairs(session, people)]:
        for cid in members:
            others.setdefault(cid, set()).update(members)
    return Counter({cid: len(found - {cid}) for cid, found in others.items()})


def listed(session: Session, rows: list[dict], sort: str) -> list[dict]:
    """The contact list's rows with what it groups, filters and sorts by: company, tags, when a note last named
    them, and (when sorted by it) how many others they are connected to. `rows` come in name order."""
    found = contacts.everyone(session)
    kept = {c.id: c for c, _ in found}
    named = contacts.mentions(session, found)
    linked = _connections(session) if sort == "connected" else None
    for row in rows:
        shut = row["locked"]
        shares = {} if shut else _shares(*contacts.kept_lists(kept[row["id"]]))
        row["company"] = next((value for (kind, _), (_, value) in shares.items() if kind == "company"), "")
        row["tags"] = [value for (kind, _), (_, value) in shares.items() if kind == "tag"]
        row["mentioned_at"] = None if shut else _stamp(max(named.get(row["id"], {}).values(), default=None))
        if linked is not None:
            row["connections"] = linked[row["id"]]
    if sort == "connected":
        rows.sort(key=lambda r: -r["connections"])
    elif sort == "mentioned":
        rows.sort(key=lambda r: r["mentioned_at"] or "", reverse=True)
    return rows
