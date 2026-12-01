"""Graph path finder and pin routes, split out of routes_graph (L-world-class-914)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from tessellate.api import bounds
from tessellate.core import deps
from tessellate.core.deps import get_session
from tessellate.entry import manager, paths
from tessellate.entry import manager_text
from tessellate.repo import documents as documents_repo
from tessellate.repo import graph_layers
from tessellate.repo import notes as notes_repo
from tessellate.api import routes_graph as _base  # tests patch `routes_graph._similarity_edges`: read late
from tessellate.api.routes_graph import (
    _layer_similarity_edges,
    _path_node,
    _tags_of,
)

router = APIRouter(tags=["graph"])


@router.get("/graph/path")
def graph_path(
    source: str,
    target: str,
    similarity: bool = False,
    routes: int = paths.MAX_ALTERNATE_PATHS,
    documents: bool = False,
    entities: bool = False,
    session: Session = Depends(get_session),
) -> dict:
    """The chain of connections between two notes (§9).

    The one question a graph answers better than a list, and the one the view
    could not answer: *how are these two related?* Returns the notes in order
    with the reason for each step, or `found: false` and: this is the part
    that makes it usable, **why** there is no path, since "no" is only a
    useful answer when it says what to do about it.

    Deliberately a GET with two ids: it reads nothing but the notebook's own
    structure, so it is cacheable, linkable and safe to re-issue.

    `similarity=true` additionally lets the chain hop along "these read alike"
    edges, which finds a route between notes nothing actually connects. It is
    opt-in and off by default for two reasons: it costs a full vector sweep of
    the notebook, which is not what "cacheable and safe to re-issue" above
    describes; and a path made of similarity edges answers a weaker question
    than the one asked, `SIMILAR_WEIGHT` makes them the last resort within a
    route, but a route made only of them is "these are both about cooking"
    dressed up as a connection the user made.

    `source` and `target` are a note id (`12`) or, with `documents` /
    `entities` on, a prefixed node id (`document:3`, `entity:5`); those
    layers make a document two notes are attached to, or an entity both name,
    a stop on the route (owner, 2026-11-12). Off by default, so the old
    answer is unchanged. With `similarity`, a document or entity may hop to a note that reads
    like it (`_layer_similarity_edges`).
    """
    source, target = _node_key(source), _node_key(target)
    extra_edges = _path_similarity(session, similarity, documents, entities)
    index = paths.build(session, extra_edges=extra_edges, documents=documents, entities=entities)
    refused = _path_refusal(index, source, target)
    if refused:
        return {"found": False, "source": source, "target": target, "reason": refused}

    #: Asked for directly: "allow for multiple paths to be displayed if they
    #: exist." `find_many`'s first entry *is* `find`'s answer: they share one
    #: Dijkstra: so the single-path shape below is unchanged and the extras
    #: ride alongside it. `routes=1` gets the old behaviour exactly, for a
    #: caller that does not want to pay for the alternatives.
    wanted = max(1, min(int(routes or 1), paths.MAX_ALTERNATE_PATHS))
    chains = paths.find_many(index, source, target, limit=wanted)
    chain = chains[0] if chains else None
    if chain is None:
        return {
            "found": False,
            "source": source,
            "target": target,
            "reason": _no_route_reason(index, source, target),
        }

    #: Every note on *any* of the routes, named once. `bulk_category_names` is
    #: a query, so calling it per route would issue three where one does.
    everywhere = list(dict.fromkeys([source, *(step.target for one in chains for step in one)]))
    category_names = manager.bulk_category_names(
        session, [index.entries[note_id] for note_id in everywhere if note_id in index.entries]
    )
    extra_nodes = _extra_path_nodes(session, index, everywhere)

    also = _hop_reasons(session, index, [(step.source, step.target) for one in chains for step in one])

    def rendered(one: list) -> dict:
        order = [source] + [step.target for step in one]
        return {
            "hops": len(one),
            "cost": sum(step.weight for step in one),
            "nodes": [
                extra_nodes[note_id]
                if note_id in extra_nodes
                else _path_node(index.entries[note_id], category_names)
                for note_id in order
            ],
            "steps": [
                {
                    "source": step.source,
                    "target": step.target,
                    "kind": step.kind,
                    "how": step.how,
                    "also": also.get((step.source, step.target), []),
                }
                for step in one
            ],
        }

    routes_out = [rendered(one) for one in chains]
    best = routes_out[0]
    return {
        "found": True,
        "source": source,
        "target": target,
        #: The best route, spelled at the top level exactly as it always was, 
        #: every existing caller and test reads `nodes`/`steps`/`hops` from
        #: here, and moving them into `routes[0]` would be a breaking change
        #: for no gain.
        "hops": best["hops"],
        "nodes": best["nodes"],
        "steps": best["steps"],
        #: …and all of them, best first. Always at least one element when
        #: `found` is true, so the UI has one shape to render rather than two.
        "routes": routes_out,
    }


def _path_similarity(session: Session, similarity: bool, documents: bool = False, entities: bool = False) -> list[dict]:
    """The "read alike" edges a route may hop along, only when asked for."""
    if not similarity or deps.get_config().get_preference("battery_efficient_mode"):
        return []
    node_ids = graph_layers.live_note_ids(session)
    return _base._similarity_edges(session, node_ids, set()) + _layer_similarity_edges(session, documents, entities)


def _node_key(raw: str) -> int | str:
    """A path end from the query: a note id, or a prefixed `document:N` / `entity:N`."""
    text = raw.strip()
    if text.isdigit():
        return int(text)
    kind, _, number = text.partition(":")
    if kind in ("document", "entity") and number.isdigit():
        return f"{kind}:{int(number)}"
    raise HTTPException(status_code=422, detail="A path end is a note id, document:N or entity:N.")


def _extra_path_nodes(session: Session, index: paths.Connections, wanted: list) -> dict[str, dict]:
    """The document and entity stops on a route, in the shape of `_path_node`."""
    found: dict[str, dict] = {}
    for node in wanted:
        kind = index.extra.get(node)
        if kind is None:
            continue
        number = int(node.partition(":")[2])
        label = documents_repo.any_title(session, number) if kind == "document" else graph_layers.entity_name(session, number)
        found[node] = {
            "id": node,
            "type": kind,
            "preview": (label or "Untitled")[:60],
            "category": kind.capitalize(),
        }
    return found


def _path_refusal(index: paths.Connections, source: int | str, target: int | str) -> str | None:
    """Why a path is not even asked for: an end is not in the map, or both ends are one note."""
    missing = [note_id for note_id in (source, target) if not index.has(note_id)]
    if missing:
        return (
            "That note isn't in the map, it may have been deleted."
            if len(missing) == 1
            else "Neither note is in the map."
        )
    return "Those are the same note." if source == target else None


def _no_route_reason(index: paths.Connections, source: int, target: int) -> str:
    """Why two notes in the map have no route between them, so "no" says what to do about it."""
    lonely = [note_id for note_id in (source, target) if paths.degree(index, note_id) == 0]
    if lonely:
        reason = (
            "Neither note is connected to anything yet."
            if len(lonely) == 2
            else "One of these notes isn't connected to anything yet."
        )
    else:
        reason = (
            "They're both connected to other notes, but there's no route "
            f"between them within {paths.MAX_PATH_HOPS} steps."
        )
    if index.hub_tags:
        # Said plainly, because otherwise this reads as a wrong answer: the
        # two notes may well share a tag and still get "no path" back.
        listed = ", ".join("#" + tag for tag in index.hub_tags[:3])
        reason += (
            f" Tags on more than {paths.HUB_TAG_NOTES} notes ({listed}) are "
            "treated as filing rather than as a connection."
        )
    return reason


def _hop_reasons(session: Session, index: paths.Connections, pairs: list[tuple[int, int]]) -> dict:
    """GRAPH_PLAN KG8: every structural reason each hop's two notes relate,
    beside the edge the route took (`relations.explain_pair`, the sentences
    the link suggestions use). Nothing for a hop with a private end: its tags
    and entities come from its text."""
    from tessellate.ai import relations

    readable = {
        node: entry for node, entry in index.entries.items() if not entry.is_private
    }
    wanted = {node for pair in pairs for node in pair if node in readable}
    if not wanted:
        return {}
    notes = {
        node: relations.NoteFacts(
            label=manager_text.plain_label(entry.content, 40) or "Untitled note",
            tags=frozenset(tag.lower() for tag in _tags_of(entry)),
        )
        for node, entry in readable.items()
    }
    neighbours = _hop_neighbours(index)
    entity_notes = _hop_entity_notes(session, wanted)
    return {
        (a, b): relations.explain_pair(a, b, notes, neighbours, entity_notes)
        for a, b in pairs
        if a in readable and b in readable
    }


def _hop_neighbours(index: paths.Connections) -> dict[int, set[int]]:
    """Each note's neighbours by a link or a thread (a tag or an entity is not a neighbour)."""
    neighbours: dict[int, set[int]] = {}
    for node, steps in index.edges.items():
        for other, step in steps.items():
            if step.kind in ("link", "thread"):
                neighbours.setdefault(node, set()).add(other)
    return neighbours


