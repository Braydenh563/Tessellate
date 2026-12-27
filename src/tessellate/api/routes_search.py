"""One search endpoint over the whole notebook (WORLD_CLASS_PLAN B3).

Every surface that searches had its own half of this: the Notes list filters
client-side by keyword, `/entries?semantic=true` ranks by cosine and returns
notes only, the Library filters its own arrays, and nothing at all looked
inside a document, a file's extracted text, a bookmark or a reminder. This is
the one call that answers "where did I write that", whatever it was written
in, and says why each answer is an answer.

Deliberately thin: the engine (`search/engine.py`) does the work and this
module turns a query string into its arguments and its `Hit`s into JSON. The
operators come off `search/query.py`, so `tag:`, `kind:`, `in:`, `before:`,
`after:`, `has:`, `is:`, `"quoted phrases"` and `-excluded` work here without
this file knowing any of them exist.
"""
from __future__ import annotations

import re
from collections import Counter
from functools import partial

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import typed_line
from tessellate.core import companion_events, deps
from tessellate.core.deps import get_session
from tessellate.search import engine, filed_rows, literal
from tessellate.search import code_literal
from tessellate.search import extras as search_extras
from tessellate.search import index as search_index
from tessellate.search import matched, nearest_title
from tessellate.search import query as search_query

router = APIRouter(prefix="/search", tags=["search"])


class WarmBody(BaseModel):
    q: str = Field(default="", max_length=search_query.QUESTION_CAP)


@router.post("/warm")
def warm(body: WarmBody, session: Session = Depends(get_session)) -> dict:
    """Speculative retrieval (WORLD_CLASS_PLAN H9): the Ask and chat boxes send
    their words on a typing pause, and the question's vector is made now, so
    Enter does not wait for the embedding model. `search_manager.warm`."""
    from tessellate.search import search_manager

    try:
        warmed = search_manager.warm(session, body.q.strip(), deps.get_embeddings())
    except Exception:  # noqa: BLE001  # a warm-up that fails costs the real search nothing
        warmed = False
    return {"warmed": warmed}

#: The most hits one call will return. A search box shows a page, not a
#: notebook; a caller that wants more is asking for a list, which
#: `/entries` already serves with its own paging.
MAX_LIMIT = 50

#: The deepest page one call will serve. The engine ranks a candidate pool of
#: `engine.CANDIDATE_DEPTH` rows, so a page past it could only ever be empty.
MAX_PAGE = 20


def _scope_of(entry_id: int | None, space: str) -> dict:
    ctx = {}
    if entry_id:
        ctx["entry_id"] = entry_id
    if space:
        ctx["space"] = space
    return ctx


def _with_typo_fix(session: Session, q: str, hits: list, ctx: dict, want: int, hybrid: bool, kinds: list[str]) -> tuple[list, str]:
    """The hits and the corrected query they are for ("" when `q` stands).

    **A typo gets the word it meant** (audit 2026-10-05, UX-04). Ask's
    `keyword_search` corrected "dentst" to "dentist" and these two boxes
    did not, so the same notebook answered a typo differently depending on
    where it was typed. Only when the query found nothing, and only to a
    word the notes actually hold, so a word that exists is never "fixed".
    The engine corrects a typo itself now (ARCH-07), so the hits can already
    be the corrected query's; the line still says so. `_corrected_query`
    only changes a word the notes do not hold, so a real word never shows
    as "corrected".
    """
    retry = _corrected_query(session, q) if q.strip() else ""
    #: The whole line's reading first, the composer's own (L-chat-3247): it splits "carservice" and reads "ykoto", which
    #: no one word near it does. Only for words that found nothing as typed, so a real word or half of one stands.
    read = _near_name(session, q, retry) if retry and (not hits or retry.lower() != q.lower()) else ""
    again = partial(engine.search, session, ctx=ctx or None, limit=want, hybrid=hybrid, kinds=kinds or None)
    if read and read.lower() != retry.lower() and (found := again(read)):
        return found, read
    #: Case is not a correction: "Asia travel" is not shown as "asia travel".
    if not retry or retry.lower() == q.lower():
        return hits, ""
    hits = hits or again(retry)
    return hits, (retry if hits else "")


