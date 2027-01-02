"""Wiki links: the [[name]] readers, the resolve and rewrite passes, and the starter notes.

Moved whole out of `entry/manager.py` (audit K24, BK11), unchanged. It sits above `entry/manager.py` and `entry/manager_links.py` (it files links and edits notes), so they never import it back. Callers import these names from here.
"""

from __future__ import annotations

import re
from datetime import timedelta
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from tessellate.core import first_line
from tessellate.core.database import Entry, EntryLink, LIKE_ESCAPE, utcnow
from tessellate.core.note_marks import HEADING_MARK
from tessellate.repo.references import like_part
from tessellate.entry.manager import create_entry
from tessellate.entry.manager_links import create_link, delete_link
from tessellate.entry.manager_text import WIKI_LINK, wiki_target


#: A link names a long opening line by its first words.
LINK_NAME_CHARS = 60


def wiki_link_targets(content: str) -> list[str]:
    """The [[names]] mentioned in some text, de-duplicated, in order.

    A `[[Target|Shown]]` is named by its target, so `[[bread]]` and
    `[[Bread|loaf]]` are one name.
    """
    seen = {}
    for match in WIKI_LINK.finditer(content or ""):
        name = wiki_target(match.group(1))
        if name:
            seen.setdefault(name.lower(), name)
    return list(seen.values())


#: The order the screen reads notes in (`GET /entries`, so `resolveWikiTarget`): pinned, then newest.
SCREEN_ORDER = (Entry.pinned.desc(), Entry.created_at.desc(), Entry.id.desc())


def screen_rank(entry: Entry, content: str | None) -> tuple:
    """Which of two notes that only start with a name the screen opens: the greater. An opening line that starts
    with the words as written beats one behind a heading marker, then `SCREEN_ORDER`."""
    from tessellate.entry.properties import strip as strip_properties

    plain = not strip_properties(content or "").lstrip().startswith("#")
    return plain, bool(entry.pinned), entry.created_at, entry.id


def vault_matches(session: Session, wanted: str, deleted: bool = False) -> list[Entry]:
    """The imported notes whose file is called `wanted` (lower case), in `SCREEN_ORDER`."""
    #: **A vault's links name the file, not the first words.** An imported
    #: note carries the path it came from (`Entry.source_path`), and Obsidian
    #: writes `[[Roadmap]]` for `Projects/Roadmap.md`, so without this an
    #: imported vault resolves almost none of its own links, since the note's
    #: text starts with the heading the importer wrote, not with the name.
    #: Tried first and matched exactly: a file called "Index" should not lose
    #: to a note that merely opens with the word "index".
    #: Filtered in SQL rather than by loading every imported note: this runs
    #: once per `[[link]]` per save, and a real vault is thousands of files.
    #: The `LIKE` can over-match (`Roadmap.md` also matches `My Roadmap.md`),
    #: so the stem is checked exactly in Python below: the query narrows, it
    #: does not decide. A name containing `%` used to over-match far wider
    #: than that, matching any path at all; `like_escape` ends that, and the
    #: `escape=` beside it is what makes the escaped pattern mean anything.
    vault_clauses = []
    for suffix in (".md", ".markdown"):
        stem = like_part(wanted)
        vault_clauses.append(Entry.source_path.ilike(f"{stem}{suffix}", escape=LIKE_ESCAPE))
        vault_clauses.append(Entry.source_path.ilike(f"%/{stem}{suffix}", escape=LIKE_ESCAPE))
    found = session.scalars(
        select(Entry)
        .where(
            Entry.is_deleted == deleted,
            Entry.is_private == False,  # noqa: E712
            or_(*vault_clauses),
        )
        .order_by(*SCREEN_ORDER)
    ).all()
    return [entry for entry in found if _file_named(entry.source_path or "", wanted)]


def _file_named(path: str, wanted: str) -> bool:
    """By the file's name, or by its folder too: `[[Reading/Lighting]]`, as Obsidian writes when two files share one."""
    stem = re.sub(r"^[a-z]+:|\.(?:md|markdown)$", "", path.lower())
    return stem.rsplit("/", 1)[-1] == wanted or ("/" in wanted and f"/{stem}".endswith(f"/{wanted}"))