def _hop_entity_notes(session: Session, wanted: set[int]) -> dict[str, set[int]]:
    """Entity name (stripped) to the notes that mention it, for the entities of the wanted notes."""
    entity_notes: dict[str, set[int]] = {}
    entity_ids = graph_layers.entity_ids_in(session, wanted)
    if entity_ids:
        for name, entry_id in graph_layers.entity_name_mentions(session, entity_ids):
            entity_notes.setdefault((name or "").strip(), set()).add(entry_id)
    return entity_notes


class PinBody(BaseModel):
    # Both set or both null, never one alone. `x`/`y` rather than reusing
    # `graph_pin_x`/`graph_pin_y` verbatim: the column names carry "graph_"
    # because they live on the shared `Entry` table, but this endpoint is
    # already scoped to the graph by its own path.
    #: No NaN or infinity: SQLite keeps an infinity, and the graph's response
    #: then cannot be encoded, so one bad pin broke the whole tab.
    x: bounds.PinCoord | None = None
    y: bounds.PinCoord | None = None


def _pin_target(node_id: object) -> tuple[str, int] | None:
    """`("", note id)` or `("document", id)` for a drawn node id, else None.
    ASCII digits only and a length an id can have: `str.isdigit` is true for
    "²" and `int` then raises, and a 30-digit number overflows SQLite."""
    kind, _, number = str(node_id).rpartition(":")
    if kind not in ("", "document") or not number.isascii() or not number.isdigit() or len(number) > 15:
        return None
    return kind, int(number)