def _typed(session: Session, q: str) -> search_query.Understood:
    return search_query.typed(filed_rows.take_properties(session, q, search_query.RESERVED)[0])


def _notices_for(session: Session, q: str, hits: list, kinds: list[str]) -> list[str]:
    asked = _typed(session, q)
    notices = [*_read_as(q, asked, hits, kinds), *asked.notices]
    if asked.filters["title"] and not hits:
        notices.append("No title says " + " or ".join(f"\u201c{value}\u201d" for value in asked.filters["title"]) + ".")
    return notices


def _read_as(q: str, asked: search_query.Understood, hits: list, kinds: list[str]) -> list[str]:
    """What the box took the first and last words for, where they were not searched for: a kind, a bare month."""
    said = []
    if hits and asked.kind_said and not kinds:
        said.append(f"Only {asked.kind_said}." if _of_the_kind_said(asked, hits) else f"No {asked.kind_said} say that, so this is everything.")
    if hits and asked.since and not asked.unsure and asked.when_phrase.lower() not in q.lower():
        said.append(f"Only from {asked.since:%B %Y}.")
    return said


def _of_the_kind_said(asked: search_query.Understood, hits: list) -> bool:
    return bool(asked.kind_said) and all(hit.kind in asked.filters["kind"] for hit in hits)