#: `[[board:12|Plan]]` or `[[map:12|Plan]]`, what the board picker writes (`BOARD_REF_PATTERN`, notes-list.js): one
#: by its id, so a renamed board keeps the link.
#: Only the browser read it, so a board named that way had no backlink and no line in the graph.
_BOARD_REF = re.compile(r"(?:board|whiteboard|map|mindmap)\s*:\s*(\d{1,18})")


def _note_of_heading(session: Session, wanted: str, deleted: bool) -> Entry | None:
    """`[[Note#Heading]]` links the note; the whole name was tried first ("C# notes")."""
    base = wanted.partition("#")[0].rstrip()
    return find_by_wiki_name(session, base, deleted) if base and base != wanted else None


def find_by_wiki_name(session: Session, name: str, deleted: bool = False) -> Entry | None:
    """The note a [[name]] refers to, or None (`deleted`: the one in the bin).

    Matched against the start of the note, because a note has no title, its
    opening words are what a person would call it. Read as the screen reads it
    (`resolveWikiTarget`, notes-list.js), so a stored link and a click agree: an
    exact opening beats a partial one, a board answers its exact name only, and
    among equals the first in `SCREEN_ORDER` wins.
    """
    wanted = wiki_target(name).lower().removesuffix(".canvas")  # Obsidian names a canvas, a board here, by its file
    if not wanted:
        return None
    if board := _BOARD_REF.fullmatch(wanted):
        found = session.get(Entry, int(board[1]))
        return found if found and found.is_board and found.is_deleted == deleted and not found.is_private else None
    for entry in vault_matches(session, wanted, deleted):
        return entry
    #: **A note that opens with a heading is named by the heading** (INBOX
    #: 517). Most notes start `# Name`, and matching the raw text against
    #: `name%` never saw past the `#`, so `[[Name]]` linked to nothing. The
    #: SQL narrows (raw start, or a heading marker then the name); the
    #: opening line with its marker stripped decides.
    escaped = like_part(wanted)
    candidates = session.scalars(
        select(Entry)
        .where(
            Entry.is_deleted == deleted,
            Entry.is_private == False,  # noqa: E712
            or_(
                Entry.content.ilike(f"{escaped}%", escape=LIKE_ESCAPE),
                Entry.content.ilike(f"#% {escaped}%", escape=LIKE_ESCAPE),
                # KG4: a note opening with properties; the name is after them.
                Entry.content.ilike(f"---%{escaped}%", escape=LIKE_ESCAPE),
            ),
        )
        .order_by(*SCREEN_ORDER)
    ).all()
    candidates = [e for e in candidates if wiki_opening(e.content).startswith(wanted)]
    if not candidates:
        return _note_of_heading(session, wanted, deleted)
    return _the_one_read(candidates, wanted)


def _the_one_read(candidates: list[Entry], wanted: str) -> Entry | None:
    """Of the notes and boards starting with `wanted`, in `SCREEN_ORDER`, the one a click opens."""
    exact = [e for e in candidates if wiki_opening(e.content) == wanted]
    if exact:  # its name, exactly: the whole opening line
        return next((e for e in exact if e.is_board), exact[0])
    #: `[[@Ada]]` is a person (`entry/people.py`), never the note that only starts "@Ada rang".
    notes = [] if wanted.startswith("@") else [e for e in candidates if not e.is_board]
    return max(notes, key=lambda e: screen_rank(e, e.content), default=None)



def find_linked(session: Session, names: list[str]) -> set[int]:
    """The ids `find_by_wiki_name` would answer for each of `names`, from one read of the notes: it asks twice or more
    per name, so ten links that name nothing cost 390 ms on 10,000 notes at every pause in the writing."""
    boards: set[int] = set()
    wanted: set[str] = set()
    for name in names:
        word = wiki_target(name).lower()
        if _BOARD_REF.fullmatch(word):
            found = find_by_wiki_name(session, word)
            boards |= {found.id} if found else set()
        elif word:
            wanted.add(word)
    return boards | _linked_among(session, wanted) if wanted else boards