@router.put("/graph/pin/{node_id}")
def pin_node(
    node_id: str, body: PinBody, session: Session = Depends(get_session)
) -> dict:
    """Hold a node in place, or release it, the persistence half of the
    Graph tab's double-click pin (graph.js), which used to live only on the
    in-memory D3 node object and vanish the moment `/graph` was refetched
    (ROADMAP §87.1's own audit named this gap directly).

    `node_id` is the id the graph draws: a note's number, or `document:N`
    for a document node (B78: `PUT /graph/pin/document:2` was a 422 because
    the path was an integer). Those are the two with a row to keep a pin on;
    a tag, an entity or a file is refused with a plain 404 rather than
    accepted and forgotten.

    `x`/`y` both null clears the pin; both set pins it there. One set and
    one null is refused rather than silently coerced, a lone coordinate is
    not a position, and guessing which axis was meant would be worse than
    asking again.
    """
    if (body.x is None) != (body.y is None):
        raise HTTPException(
            status_code=400, detail="A pin needs both x and y, or neither."
        )
    target = _pin_target(node_id)
    if target is None:
        raise HTTPException(status_code=404, detail="That node cannot be pinned.")
    kind, number = target
    if kind == "document":
        document = documents_repo.find(session, number)
        if document is None or document.deleted_at is not None:
            raise HTTPException(status_code=404, detail="No such document.")
        document.graph_pin_x = body.x
        document.graph_pin_y = body.y
        session.commit()
        return {"id": node_id, "graph_pin_x": document.graph_pin_x, "graph_pin_y": document.graph_pin_y}
    entry = notes_repo.find(session, number)
    if entry is None or entry.is_deleted:
        raise HTTPException(status_code=404, detail="No such note.")
    entry.graph_pin_x = body.x
    entry.graph_pin_y = body.y
    session.commit()
    return {"id": entry.id, "graph_pin_x": entry.graph_pin_x, "graph_pin_y": entry.graph_pin_y}