@router.get("")
def search(
    q: str = Query(default="", description="The query, operators included"),
    kind: str = Query(default="", description="Comma-separated kinds to search"),
    entry_id: int | None = Query(default=None, description="The note the person has open"),
    space: str = Query(default="", description="Limit to one space"),
    hybrid: bool = Query(default=True, description="False for keyword only"),
    limit: int = Query(default=20, ge=1, le=MAX_LIMIT),
    page: int = Query(default=1, ge=1, le=MAX_PAGE, description="1-based page of `limit` hits"),
    ids_only: bool = Query(default=False, description="Every note that holds the words, as ids, unranked"),
    near: bool = Query(default=False, description="With ids_only: when no note holds them, the words' slips put right"),
    session: Session = Depends(get_session),
) -> dict:
    """Hits with their three scores and their explanation, best first.

    `{"hits": [...], "counts": {...}, "query": "..."}`. The counts are what
    the index holds per kind, so an empty result can say *why* it is empty:
    "nothing matched" and "nothing of that kind is indexed yet" are different
    answers and a bare empty list renders them identically, the same
    reasoning `/entries/tensions` states for its own status field.
    """
    from tessellate.search import hit_facts, search_manager

    if ids_only:
        #: The Notes list's filter box (INBOX 1525): its rows hold a note's first characters, the
        #: notes table the rest. Literal, so before any reading of the question: `null` says the
        #: box names no term, and the list keeps its own answer.
        return _ids_of(session, q, near)
    #: Its ask and distinctive words, not the whole paste (audit 1031 AI9, INBOX 1528): a 20,000-character query took
    #: 2,233 ms to search, and the finder's box can be pasted into.
    q = search_manager.clip_query(session, q)
    asked = [part.strip() for part in kind.split(",") if part.strip()]
    kinds = [part for part in asked if part in search_index.KINDS]
    #: The kinds the index does not hold (spaces, saved searches, templates, study sets, meetings): read when asked
    #: (L-general-183). A filter naming only those leaves the index out.
    ctx = _scope_of(entry_id, space)
    #: Paged by ranking deeper and slicing: one more than the page asks for,
    #: so `more` is known without a count of the whole notebook.
    want = page * limit + 1
    index_off = bool(asked) and not kinds
    #: One ranking gives the page and the count of all it could reach (L-general-797).
    hits, reach = (
        ([], lambda: 0)
        if index_off
        else engine.search_with_reach(session, q, ctx=ctx or None, limit=want, reach=MAX_LIMIT * MAX_PAGE, hybrid=hybrid, kinds=kinds or None)
    )
    hits, corrected = _with_typo_fix(session, q, hits, ctx, want, hybrid, kinds)
    extras = _beyond_index(session, q, asked, space, hits)
    notices = _notices_for(session, q, [*hits, *extras] if kinds else hits, asked)
    nearest = _first_page_said(session, q, hits, page, kinds, space)
    more = len(hits) > page * limit
    capped = _is_floor(page, more, reach)
    #: Past the pool the ranking read, every match is counted as the other pages count it (L-general-10653); what is
    #: listed stays the pool, best first. Only then: a rarer word's ranking already holds every match.
    whole = _whole_count(session, q, kinds, extras) if capped and not space else None
    found = {
        "query": q,
        #: How many answer the query, so the count reads "30 of 152" rather than the page's 30
        #: (L-ui-modernisation-330). Counted by ranking to the deepest page, and only on page 1
        #: when there is a next page; null when the later pages are being read.
        "total": _page_total(page, more, len(hits), len(extras), lambda: _deep_total(reach)),
        #: The total is a floor when the ranking filled its candidate pool (L-search-10650).
        "capped": capped,
        #: How many things hold the words, listed here or not: the Library's and the Timeline's `everywhere`.
        "everywhere": sum(whole.values()) + len(extras) if whole else None,
        #: Said beside the results: a filter nothing answers, and a `title:`
        #: nothing is called (audit 1029 N4, N16).
        "notices": notices,
        #: The query the hits are for when it is not `query`: the view says
        #: "Showing results for ..." rather than letting a typo look matched.
        "corrected": corrected,
        #: The title nearest a query that found nothing, for "Maybe you mean" (`search/nearest_title`).
        "nearest": nearest,
        #: Nothing in the dates asked for: the date's own words, and the query without them when that finds something.
        "undated": _dated_out(session, q, ctx, kinds, any((page > 1, index_off, hits, extras))),
        "hits": _merged(_with_categories(session, hits[(page - 1) * limit : page * limit]), extras if page == 1 else []),
        "page": page,
        "limit": limit,
        "more": more,
        "counts": engine.index_counts(session),
        #: What this search found per kind, every kind present: a query with no hits says zero
        #: everywhere, where `counts` (the index's size) reads as matches (L-general-132).
        "found": _found_per_kind(
            [*hits, *extras], (*search_index.KINDS, *search_extras.EXTRA_KINDS),
            whole or (reach.by_kind() if more and page == 1 and hasattr(reach, "by_kind") else None),
        ),
    }
    session.info.pop(hit_facts.SPACE_NAMES, None)  # read for this search only: a later rename in the session is seen
    return found


def _beyond_index(session: Session, q: str, kinds: list[str], space: str, hits: list) -> list[dict]:
    """The hits of the kinds the index does not hold."""
    read = _typed(session, q)
    about, wanted = q, kinds
    if read.kind_said and not kinds:
        #: "meetings about the boiler" is the meetings alone; a kind that found nothing is every kind, about the same thing.
        about, wanted = read.subject, _kind_only(read) if _of_the_kind_said(read, hits) else []
    #: One-letter and symbol queries reach no word of the index: the code files are read for the characters (L-documents-296).
    return [*search_extras.find(session, deps.get_config(), about, wanted, space), *code_literal.find(session, q, kinds, space)]


def _kind_only(read: search_query.Understood) -> list[str]:
    return ["meeting"] if "meeting" in read.filters["tag"] else read.filters["kind"]


def _first_page_said(session: Session, q: str, hits: list, page: int, kinds: list[str], space: str) -> dict | None:
    """A first page's side effects and its "Maybe you mean": the desk companion hears a search happened, and a search
    that found nothing names the nearest title, if one is near (L-general-189)."""
    if page != 1 or not q.strip():
        return None
    companion_events.searched(bool(hits))  # a kind and a time for the desk companion: not the query, not a hit (W31)
    return nearest_title.nearest(session, q, kinds, space) if not hits and '"' not in q else None