def _linked_among(session: Session, wanted: set[str]) -> set[int]:
    """`find_linked`'s one read: a file of that name first, then the opening line, then the name before a `#`."""
    bases = {word: word.partition("#")[0].rstrip() or word for word in wanted}
    files, openings = _read_names(session, tuple(wanted | set(bases.values())))

    def one(word: str) -> int | None:
        if word in files:
            return files[word]
        found = _the_one_read(openings.get(word, []), word)
        return found.id if found else None

    return {found for word in wanted if (found := one(word) or one(bases[word]))}


def _read_names(session: Session, starts: tuple[str, ...]) -> tuple[dict[str, int], dict[str, list]]:
    """The imported files by name, and the notes opening with one of `starts`, each in `SCREEN_ORDER`."""
    rows = session.execute(
        select(Entry.id, Entry.pinned, Entry.created_at, Entry.is_board, Entry.content, Entry.source_path)
        .where(Entry.is_deleted == False, Entry.is_private == False)  # noqa: E712
        .order_by(*SCREEN_ORDER)
    )
    files: dict[str, int] = {}
    openings: dict[str, list] = {}
    for row in rows:
        stem = (row.source_path or "").rsplit("/", 1)[-1].lower()
        if stem.endswith((".md", ".markdown")):
            files.setdefault(stem.removesuffix(".md").removesuffix(".markdown"), row.id)
        opening = wiki_opening(row.content)
        if opening.startswith(starts):
            for start in filter(opening.startswith, starts):
                openings.setdefault(start, []).append(row)
    return files, openings


def wiki_opening(content: str | None) -> str:
    """`opening_name`, lower-cased: what a [[link]] is compared with."""
    return opening_name(content).lower()


def opening_name(content: str | None) -> str:
    """A note's name for [[links]] as written: its first line, heading marker
    stripped (after its properties block, KG4)."""
    from tessellate.entry.properties import strip as strip_properties

    first = first_line.of(strip_properties(content or ""))
    return HEADING_MARK.sub("", first).strip()


def name_to_link(session: Session, entry_id: int, content: str) -> str | None:
    """What to write between `[[` and `]]` to link this note: its opening words, or None when they name another note or cannot be
    written there."""
    name = opening_name(content)
    if len(name) > LINK_NAME_CHARS:
        name = name[:LINK_NAME_CHARS].rsplit(" ", 1)[0]
    if not name or any(mark in name for mark in "[]|#"):
        return None
    found = find_by_wiki_name(session, name)
    return name if found is not None and found.id == entry_id else None


def _already_reads(session: Session, holder: Entry, wanted: str) -> bool:
    """Whether a link `holder`'s text made already goes to a note `wanted` (lower case) is the start of."""
    targets = session.scalars(
        select(Entry)
        .join(EntryLink, EntryLink.target_entry_id == Entry.id)
        .where(EntryLink.source_entry_id == holder.id, EntryLink.origin == "wiki")
    )
    return any(wiki_opening(target.content).startswith(wanted) for target in targets)


def resolve_links_to(session: Session, entry: Entry) -> int:
    """Link the notes that already wrote `[[this note's name]]` (INBOX 517).

    A link is often written before the note it names; `sync_wiki_links` runs
    only on the note that holds the link, so without this such a link stayed
    unresolved until that other note happened to be saved again. The text is
    read as `sync_wiki_links` reads it: `[[Name|shown]]`, `[[Name#part]]` and
    the first words of a longer name are this note too. A shortened name that
    already goes to another note stays there until its own note is saved.
    """
    opening = wiki_opening(entry.content)
    if not opening:
        return 0
    #: The database narrows by the first two letters after `[[`; the names read out of the text decide.
    holders = session.scalars(
        select(Entry).where(
            Entry.is_deleted == False,  # noqa: E712
            Entry.id != entry.id,
            Entry.content.ilike(f"%[[{like_part(opening[:2])}%", escape=LIKE_ESCAPE),
        )
    ).all()
    goes_here: dict[str, bool] = {}
    made = 0
    for holder in holders:
        for name in (n.lower() for n in wiki_link_targets(holder.content)):
            words = name if opening.startswith(name) else name.partition("#")[0].rstrip()
            if not words or not opening.startswith(words):
                continue
            if name not in goes_here:
                goes_here[name] = find_by_wiki_name(session, name) is entry
            if not goes_here[name] or (words != opening and _already_reads(session, holder, words)):
                continue
            if create_link(session, holder, entry, origin="wiki"):
                made += 1
            break
    return made