class PinRow(BaseModel):
    #: A note's number, or `document:N` for a document node (B78); the topic
    #: "Document" is a ring of them, so a drag of it carries both kinds.
    id: int | str
    x: bounds.PinCoord
    y: bounds.PinCoord


class PinsBody(BaseModel):
    pins: list[PinRow] = Field(min_length=1, max_length=5000)


@router.put("/graph/pins")
def pin_nodes(body: PinsBody, session: Session = Depends(get_session)) -> dict:
    """Pin several nodes in one write: a topic dragged by its name moves and
    pins every member (the owner, 2026-10-10: "I want to be able to drag
    whole topics around on the graph"), which was one `PUT /graph/pin` a
    member. Both coordinates are required here (a release is `pin_node` or
    Unpin all), and a node that is gone, or has no row to keep a pin on, is
    skipped rather than failing the rest."""
    notes: dict[int, PinRow] = {}
    documents: dict[int, PinRow] = {}
    for row in body.pins:
        target = _pin_target(row.id)
        if target is None:
            continue
        kind, number = target
        (notes if kind == "" else documents)[number] = row
    entries = graph_layers.pin_targets(session, notes)
    for entry in entries:
        entry.graph_pin_x = notes[entry.id].x
        entry.graph_pin_y = notes[entry.id].y
    held = documents_repo.held(session, documents)
    for document in held:
        document.graph_pin_x = documents[document.id].x
        document.graph_pin_y = documents[document.id].y
    session.commit()
    return {"pinned": len(entries) + len(held)}


@router.post("/graph/unpin-all")
def unpin_all_nodes(session: Session = Depends(get_session)) -> dict:
    """Release every pinned node at once, direct instruction: "I want to be
    able to unroot and reset the graph to free float if I want with a
    button." `pin_node` above only ever clears one note at a time, which is
    fine for the drag-to-place gesture it serves but not for "start over,"
    which would otherwise mean tracking down and double-clicking every
    pinned node individually.

    Scoped by the ordinary session (the same `WorkspaceMixin` scoping every
    other query in this app already gets) rather than an explicit
    workspace filter here: this route has no more reason to reach across
    spaces than `pin_node` above does.
    """
    pinned = graph_layers.pinned_notes(session)
    held = documents_repo.pinned(session)
    # Every pin cleared, documents and nodes a filter hides included, so the
    # Undo puts back exactly what this released (K9, K10).
    released = [{"id": e.id, "x": e.graph_pin_x, "y": e.graph_pin_y} for e in pinned]
    released += [{"id": f"document:{d.id}", "x": d.graph_pin_x, "y": d.graph_pin_y} for d in held]
    for row in (*pinned, *held):
        row.graph_pin_x = None
        row.graph_pin_y = None
    session.commit()
    return {"unpinned": len(released), "released": released}