def _dated_out(session: Session, q: str, ctx: dict, kinds: list[str], answered: bool) -> dict | None:
    """What an empty search was held to a date for: the words as typed ("last week") and the same query without them,
    when that finds something. Asked of the same engine with the same scope, so it never hints at what a search hides."""
    asked = None if answered else _typed(session, q)
    if asked is None or (asked.since is None and asked.until is None):
        return None
    bare = search_query.undated(q, asked)
    found = bool(bare) and _in_here(bare, engine.search(session, bare, ctx=ctx or None, limit=5, kinds=kinds or None))
    return {"when": asked.when_phrase, "query": bare if found else "", "only": not bare}


def _in_here(q: str, hits: list) -> bool:
    """Whether the hits hold the words as typed: the offer says they are in here, which a word near in meaning
    ("budget" for "insurance") or a corrected spelling does not make true. As in the search, some of the words
    are enough. A search by tag or kind alone has none."""
    terms = search_query.search_terms(search_query.typed(q).subject, numbers=True)
    if not terms or not hits:
        return bool(hits)
    return any(matched.Finder(terms).first(f"{hit.title}\n{hit.snippet}") >= 0 for hit in hits)


def _page_total(page: int, more: bool, shown: int, extra: int, deep) -> int | None:  # noqa: ANN001
    """The count the finder says ("30 of 152"): every hit the deepest page reaches plus the extra kinds, on page 1 only."""
    if page != 1:
        return None
    return (deep() if more else shown) + extra


def _is_floor(page: int, more: bool, reach) -> bool:  # noqa: ANN001
    """Whether page 1's total is "at least": the ranking filled its candidate pool (L-search-10650)."""
    return page == 1 and more and getattr(reach, "capped", False)


def _whole_count(session: Session, q: str, kinds: list[str], extras: list[dict]) -> dict[str, int]:
    """Every match per kind; a note shown as its meeting is counted as the meeting."""
    meetings = {hit["id"] for hit in extras if hit["kind"] == "meeting"}
    held = (key for key in engine.matches(session, q).keys if not (key[0] == "note" and key[2] in meetings))
    return dict(Counter(kind for kind, _source, _ref in held if not kinds or kind in kinds))


def _merged(page_hits: list[dict], extras: list[dict]) -> list[dict]:
    """The page's hits with the extra kinds' among them by score; a note that is a meeting shows once, as the meeting."""
    if not extras:
        return page_hits
    meetings = {hit["id"] for hit in extras if hit["kind"] == "meeting"}
    kept = [hit for hit in page_hits if not (hit["kind"] == "note" and hit["id"] in meetings)]
    return sorted([*kept, *extras], key=lambda hit: -hit["score"])


def _found_per_kind(hits: list, kinds, deep: dict[str, int] | None = None) -> dict[str, int]:
    """Hits per kind. `deep`: the whole ranking's count per kind when the page is not all of it (L-chat-1605); the
    extra kinds are always counted whole, so they are read from `hits` either way."""
    found = dict.fromkeys(kinds, 0)
    if deep:
        found.update({kind: n for kind, n in deep.items() if kind in found})
        hits = [hit for hit in hits if (hit.get("kind") if isinstance(hit, dict) else getattr(hit, "kind", None)) not in deep]
    for hit in hits:
        kind = hit.get("kind") if isinstance(hit, dict) else getattr(hit, "kind", None)
        if kind in found:
            found[kind] += 1
    return found


def _deep_total(reach) -> int:  # noqa: ANN001
    """Every hit the deepest page can reach, for the finder's "30 of 152": counted from the ranking the page came
    from, never by searching again."""
    return reach()


def _with_categories(session: Session, hits: list) -> list[dict]:
    """The page's hits as JSON, each with the name of the category its note is
    filed under (`null` for anything that is not a note), one query for the
    page: a Group by category in Find anything needs it (INBOX 1332)."""
    from tessellate.repo import categories as categories_repo
    from tessellate.search import hit_facts

    ids = [hit.ref_id for hit in hits if hit.kind == "note"]
    names = categories_repo.names_by_entry(session, ids)
    rows = [{**hit.as_dict(), "category": names.get(hit.ref_id) if hit.kind == "note" else None} for hit in hits]
    #: Where it lives, what it is, a thumbnail (L-general-178, 179).
    return hit_facts.decorate(session, rows)