def sync_wiki_links(session: Session, entry: Entry) -> list[str]:
    """Create links for the [[names]] in this note. Returns the unresolved ones.

    A [[name]] that matches nothing is left alone rather than reported as an
    error, you often write the link before the note it points at, and having
    that fail the save would be worse than useless.

    **And takes away the ones whose name left the text** (GRAPH_PLAN 518): a
    link this note's own `[[name]]` made (`origin == "wiki"`) whose target no
    name in the text resolves to any more. A link made any other way is never
    touched here.
    """
    unresolved = []
    named: set[int] = set()
    for name in wiki_link_targets(entry.content):
        target = find_by_wiki_name(session, name)
        if target is None or target.id == entry.id:
            if target is None:
                unresolved.append(name)
            continue
        named.add(target.id)
        create_link(session, entry, target, origin="wiki")
    stale = session.scalars(
        select(EntryLink).where(
            EntryLink.source_entry_id == entry.id,
            EntryLink.origin == "wiki",
            EntryLink.target_entry_id.not_in(named),
        )
    ).all()
    for link in stale:
        delete_link(session, link)
    return unresolved


# ROADMAP.md's onboarding item: "seeded example notes so the graph, timeline
# and dashboard have something to show before the first note exists". Content
# is deliberately about the app itself, a first-run tour that also
# demonstrates linking and categories, rather than generic placeholder text.
#: Each note's content deliberately opens with its own name verbatim, 
#: `find_by_wiki_name` resolves a [[link]] by matching the *start* of
#: another note's content (there's no separate title field), so this is
#: what makes the two real [[links]] below actually resolve.
_EXAMPLE_NOTES = [
    (
        "About Tessellate",
        ["welcome"],
        "Local-first, always: Tessellate keeps everything on this computer, "
        "notes, search, even the AI, if you point it at a local model. "
        "Nothing is sent anywhere unless you turn on something online, such as web search.",
        9,
    ),
    (
        "About Tessellate",
        ["welcome", "graph"],
        "Linking notes together: type [[Local-first, always]] and it "
        "becomes a real link. Press it, or see it drawn on the Graph tab. "
        "That's how a notebook here becomes a map instead of a pile.",
        7,
    ),
    (
        "About Tessellate",
        ["welcome", "ai"],
        "Try asking a question: open Ask your notes and try something like "
        "\"what's in my notebook about being local-first?\" The answer will "
        "point back to [[Local-first, always]] and show its reasoning.",
        5,
    ),
    (
        "Personal",
        ["example"],
        "A running shopping list: not every note has to be deep. Jot down "
        "a shopping list, a name you don't want to forget, a link to read "
        "later. This one just fills out a second category and a different "
        "day on the Timeline.",
        3,
    ),
    (
        "About Tessellate",
        ["welcome"],
        "Delete these whenever: these five notes are just here so the "
        "Graph, Timeline and Dashboard have something to show on a "
        "brand-new notebook. Filter the Library by the welcome tag and "
        "delete them any time. Nothing about them is special.",
        1,
    ),
]


def seed_example_notes(session: Session) -> int:
    """Create the starter notes above, oldest first so each [[link]] resolves
    against a target that already exists (`sync_wiki_links` only ever adds,
    never fails a save on an unresolved name, but an unresolved name here
    would just be a missed demonstration, not a bug).

    Refuses silently (returns 0) on a notebook that already has any note, 
    seeding is an onboarding offer, never something that could land on top of
    real work if this were ever called twice.
    """
    if session.scalar(select(func.count(Entry.id))) or 0:
        return 0
    now = utcnow()
    for category_name, tags, content, days_ago in _EXAMPLE_NOTES:
        entry = create_entry(
            session, content=content, category_name=category_name, tags=tags
        )
        entry.created_at = now - timedelta(days=days_ago)
        entry.updated_at = entry.created_at
        session.commit()
        sync_wiki_links(session, entry)
        session.commit()
    return len(_EXAMPLE_NOTES)
