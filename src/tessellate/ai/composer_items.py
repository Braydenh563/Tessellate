"""The things inside a note, as citable items (owner, 2026-12-13: "can it
extract tables and other items or figures and reference them or cite them?
same with images and files ... provide a card link to them").

A note's markdown holds five kinds of thing a reader points at: a table, a
picture, a file, a figure (a mermaid block) and a checklist. `extract` reads
them out with a stable anchor (the note's id, the kind and its 1-based place
among that kind in the note: "table-2"), so an answer can say "Table 1 in
<note>" and a card can open the note at it.

One card shape serves both paths (CHAT_PLAN decision 75): the composer's own
asks here ("show me my tables", "the table in <note>"), and any answer, the
model's included, whose cited notes hold an item it names or quotes
(`cited`, called from the turn's settle step). The front end has one renderer
(reply-items.js `replyItemsPanel`).

Pictures and files come only from the notebook's own store (`/media/`,
`/files/`), the same rule as att-chip.js `ownFileLinks`: a remote address is
never an item (the CSP refuses it, and a card must not fetch the web).
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import task_line
from tessellate.ai import activity, realise

KINDS = ("table", "image", "file", "figure", "checklist")
LABEL = {"table": "Table", "image": "Image", "file": "File", "figure": "Figure", "checklist": "Checklist"}
#: Cards under one answer: a row of three on a wide bubble, two rows at most.
CARDS_SHOWN = 6
#: A table card shows its head and this many rows; the answer that quotes a table shows up to `QUOTED_ROWS`.
CARD_ROWS = 3
QUOTED_ROWS = 12
CARD_CHECKS = 4
FIGURE_LINES = 3
CELL_CHARS = 40

_OWN = r"/(?:media|files)/[^)\s\"'<>\\]{1,500}"
_IMAGE = re.compile(rf"!\[([^\]\n]{{0,200}})\]\(({_OWN})\)")
_FILE = re.compile(rf"(?<!!)\[([^\]\n]{{1,200}})\]\(({_OWN})\)")
_FENCE = re.compile(r"^\s*(```|~~~)\s*([\w-]*)")
_SEP = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$")
_CHECK = re.compile(task_line.named())
_HEADING = re.compile(r"^\s*#{1,6}\s+(.+?(?<!\s)|\s)\s*(?:#{1,60}\s*)?$")
_FIGURE_KIND = re.compile(r"^\s*(flowchart|graph|sequenceDiagram|classDiagram|stateDiagram(?:-v2)?|erDiagram|gantt|pie|mindmap|timeline|journey|quadrantChart|gitGraph|xychart-beta)\b")


def _cells(line: str) -> list[str]:
    inner = line.strip()
    inner = inner[1:] if inner.startswith("|") else inner
    inner = inner[:-1] if inner.endswith("|") and not inner.endswith("\\|") else inner
    return [" ".join(c.replace("\\|", "|").split())[:CELL_CHARS] for c in re.split(r"(?<!\\)\|", inner)]


def _plain(text: str) -> str:
    """A caption as read: emphasis, code marks and links dropped."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return " ".join(re.sub(r"[*_`]+", "", text).split()).rstrip(":").strip()


#: A width, `300x200` or an alignment riding in the alt (`Gary|360|left`, image-layout.js): not part of its words.
_ALT_OPTION = re.compile(r"\d{1,4}(?:x\d{1,4})?|left|centre|center|right", re.I)


def _alt_name(alt: str) -> str:
    """The alt as a caption: its name, then any caption words that follow the layout options."""
    first, *rest = (part.strip() for part in alt.split("|"))
    return " ".join([first, *(p for p in rest if p and not _ALT_OPTION.fullmatch(p))])


def _caption(lines: list[str], at: int) -> str:
    """The words that name a block: the heading over it, or a line ending in a colon just above it."""
    for back in range(at - 1, max(-1, at - 4), -1):
        line = lines[back].strip()
        if not line:
            continue
        if heading := _HEADING.match(line):
            return _plain(heading.group(1))[:80]
        return _plain(line)[:80] if line.endswith(":") and len(line) <= 120 else ""
    return ""


def _strip_properties(lines: list[str]) -> int:
    """Where the note's own text starts: past a leading `---` properties block (data about the note, never in it)."""
    if lines and lines[0].strip() == "---":
        for n in range(1, min(len(lines), 60)):
            if lines[n].strip() == "---":
                return n + 1
    return 0


def _table(lines: list[str], at: int) -> tuple[dict, int]:
    head = _cells(lines[at])
    rows, end = [], at + 2
    while end < len(lines) and "|" in lines[end] and lines[end].strip():
        rows.append(_cells(lines[end]))
        end += 1
    return {"kind": "table", "title": _caption(lines, at), "head": head, "rows": rows, "passage": next((c for c in head if c), "")}, end


def _figure(lines: list[str], at: int, end: int) -> dict:
    body = [line.rstrip() for line in lines[at + 1:end] if line.strip()]
    found = _FIGURE_KIND.match(body[0]) if body else None
    return {"kind": "figure", "title": _caption(lines, at), "figure_kind": found.group(1) if found else "diagram",
            "lines": [line[:80] for line in body[:FIGURE_LINES]], "passage": ""}


def _checklist(lines: list[str], at: int) -> tuple[dict, int]:
    checks, end = [], at
    while end < len(lines) and (m := _CHECK.match(lines[end])):
        checks.append({"done": m.group(1) != " ", "text": _plain(m.group(2))[:120]})
        end += 1
    return {"kind": "checklist", "title": _caption(lines, at), "checks": checks, "passage": checks[0]["text"]}, end


def _links(line: str) -> list[dict]:
    out = [{"kind": "image", "title": _plain(_alt_name(alt))[:80], "src": src, "passage": ""} for alt, src in _IMAGE.findall(line)]
    out += [{"kind": "file", "title": _plain(name)[:80], "src": src, "passage": _plain(name)[:80]} for name, src in _FILE.findall(line)]
    return out


def extract(content: str) -> list[dict]:
    """Every table, picture, file, figure and checklist in a note's markdown, in reading order. Each is
    `{kind, index, anchor, label, title, passage, ...}`: `index` counts that kind from 1, `anchor` is
    "<kind>-<index>", and `passage` is the rendered words the note is opened at (reveal-targets.js)."""
    lines = str(content or "").splitlines()
    found: list[dict] = []
    n = _strip_properties(lines)
    while n < len(lines):
        line = lines[n]
        if fence := _FENCE.match(line):
            close = next((k for k in range(n + 1, len(lines)) if lines[k].strip().startswith(fence.group(1))), len(lines))
            if fence.group(2).lower() == "mermaid":
                found.append(_figure(lines, n, close))
            n = close + 1
            continue
        if "|" in line and n + 1 < len(lines) and _SEP.match(lines[n + 1]) and "|" in lines[n + 1]:
            table, n = _table(lines, n)
            found.append(table)
            continue
        if _CHECK.match(line):
            checklist, n = _checklist(lines, n)
            found.append(checklist)
            continue
        found.extend(_links(line))
        n += 1
    return _numbered(found)


def _numbered(found: list[dict]) -> list[dict]:
    seen: dict[str, int] = {}
    for item in found:
        seen[item["kind"]] = index = seen.get(item["kind"], 0) + 1
        item.update(index=index, anchor=f"{item['kind']}-{index}", label=f"{LABEL[item['kind']]} {index}")
    return found


def _attached(session: Session, entry_ids: list[int]) -> dict[int, list]:
    from tessellate.core.database import Attachment

    out: dict[int, list] = {}
    if entry_ids:
        for att in session.scalars(select(Attachment).where(Attachment.entry_id.in_(entry_ids)).order_by(Attachment.id)):
            out.setdefault(att.entry_id, []).append(att)
    return out


def note_items(content: str, attachments: list = ()) -> list[dict]:
    """A note's items: its markdown's, then each attached file the text does not already link."""
    items = extract(content)
    linked = {item.get("src") for item in items}
    extra = []
    for att in attachments:
        src = f"/files/{att.id}"
        if src not in linked:
            kind = "image" if (att.mime or "").startswith("image/") else "file"
            extra.append({"kind": kind, "title": (att.filename or "")[:80], "src": src, "passage": "" if kind == "image" else (att.filename or "")[:80]})
    if not extra:
        return items
    for item in items:
        item.pop("index", None)
    return _numbered([*items, *extra])


def _notes(session: Session, ids: list[int] | None = None) -> list:
    """The notes that may be read: never a private, deleted or board note."""
    from tessellate.core.database import Entry

    query = select(Entry).where(Entry.is_deleted == False, Entry.is_board == False, Entry.is_private == False)  # noqa: E712
    if ids is not None:
        query = query.where(Entry.id.in_(ids))
    return list(session.scalars(query.order_by(Entry.created_at.desc(), Entry.id.desc())))


def card(item: dict, note_id: int, note: str) -> dict:
    """One card's JSON: the item and the note it is in; a table trimmed to its head and first rows."""
    out = {k: v for k, v in item.items() if k != "rows"}
    if item["kind"] == "table":
        out.update(rows=item["rows"][:CARD_ROWS], row_count=len(item["rows"]))
    if item["kind"] == "checklist":
        out.update(checks=item["checks"][:CARD_CHECKS], total=len(item["checks"]), done=sum(c["done"] for c in item["checks"]))
    return {**out, "note_id": note_id, "note": note}


def found_card(kind: str, ident: int, title: str, src: str) -> dict:
    """A find hit that is a picture or a file, as the same card (L-chat-655): no note, so the Library id it opens from
    (`library_id`, reply-items.js `itemsOpen`) stands where `note_id` does."""
    return {"kind": kind, "title": (title or "")[:80], "src": src, "passage": "", "label": LABEL[kind], "anchor": f"{kind}-{ident}", "library_id": ident}


def panel(cards: list[dict]) -> dict:
    """The cards under an answer (reply-items.js `replyItemsPanel`)."""
    return {"type": "panel", "panel": "items", "items": cards[:CARDS_SHOWN]}


def _all_items(session: Session, ids: list[int] | None = None) -> list[tuple[object, list[dict]]]:
    notes = _notes(session, ids)
    if ids is not None:
        order = {i: n for n, i in enumerate(ids)}
        notes.sort(key=lambda e: order.get(e.id, len(order)))
    atts = _attached(session, [e.id for e in notes])
    return [(e, note_items(e.content or "", atts.get(e.id, []))) for e in notes]


def _cite(item: dict, entry) -> str:  # noqa: ANN001
    return f"{item['label']} in {activity._link('note', entry.id, activity._title_of(entry.content))}"


def quote_table(item: dict) -> str:
    """A table as markdown again, its head and up to `QUOTED_ROWS` rows, so the answer draws a real table."""
    width = len(item["head"])

    def row(cells: list[str]) -> str:
        cells = (cells + [""] * width)[:width]
        return "| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |"

    out = [row(item["head"]), "| " + " | ".join("---" for _ in range(width)) + " |", *(row(r) for r in item["rows"][:QUOTED_ROWS])]
    if len(item["rows"]) > QUOTED_ROWS:
        out.append(f"\nThe note has {len(item['rows']) - QUOTED_ROWS} more rows.")
    return "\n".join(out)


# The composer's asks ----------------------------------------------------------

_WORDS = {
    "table": r"tables?",
    "image": r"images?|pictures?|photos?|photographs?|screenshots?|pics?",
    "file": r"files?|attachments?|attached files?|pdfs?",
    "figure": r"figures?|mermaid(?: diagrams?| charts?)?|diagrams?|flowcharts?|charts?",
    "checklist": r"checklists?|check lists?|to-?do lists?|task lists?|tick lists?",
}
_ANY = "|".join(f"(?:{w})" for w in _WORDS.values())
_KIND = {kind: re.compile(rf"^(?:{w})$", re.I) for kind, w in _WORDS.items()}
_MINE = rf"(?P<kind>{_ANY})"
#: "show me my tables", "what checklists do I have", "list all my figures": every one, from every note.
_LIST = tuple(re.compile(rf"^{pattern}$", re.I) for pattern in (
    rf"(?:can you |please )*(?:show|list|give|get|find)(?: me)?(?: all)?(?: of)? (?:my|the) {_MINE}(?: in my notes)?",
    rf"(?:what|which) {_MINE} (?:do i have|have i (?:got|made|written))(?: in my notes)?",
    rf"(?:are there |do i have )?any {_MINE} in my notes",
))
#: "notes with images", "which notes have tables", "show me notes that have checklists".
_WITH = re.compile(
    rf"^(?:(?:show|list|find|give)(?: me)? |which |what |any )?(?:(?:my|the|all) )?notes? (?:that |which )?(?:with|have|has|having|containing|contain)"
    rf"(?: (?:a|an|any|some))? {_MINE}$", re.I)
#: "the table in Budget", "show me the pictures from the trip note", "what's the second table in Budget".
_IN = re.compile(
    rf"^(?:(?:show|give|get|find|open)(?: me)? |what(?:'s| is| are) )?(?:the |all the |all )?(?:(?P<nth>first|second|third|last|\d) )?{_MINE}"
    rf" (?:in|from|on|of) (?:the |my )?(?:note )?(?P<note>.+?)(?: note)?$", re.I)
#: "tables about the budget", "what files do I have about tax".
_ABOUT = re.compile(
    rf"^(?:(?:show|list|find|give)(?: me)? |what |which |any )?(?:my |the )?{_MINE} (?:do i have |have i got )?(?:about|on|for|mentioning) (?P<topic>.+)$", re.I)
_NTH = {"first": 1, "second": 2, "third": 3}
#: The kinds the Library and the Diagrams store list (`composer_kinds`, lane P: "my images", "list my diagrams",
#: "show my images about garden"); a note's own are asked "notes with" or "the diagram in <note>".
_LIBRARY_KINDS = {"image", "file"}
_STORE_WORDS = re.compile(r"^(?:images?|pictures?|photos?|diagrams?|charts?)$", re.I)


def kind_said(words: str) -> str | None:
    return next((kind for kind, rx in _KIND.items() if rx.match(words.strip())), None)


def _clean(typed: str) -> str:
    return " ".join(str(typed or "").replace("?", " ").replace("“", "").replace("”", "").split()).rstrip(".!")


_NOT_A_LIST = object()


def _listed(session: Session, text: str):  # noqa: ANN202
    """"Show me my tables": the listing, None when the Library's own readers answer, `_NOT_A_LIST` when the words are not this ask."""
    m = next((found for rx in _LIST if (found := rx.match(text))), None)
    kind = kind_said(m.group("kind") or "") if m else None
    if not kind or kind in _LIBRARY_KINDS:
        return _NOT_A_LIST
    if _STORE_WORDS.match(m.group("kind")):
        return None
    #: A checklist list is the kind question "which notes have checklists" (D22): said by note, and a none is left
    #: to the holding reader, which reads documents too.
    return _listing(session, kind, "", by_note=kind == "checklist", lent=kind == "checklist")


def answer(session: Session, typed: str) -> list[dict] | None:
    """The composer's answer to an ask about the items in notes, as events (words, then the cards), or None."""
    text = _clean(typed)
    if not text or len(text) > 160:
        return None
    if (listed := _listed(session, text)) is not _NOT_A_LIST:
        return listed
    if (m := _WITH.match(text)) and (kind := kind_said(m.group("kind"))):
        return _held(session, text, kind)
    if (m := _IN.match(text)) and (kind := kind_said(m.group("kind"))):
        return _in_note(session, kind, m.group("note"), m.group("nth"))
    if (m := _ABOUT.match(text)) and (kind := kind_said(m.group("kind"))) and not _STORE_WORDS.match(m.group("kind")):
        return _listing(session, kind, m.group("topic"), lent=kind in _LIBRARY_KINDS)
    return None


def _words(topic: str) -> list[str]:
    stop = {"the", "a", "an", "my", "of", "and", "about", "on", "for", "in"}
    return [w for w in re.findall(r"[\w'-]+", topic.lower()) if w not in stop and len(w) > 1]


def _mentions(entry, item: dict, words: list[str]) -> bool:  # noqa: ANN001
    said = " ".join([entry.content or "", item.get("title", ""), " ".join(item.get("head", []))]).lower()
    return all(re.search(rf"\b{re.escape(w)}", said) for w in words)


def _plural(kind: str, n: int) -> str:
    word = {"checklist": "checklist", "image": "picture"}.get(kind, kind)
    return f"{activity._n(n)} {word}{'' if n == 1 else 's'}"


def _of_kind(session: Session, kind: str, words: list[str]) -> list:
    return [(e, i) for e, items in _all_items(session) for i in items if i["kind"] == kind and (not words or _mentions(e, i, words))]


def _held(session: Session, text: str, kind: str) -> list[dict]:
    """"Notes with a table": composer_holding's words (notes and documents alike, lane NT), these items' cards under them."""
    from tessellate.ai import composer_holding

    said = composer_holding.answer(session, text)
    if said is None:  # a kind the holding reader does not read: "notes with files", "notes with figures"
        return _listing(session, kind, "", by_note=True)  # type: ignore[return-value]
    found = _of_kind(session, kind, [])
    return said + ([panel([card(i, e.id, activity._title_of(e.content)) for e, i in found])] if found else [])


def _listing(session: Session, kind: str, topic: str, by_note: bool = False, lent: bool = False) -> list[dict] | None:
    """The items of a kind, with cards; None for a none another reader says more fully (`lent`): a checklist list
    is the holding reader's (documents too), "files about X" the Library's (its own files too)."""
    words = _words(topic)
    found = _of_kind(session, kind, words)
    about = f" about {topic.strip()}" if words else ""
    if not found and lent:
        return None
    if not found:
        return [{"type": "answer", "delta": f"None of your notes has a {LABEL[kind].lower()}{about}."
                 if kind != "image" else f"None of your notes has a picture{about}."}]
    said = _by_note(kind, found) if by_note else _by_item(kind, found, about)
    if len(found) > CARDS_SHOWN:
        said += f" The cards show the first {activity._n(CARDS_SHOWN)}."
    return [{"type": "answer", "delta": said}, panel([card(i, e.id, activity._title_of(e.content)) for e, i in found])]


def _by_item(kind: str, found: list, about: str) -> str:
    notes = len({e.id for e, _ in found})
    in_notes = "one note" if notes == 1 else f"{activity._n(notes)} notes"
    return f"You have {_plural(kind, len(found))}{about} in {in_notes}: {realise.listed([_cite(i, e) for e, i in found[:CARDS_SHOWN]])}."


def _by_note(kind: str, found: list) -> str:
    entries = list({e.id: e for e, _ in found}.values())
    names = [activity._link("note", e.id, activity._title_of(e.content)) for e in entries]
    if len(entries) == 1:
        thing = f"a {_plural(kind, 1).split(' ', 1)[1]}" if len(found) == 1 else _plural(kind, len(found))
        lead = f"One note has {thing}: "
    else:
        lead = f"{activity._n(len(entries)).capitalize()} notes have {_plural(kind, 2).split(' ', 1)[1]}: "
    return lead + realise.listed(names[:CARDS_SHOWN]) + "."


def _named(session: Session, said: str) -> object | None:
    """The note a title names: the exact title, then one that starts with it, then one that holds every word."""
    from tessellate.core.database import Entry

    want = " ".join(said.lower().split())
    words = _words(said)
    if not words:
        return None
    rows = session.execute(select(Entry.id, Entry.content).where(
        Entry.is_deleted == False, Entry.is_board == False, Entry.is_private == False)).all()  # noqa: E712
    titled = [(i, activity._title_of(c).lower().strip("“”\"")) for i, c in rows]
    for test in (lambda t: t == want, lambda t: t.startswith(want), lambda t: all(re.search(rf"\b{re.escape(w)}", t) for w in words)):
        hit = next((i for i, t in titled if test(t)), None)
        if hit is not None:
            return session.get(Entry, hit)
    return None


def _in_note(session: Session, kind: str, said: str, nth: str | None) -> list[dict] | None:
    entry = _named(session, said)
    if entry is None:
        return None
    title = activity._title_of(entry.content)
    link = activity._link("note", entry.id, title)
    items = [i for i in note_items(entry.content or "", _attached(session, [entry.id]).get(entry.id, [])) if i["kind"] == kind]
    if not items:
        return [{"type": "answer", "delta": f"{link} has no {LABEL[kind].lower() if kind != 'image' else 'picture'} in it."}]
    if nth:
        pick = len(items) if nth.lower() == "last" else _NTH.get(nth.lower()) or int(nth)
        if not 1 <= pick <= len(items):
            return [{"type": "answer", "delta": f"{link} has only {_plural(kind, len(items))}."}]
        items = [items[pick - 1]]
    return [{"type": "answer", "delta": _quote_items(kind, items, link)}, panel([card(i, entry.id, title) for i in items])]


def _quote_items(kind: str, items: list[dict], link: str) -> str:
    """The items quoted in the answer itself: a table as a real table, a checklist as its ticks."""
    one = len(items) == 1
    lead = f"{items[0]['label']} in {link}" if one else f"{link} has {_plural(kind, len(items))}"
    if kind not in ("table", "checklist"):
        return lead + "."
    parts = [lead + (f", {items[0]['title']}:" if one and items[0]["title"] else ":")]
    for item in items[:2]:
        named = "" if one else f"**{item['label']}**{', ' + item['title'] if item['title'] else ''}\n\n"
        body = quote_table(item) if kind == "table" else "\n".join(
            f"- [{'x' if c['done'] else ' '}] {c['text']}" for c in item["checks"][:QUOTED_ROWS])
        parts.append((named if kind == "table" else "") + body)
    return "\n\n".join(parts)


# Any answer's citations -------------------------------------------------------

def _listed_whole(item: dict, low: str) -> bool:
    still = [c["text"].lower() in low for c in item["checks"] if not c["done"]]
    return len(still) > 1 and all(still)


def _quoted(item: dict, answer: str) -> bool:
    """The answer quotes the item: two of a table's cells, a checklist's line, a file's name, a picture's words. A
    checklist it lists to the last open line is not carded: the card said the same list again."""
    low = answer.lower()
    if item["kind"] == "table":
        cells = {c.lower() for row in item["rows"] for c in row if len(c) >= 3}
        return sum(1 for c in cells if c in low) >= 2
    if item["kind"] == "checklist":
        return any(len(c["text"]) >= 6 and c["text"].lower() in low for c in item["checks"]) and not _listed_whole(item, low)
    title = (item.get("title") or "").lower()
    return len(title) >= 4 and title in low


def asked_kinds(question: str) -> set[str]:
    words = re.findall(r"[a-z][a-z-]*(?: lists?| diagrams?)?", str(question or "").lower())
    return {k for w in words if (k := kind_said(w))}


def cited(session: Session, note_ids: list[int], question: str, answer: str) -> dict | None:
    """The cards for an answer's cited notes (model or composer alike): the items of a kind the question
    names, or the ones the answer quotes. None when there are none."""
    ids = list(dict.fromkeys(i for i in note_ids if isinstance(i, int)))[:8]
    if not ids:
        return None
    named = asked_kinds(question)
    cards = [card(i, e.id, activity._title_of(e.content)) for e, items in _all_items(session, ids)
             for i in items if i["kind"] in named or _quoted(i, answer or "")]
    return panel(cards) if cards else None


def is_code(file_type: str | None) -> bool:
    from tessellate.core import filetypes

    return filetypes.is_code(file_type)


def hit_kind(session: Session, hit) -> str:  # noqa: ANN001
    """The kind a hit is said as: a document that is a diagram, an upload that is a picture."""
    from tessellate.core.database import Attachment, Document

    if hit.kind == "document":
        doc = session.get(Document, hit.ref_id)
        return "diagram" if doc is not None and (doc.file_type or "") == "mmd" else "code" if doc is not None and is_code(doc.file_type) else "document"
    if hit.kind == "file":
        if hit.source == "media":
            return "image"
        att = session.get(Attachment, hit.ref_id)
        return "image" if att is not None and (att.mime or "").startswith("image/") else "file"
    return hit.kind


def hit_address(kind: str, hit) -> str:  # noqa: ANN001
    return activity.thing_address(kind, hit.source)