_PLAIN_WORD = re.compile(r"[^\W\d_][\w'-]*")


def _corrected_query(session: Session, q: str) -> str:
    """`q` with each plain word swapped for the nearest word in the notes.

    Operators (`tag:x`, `-word`, quoted phrases) are left as typed: a filter
    is a statement, not a guess, and correcting one would change what it
    says. The correction itself is `search_manager._corrected_terms`, the
    one Ask uses, so the three boxes agree on what a typo finds.
    """
    from tessellate.search import search_manager

    if '"' in q:
        return q
    #: "Reminders about" names a kind; it is not a word to look for in the notes.
    if lead := search_query.kind_lead(q):
        return lead + _corrected_query(session, q[len(lead):])
    tokens = q.split()
    #: The words the search itself matches on: "last-writer-wins" is three, and read as one it was "corrected" to "last".
    words = list(dict.fromkeys(word for token in tokens if _PLAIN_WORD.fullmatch(token) for word in search_query.search_terms(token)))
    if not words:
        return q
    fixed = dict(zip(words, search_manager._corrected_terms(session, words), strict=True))  # noqa: SLF001
    #: Only a word the notes did not hold is swapped, and the others keep their own spelling
    #: ("Harbor" stays "Harbor"): the box said "corrected" for a query nothing had changed.
    #: A short word with a capital is a name, one letter from dozens: "Theo" is not a note's "tho".
    names = {token.lower() for token in tokens if len(token) < 5 and token[0].isupper()}
    swapped = {word: other for word, other in fixed.items() if other != word and word not in names}
    return " ".join(
        re.sub(r"\w+", lambda m: swapped.get(m.group().lower(), m.group()), token) if _PLAIN_WORD.fullmatch(token) else token
        for token in tokens
    )


def _ids_of(session: Session, q: str, near: bool) -> dict:
    """The notes that hold the words, and with `near` the words' reading when no note does."""
    ids = literal.match_ids(session, q)
    read = _near_name(session, q) if near and ids == [] else ""
    return {"query": q, "ids": literal.match_ids(session, read) if read else ids, "read": read}


def _as_notes_say(session: Session, typed: list[str], near: list[str], read: list[str]) -> str:
    """`read`, word for word, with the note's word `near` for one no note holds: "lisst" is a note's "lists", not "list"."""
    from tessellate.search import search_manager

    if not len(typed) == len(near) == len(read):
        return " ".join(read)
    apart = [w.lower() for t, n, w in zip(typed, near, read, strict=True) if n not in (t, w)]
    held = search_manager.nearest_words(session, apart)
    return " ".join(n if w.lower() in apart and held.get(w.lower()) != w.lower() else w for w, n in zip(read, near, strict=True))


def _near_name(session: Session, q: str, corrected: str = "") -> str:
    """`q`, a name typed at an "@", a "[[" or a note picker, with its slips put right, or "" when it stands: the
    reading the composer and the search box have (`typed_line`), so no menu keeps a speller of its own.
    `corrected` is `_corrected_query` of `q` where the caller has it: a mistyped search read the same word again twice."""
    if not all(map(_PLAIN_WORD.fullmatch, q.split())):
        return ""
    corrected = corrected or _corrected_query(session, q)
    line = typed_line.read(q, session).line
    read = corrected if line == q else _corrected_query(session, line)
    read = _as_notes_say(session, q.split(), corrected.split(), read.split())
    return "" if read.lower() == q.lower() else read


@router.get("/stats")
def stats(session: Session = Depends(get_session)) -> dict:
    """What the engine has to work with: index rows per kind, vectors held,
    and the weights the ranking used. The Settings page and a session report
    both want this, and neither should have to guess at it."""
    return engine.stats(session)
