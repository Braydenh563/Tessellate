"""Which notes a question is about, and the missing and offer lines (split out of composer_digest_lines, L-world-class-914)."""

from __future__ import annotations

import functools
import re
from collections import Counter
from datetime import date
from tessellate.core.lazyre import lazy_compile
from tessellate.ai.composer_chips import is_routine
from tessellate.ai import (
    composer,
    composer_ask, composer_chip_subject, composer_frame,
    composer_likeness,
    composer_slots, composer_verbuse,
    realise,
    recognise as recogniser, when as when_words,
)
from tessellate.ai.composer_lists import clean
from tessellate.ai.composer_digest_sentences import (
    CONTEXT_TAGS, FACETS, Fact, PHRASES, _DAYS_PLURAL, _ASKING, _NAMES, _Out, _STILL_TO,
    _TODAY, _VERBS, _VIEWS, _fragment, _spans, _stems, _title_capitals, _titled_names, 
)
from tessellate.ai.composer_digest_words import _dictionary, _verb_led
from tessellate.ai.composer_digest_gist import _on_subject
from tessellate.ai.composer_notime import _TIME_VALUE



#: "when did I start learning Spanish": the start asks for a day, it is not a
#: word the note must hold (a streak note says "42 days in a row").
_BEGINNING = _stems("start begin first")


def _subject(question: str) -> list[str]:
    stems = [st for st in (composer._stem(t) for t in composer.subject_terms(clean(question))) if st not in _ASKING()]
    return [st for st in stems if st not in _BEGINNING()] if _WHEN_DID.match(clean(question)) else stems


def _pool(v: composer.NoteView) -> set[str]:
    """Every word a note holds: its text, its title and where it is filed."""
    return v.words | v.title_words | v.filed_words


def _in_named(named: list[composer.NoteView], stems: list[str]) -> list[composer.NoteView]:
    """"python in Pets": the category's notes that hold the subject, when
    the subject is more than the category's own name (B9's chip)."""
    rest = [st for st in stems if not composer._holds(st, set(composer._words(str(named[0].note.get("category") or ""))))]
    held = [v for v in named if rest and any(composer._holds(st, _pool(v)) for st in rest)]
    return held or named


def _named_in(q: str, views: list[composer.NoteView]) -> list[composer.NoteView]:
    """The notes whose category the (lower-cased) question names."""
    return [v for v in views if str(v.note.get("category") or "").strip() and str(v.note.get("category")).lower() in q and not _used_as_verb(q, str(v.note.get("category")).lower())]


#: "where does Tom work", "do I run": the category's word after an auxiliary,
#: at most two words on, is the verb of the question, not the category (audit 1031 C1).
_AUX_BEFORE = r"(?:does|do|did|doesn't|didn't|don't|can|could|will|would|should|to|might|must)\s+(?:\w+\s+){0,2}"


def _used_as_verb(q: str, category: str) -> bool:
    return " " not in category and bool(re.search(rf"\b{_AUX_BEFORE}{re.escape(category)}(?:\s+\w+){{0,2}}\s*[?.!]*$", q.strip()))


def _unanswerable(stems: list[str], views: list[composer.NoteView]) -> bool:
    """"the weather on Mars": a subject word no note holds is a question
    the notes cannot answer, and the composer says which word is missing."""
    everywhere = set().union(*(_pool(v) for v in views))
    return any(st not in _VERBS() and not composer._holds(st, everywhere) for st in stems)


def _said_as_typed(view: composer.NoteView, said: re.Pattern, stems: set[str]) -> bool:
    """Whether a note says the plural noun as typed. A title that names the
    activity ("Shopping") is "shops" as typed; "Booked flights" is not "books" (R3-9)."""
    note = view.note
    text = " ".join(str(note.get(k) or "") for k in ("content", "title", "category")) + " " + " ".join(map(str, note.get("tags") or []))
    return bool(said.search(text)) or any(w.lower().endswith("ing") and composer._stem(w.lower()) in stems for w in re.findall(r"[A-Za-z]+", view.title))  # noqa: SLF001


def _typed_first(members: list[composer.NoteView], question: str) -> list[composer.NoteView]:
    """"books" is the notes that say "book" or "books", before the ones that
    only say "booked" (the stemmer folds all three; audit 1031 C8). Only a
    plural noun asks this, and only when some member says it as typed. A note
    filed under the word ("running" for "runs") and not saying it as typed is
    about it however it says it, and leads: "what are my runs" read only "you run functions" (L-chat-489)."""
    plural = [t for t in composer.subject_terms(clean(question)) if len(t) > 3 and t.endswith("s") and not t.endswith(("ss", "us", "is"))]
    if not plural or len(members) < 2:
        return members
    said = re.compile(r"\b(?:" + "|".join(re.escape(w) for t in plural for w in (t, t[:-1])) + r")\b", re.I)
    stems = {composer._stem(t) for t in plural}  # noqa: SLF001
    typed = [v for v in members if _said_as_typed(v, said, stems)]
    return _filed_over(members, stems, typed) or typed or members


def _filed_over(members: list, stems: set, typed: list) -> list:
    """The notes filed under the word, when none of them says it as typed:
    notes that say "Atlas" keep their recency order (L-chat-489)."""
    filed = [v for v in members if stems & set(getattr(v, "filed_words", ()) or ())]
    return [] if {v.id for v in filed} & {v.id for v in typed} else filed


def _acting(members: list[composer.NoteView], question: str) -> list[composer.NoteView]:
    """"When did I bake banana bread" is the note with a sentence that says the
    whole doing, not the recipe that shares its words across sentences (audit
    1031 C16); the members stay when no sentence says it all."""
    if len(members) < 2 or not _WHEN_DID.match(clean(question)):
        return members
    stems = [st for st in _subject(question) if st not in _VERBS()] + [st for st in _subject(question) if st in _VERBS()]
    if len(stems) < 2:
        return members
    said = [v for v in members if any(all(composer._holds(st, set(s.words)) for st in stems) for s in v.sentences)]
    return said or members


_JOINED = lazy_compile(r"\b([\w'-]+)\s+(?:and|&|or)\s+([\w'-]+)\b", re.I)


def joined(question: str, stems: list[str]) -> bool:
    """"classes and study notes" names two topics, so a note on either is on it (L-chat-308: only the one
    note holding both words was said, of eleven)."""
    return any(composer._stem(a) in stems and composer._stem(b) in stems for a, b in _JOINED.findall(clean(question).lower()))


def _members(question: str, views: list[composer.NoteView], *, either: bool = False) -> list[composer.NoteView]:
    """The notes the question is about: a category it names, else the notes
    that hold most of its words (in the text, the title or the tags); with
    `either`, every note holding one of two topics joined by "and"."""
    q = clean(question).lower()
    stems = _subject(question)
    named = _named_in(q, views)
    if named:
        return _in_named(named, stems)
    if not stems:
        return []
    #: A doing word ("buy", "get") says what is wanted, not which note: "what
    #: should I buy for my sister" is about the sister, not the note that has
    #: "buy a capo" in it. A note must hold a word that names something (when
    #: the question has one); the doing words then count with the rest.
    scored = _scored_members(stems, views)
    aside = composer_likeness.set_aside([v for _, v in scored], question)
    scored = [(h, v) for h, v in scored if v.id not in aside] or scored
    scored = composer_verbuse.drop(list(composer.subject_terms(clean(question))), scored, lambda v: str(v.note.get("content") or ""))
    if not scored or _unanswerable(stems, views):
        return []
    best = max(h for h, _ in scored)
    need = 1 if either and joined(question, stems) else best if best >= 2 else 1
    held = _not_in_passing([v for h, v in scored if h >= need], stems)
    return _acting(_typed_first(held, question), question)


def _not_in_passing(members: list, stems: list[str]) -> list:
    """Beside a note on the subject, a document that only mentions it is not one of the things about it: a long
    checklist that says "mouse" once was counted with the note about the mouse (2026-12-24). A document stays
    when its title, filing, a heading or a table's column holds the subject, or a tenth of its sentences do; alone,
    it is still read."""
    if not any(kind_of(v) == "note" for v in members):
        return members

    def about(v) -> bool:  # noqa: ANN001
        if kind_of(v) == "note" or any(composer._holds(st, v.title_words | v.filed_words) for st in stems):  # noqa: SLF001
            return True
        heads = re.findall(r"(?m)^\s{0,3}#{1,6}[ \t]+(\S.*)$", str(v.note.get("content") or ""))
        if any(composer._holds(st, set(composer._words(" ".join([*heads, *v.table_head])))) for st in stems):  # noqa: SLF001
            return True
        said = sum(any(composer._holds(st, set(s.words)) for st in stems) for s in v.sentences)  # noqa: SLF001
        return said * 10 >= len(v.sentences)

    return [v for v in members if about(v)]


@functools.lru_cache(maxsize=1)
def _NEIGHBOURS() -> frozenset[str]:  # noqa: N802
    """The stems whose synonym group is a set of different things of one kind, not one thing said twice."""
    return frozenset(composer._stem(w) for w in ("cat", "dog", "bird", "fish", "kitten", "puppy", "pet", "animal", "boiler", "heater", "radiator"))  # noqa: SLF001


def _spelled(named: list[str], views: list[composer.NoteView]) -> list[composer.NoteView]:
    """The notes that write a naming word itself, for the groups of neighbours only: "shop" and "buy" are one thing."""
    return [v for v in views if any(st in _pool(v) for st in named)] if any(st in _NEIGHBOURS() for st in named) else []


#: What a question asks of its subject, not a subject itself.
@functools.lru_cache(maxsize=1)
def _asked_property() -> frozenset[str]:
    """Built at first use: stemming loads the spelling-variant table, which the route warm thread must not pay at import."""
    return frozenset(composer._stem(w) for w in ("name", "number", "address", "phone", "email", "password"))  # noqa: SLF001


def _scored_members(stems: list[str], views: list[composer.NoteView]) -> list[tuple[int, composer.NoteView]]:
    """Each note holding a naming word of the question, with how many of its words it holds."""
    named = [st for st in stems if st not in _VERBS()] or stems
    #: "the vet's name" asks for the vet's note: a note holding only "name" is no note about the vet (L-chat-1575).
    named = [st for st in named if st not in _asked_property()] or named
    #: A synonym is a neighbour, not the thing: with notes that write the word itself, a note that only
    #: shares a synonym group with it ("cat" and "fish", "boiler" and "radiator") is not about it (W7 B6).
    spelled = _spelled(named, views)
    return [
        (hits, v) for v in spelled or views
        if any(composer._holds(st, _pool(v)) for st in named) and (hits := sum(1 for st in stems if composer._holds(st, _pool(v))))
    ]


def _shared_tags(members: list[composer.NoteView]) -> list[str]:
    """The tags most of the notes carry, commonest first (a joke's or quote's own tag is not a topic)."""
    tags: dict[str, int] = {}
    for v in members:
        for t in {str(t).lower().strip("#") for t in (v.note.get("tags") or [])}:
            tags[t] = tags.get(t, 0) + 1
    return [t for t, n in sorted(tags.items(), key=lambda kv: -kv[1]) if n >= max(2, len(members) * 3 // 4) and t not in CONTEXT_TAGS]


def _named_category(q: str, members: list[composer.NoteView]) -> str:
    """The first member's category that the question names, or empty. "&" and
    "and" are one word: "courses and study" names "Courses & Study" (INBOX 1665)."""
    def plain(text: str) -> str:
        return " ".join(re.sub(r"\s*&\s*", " and ", text.lower()).split())

    asked = plain(q)
    return next((str(v.note.get("category")) for v in members if v.note.get("category") and plain(str(v.note["category"])) in asked), "")


#: "the plan for December", "my gifts for Mum": a thing for something, both
#: halves the topic (composer-subject-1029.md item 2: "about December" lost
#: the plan). The determiner is needed: "what did I buy for Mum" is about Mum.
_OWNED_FOR = lazy_compile(r"\b(the|my|our)\s+([a-z][\w'-]*)\s+for\s+(.+?)\s*\??$", re.I)


def _topic_owned(q: str) -> str:
    found = _OWNED_FOR.search(q)
    if not found or found[2].lower() in composer_ask._ASKING_WORDS:  # noqa: SLF001
        return ""
    rest = recogniser.without_windows(found[3]).strip(" ,")
    if not rest:
        return ""
    owner = "your" if found[1].lower() == "my" else found[1].lower()
    rest = re.sub(r"^(?:my|the)\s+", "", rest)
    return f"{owner} {found[2]} for {rest}"


def _topic_typed(typed: "re.Match[str] | None") -> str:
    """The subject after "about/on/for", as typed, without a time window."""
    if not typed:
        return ""
    #: "for next month" is a time, not a topic (1324).
    #: "my" goes; "the" stays, said as typed: "three notes about the Lisbon trip", not "about Lisbon trip".
    said = re.sub(r"^my\s+", "", recogniser.without_windows(typed.group(1))).strip(" ,")
    #: Fillers and asides off its end, and the person's "my" said back as "your" ("eating your homework", INBOX 1705).
    return re.sub(r"\bmy\b", "your", composer_ask._TRAILERS.sub("", said)).strip(" ,")  # noqa: SLF001


def _topic_sides(q: str) -> str:
    """"compare the Porto and Lisbon notes": about Porto and Lisbon, as typed,
    not "porto lisbon" (1324)."""
    sides = composer.compare_sides(q)
    return " and ".join(re.sub(r"^(?:my|the|our)\s+", "", side, flags=re.I) for side in sides) if sides else ""


def _always_capital(word: str, text: str) -> bool:
    """Every time the notes write `word` it has a capital, and more than once."""
    found = re.findall(rf"\b{re.escape(word)}\b", text, re.I)
    return len(found) > 1 and all(w[:1].isupper() for w in found)


def _as_written(topic: str, members: list[composer.NoteView]) -> str:
    """The topic with each name in the capitals the notes write it in:
    "lisbon" typed small is "Lisbon" (C1: "two notes about lisbon")."""
    article = re.match(r"(?:the|my|our) (?=\S)", topic)
    if article and topic.islower():  # "the car" keeps its article small: "The Car" never (L-chat-1662)
        return article.group(0) + _name_case(topic[article.end():], members)
    return _name_case(topic, members)


def _name_case(topic: str, members: list[composer.NoteView]) -> str:
    #: A name: a word not in the dictionary ("lisbon") or one a title writes
    #: with a capital ("atlas"); "social" in "Complete Social Skills" is neither.
    text = " ".join(f"{v.title} " + " ".join(s.text for s in v.sentences) for v in members)
    #: Or a dictionary word the notes write as a place ("moving to Lisbon"):
    #: "what about lisbon" is answered as a topic, so it no longer takes the
    #: who shape's capital (audit 1029 C15 residue).
    placed = {w.lower() for w in re.findall(r"\b(?:to|in|from|at|near|visit|visiting|visited)\s+([A-Z][a-z'-]+)", text)}
    #: A dictionary word capitalised inside a sentence ("Learn Portuguese
    #: before Lisbon") is a name too when the notes never write it small;
    #: `cased` checks that last part (2026-10-30: "three notes about lisbon").
    names = {w for w in _NAMES.get() if w not in _dictionary() or w in placed or _always_capital(w, text)} | _title_capitals() | _titled_names()
    whole = re.search(rf"\b{re.escape(topic)}\b", text, re.I) if " " in topic.strip() else None
    if whole and topic.islower() and re.search(r"\s[A-Z]", whole.group(0)) and any(w in names for w in topic.split()):
        #: "project atlas" is "Project Atlas", as the notes write it.
        return whole.group(0)

    def cased(m: re.Match) -> str:
        word = m.group(0)
        if not word.islower() or word not in names or re.search(rf"\b{re.escape(word)}\b", text):
            #: A word the notes also write small ("social") is not a name.
            return word
        found = re.search(rf"\b{re.escape(word)}\b", text, re.I)
        return found.group(0) if found and found.group(0)[:1].isupper() else word

    return re.sub(r"[A-Za-z][\w'-]*", cased, topic)


def _topic(question: str, members: list[composer.NoteView]) -> str:
    """What the notes are about, in the person's word (a name in the notes'
    capitals): the tag they share, or the subject as typed."""
    said = _as_written(composer_chip_subject.numbered(_topic_said(question, members), members), members)
    #: "about owe Sam 20" reads as broken: "owe" is never a noun, so it is said "owing".
    return re.sub(r"^owes?\b", "owing", said, flags=re.I)


#: "how has my sourdough gone over time": the course words are the frame, not the topic (L-chat-993).
_COURSE_WORDS = lazy_compile(r"\s+(?:gone|changed|developed|progressed|come along)\b|\s+over time\b", re.I)


def _topic_said(question: str, members: list[composer.NoteView]) -> str:
    q = _COURSE_WORDS.sub("", clean(question))
    shared = _shared_tags(members)
    typed = re.search(r"\b(?:about|on|for|regarding|in)\s+(.+?)\s*[?.!]*$", q, re.I)
    category = _named_category(q, members)
    if category and shared:
        #: "social connections", tagged social: the category as typed, not
        #: its first word (INBOX 1301 D5); "Courses & Study" tagged uni: uni.
        return category.lower() if shared[0] in category.lower().split() else shared[0]
    said = (not typed and _topic_sides(q)) or _topic_owned(q) or _topic_typed(typed)
    if said:
        return said
    terms = composer.subject_terms(q)
    if shared and (not terms or shared[0] in " ".join(terms)):
        return shared[0]
    return _terms_as_typed(q, terms) or (shared[0] if shared else "this")


def _terms_as_typed(q: str, terms: list[str]) -> str:
    """The subject's words with the "and" or comma the person put between them: "classes and study", never
    "classes study" (L-chat-308)."""
    if len(terms) < 2:
        return " ".join(terms)
    joined = re.search(r"\b" + r"(?:\s*,\s*|\s+(?:and|&|or)\s+|\s*,\s*(?:and|or)\s+)".join(re.escape(x) for x in terms) + r"\b", q, re.I)
    return joined.group(0).lower() if joined else " ".join(terms)


#: A note that is weighing a purchase, not one with a price in it (audit 1031 C20).
_PLAN_ASK = lazy_compile(r"\b(?:plan|plans|planning|itinerary)\b", re.I)


_WEIGHING = lazy_compile(r"\blooking at an? new\b|\bleaning towards\b|\bdeciding between\b", re.I)


def _missing(members: list[composer.NoteView], asked: str | None = None) -> str:
    """What a topic the person asked about lacks. Only a topic the question
    itself names has gaps worth saying: rent in a budget note is no
    "purchase" and a dentist note holding "essay" no "study" (audit 1031
    C20). `asked` None is the open category, where the notes are the topic."""
    text = " ".join(s.text for v in members for s in v.sentences)
    #: A gap is checked against every record the search matched, not only the notes said: "Nothing yet on
    #: assessments" over a matched note about the final assignment was false (L-chat-308).
    matched = " ".join([text, *(s.text for v in _VIEWS.get() or () for s in v.sentences)])
    for name, topic, facets in FACETS:
        #: The question names the topic, asks for a plan ("what's the plan
        #: for Lisbon": a plan has the gaps its topic lists), or (a purchase
        #: only) the notes say they are weighing one: "what is there about a
        #: gaming mouse" holds a note that is looking at a new one, and its
        #: gap is where to buy it.
        if _off_topic(name, topic, asked, text):
            continue
        if len(topic.findall(text)) >= 2 or (len(members) == 1 and topic.search(text)):
            absent = [name for name, cue in facets if not cue.search(matched)]
            return PHRASES["nothing_yet"].format(facets=" or ".join(absent[:2])) if absent else ""
    return ""


def _off_topic(name: str, topic, asked: str | None, text: str) -> bool:  # noqa: ANN001
    """Whether the question is not about this facet list's topic."""
    return asked is not None and not topic.search(asked) and not _PLAN_ASK.search(asked) and not (name == "purchase" and _WEIGHING.search(text))


#: A question about what is open or due, where any to-do is on topic.
_ABOUT_TASKS = lazy_compile(r"\b(?:to ?do|left|remaining|outstanding|need|should|must|due|deadline|homework|tasks?|remind\w*)\b", re.I)


_ABOUT_TIME = lazy_compile(r"\b(?:when|what (?:day|time|date))\b", re.I)


def _on_topic(action: str, asked: str) -> bool:
    """Whether a to-do is what the question is about: it asks what is open or
    due, or asks when something happens that the to-do names ("when is the
    tutor meeting" offers "ask the tutor on Thursday"). A definition
    ("what is the Krebs cycle") offers nothing, even beside a to-do on it."""
    if _ABOUT_TASKS.search(asked):
        return True
    if not _ABOUT_TIME.search(asked):
        return False
    words = {composer._stem(w) for w in re.findall(r"[a-z]{4,}", action.lower())}
    return bool(words & {composer._stem(w) for w in re.findall(r"[a-z]{4,}", asked.lower())})


def _answered(out: _Out, facts: list[Fact]) -> list[Fact]:
    """The facts from the notes the answer cites. An offer is a next step on
    what was just said, so a to-do from a note that is not in the answer
    ("Remind you to buy a capo?" under an answer about a sister, audit 1029
    C4) is never a candidate. With no rows yet, every fact stands."""
    cited = {r["note_id"] for r in out.rows}
    if not cited:
        return facts
    return [f for f in facts if f.view.note.get("source_id", f.view.id) in cited]


def _open_actions(facts: list[Fact]) -> list[str]:
    """The to-dos the facts hold that are unticked: a checklist line a later
    note records as done is not (second eye F15)."""
    views = _VIEWS.get()
    return [
        _asked_about(_still_ahead(a, f.view.written), f.body)
        for f in facts
        if (a := _task_of(f)) and _on_subject(f.view, f.body) and not composer_slots.recorded_later(views, f.view, f.sentence)
    ]


def _offer(facts: list[Fact], asked: str | None = None) -> dict | None:
    """One thing to do next, from the notes' own to-dos: the one with a day
    first ("ask the tutor on Thursday"), then something still to book. With
    `asked`, only a to-do the question is about (`_on_topic`)."""
    #: A day in a to-do is the note's day ("ask the tutor on Thursday",
    #: written 4 August, was 6 August): one gone by is not offered for this
    #: Thursday (the owner, 2026-10-11: relative time resolved everywhere).
    actions = _open_actions(facts)
    if asked is not None:
        actions = [a for a in actions if _on_topic(a, asked)]
    actions.sort(key=lambda a: not any(s.kind in ("date", "datetime") for s in _spans(a, None)))
    if not actions:
        for f in facts:
            still = _STILL_TO.search(f.sentence.text)
            if still and (asked is None or _on_topic(f"{still.group(2)} {still.group(1)}", asked)):
                actions.append(f"{still.group(2).lower()} the {still.group(1).lower()}")
    #: "Remind you to passport?", "Remind you to tom to draft ...": an offer
    #: is only for a to-do that starts with a verb (C3).
    actions = [a for a in actions if _verb_led(a)]
    if not actions:
        return None
    action = realise.shift_person(actions[0])
    action = _fragment(action, _NAMES.get())
    return {"kind": "reminder", "label": PHRASES["remind"].format(action=action), "text": action[0].upper() + action[1:]}


#: With the date a weekday is pinned to, when it carries one ("on Thursday 6
#: August", `_pin_weekdays`): the two go together.
_ON_DAY = lazy_compile(r"(?<!\s)\s+on\s+((?:mon|tues|wednes|thurs|fri|satur|sun)day)\b(?:\s\d{1,2}\s[A-Za-z]+(?:\s\d{4})?)?", re.I)


#: What makes an instruction a task rather than advice: a thing or person
#: it is about ("the tutor", "my passport", "Daniel") or a day or number.
_SPECIFIC_CASED = lazy_compile(r"(?<=\s)[A-Z][a-z]+")


def _task_of(f: Fact) -> str:
    """The to-do a fact states, or "". An open checkbox is one; an
    instruction in prose is one only when it names what it is about: "ask
    the tutor on Thursday" is a task, the advice sentence in the social-skills
    guide of `tests/fixtures/gold_answers.json` is not (INBOX 1301 D5: it was
    offered as a reminder)."""
    if f.sentence.kind == "task":
        return "" if f.sentence.done else f.body
    if not f.action:
        return ""
    rest = f.action.split(" ", 1)[1] if " " in f.action else ""
    #: A day is the recogniser's to read (tests/test_one_reader.py).
    specific = re.search(r"\b(?:the|my|your|our|this|next)\b|\d", rest, re.I) or recogniser.looks_dated(rest)
    return f.action if specific or _SPECIFIC_CASED.search(" " + rest) else ""


def _still_ahead(action: str, written: date | None) -> str:
    """`action` without its day when that day, read from the day the note
    was written, has gone by."""
    m = _ON_DAY.search(action)
    today = _TODAY.get()
    if not m or not written or not today:
        return action
    found = when_words.span(m.group(1).lower(), written, "future")
    if found and found[0] < today:
        return (action[: m.start()] + action[m.end():]).strip()
    return action


_STUCK = lazy_compile(r"\b(?:shaky|stuck|confused|unsure|lost) (?:on|with|about) ([^,;.]+)", re.I)


def _asked_about(action: str, body: str) -> str:
    """"ask the tutor", from a line "still shaky on big O", is "ask the
    tutor about big O": what to ask is in the note beside it."""
    stuck = _STUCK.search(body)
    if not stuck or not re.match(r"ask\b", action, re.I) or " about " in action:
        return action
    m = _ON_DAY.search(action)
    at = m.start() if m else len(action)
    return f"{action[:at]} about {stuck.group(1).strip()}{action[at:]}"


def _count(n: int, noun: str = "note") -> str:
    return realise.count_noun(n, noun)


def count_of(members, n: int | None = None) -> str:  # noqa: ANN001
    """"two notes", or "one note and one document" when the members are of more than one kind: a document is never
    counted as a note (lane NT). `n` above the members read (a cut pool) counts the rest as notes."""
    from tessellate.ai import composer_holding

    kinds = [kind_of(v) for v in members]
    n = len(kinds) if n is None else n
    if all(k == "note" for k in kinds):
        return _count(n)
    return composer_holding.count_kinds(kinds + ["note"] * max(0, n - len(kinds)))


def kind_of(view) -> str:  # noqa: ANN001
    return getattr(view, "kind", "note") or "note"


def linked(view, name: str) -> str:  # noqa: ANN001
    """The name as the composer's link to its note or document (`activity._link`): every answer names one as a link
    (lane NT: "The other is Test table note" was plain text)."""
    from tessellate.ai import activity

    return activity._link(kind_of(view), view.note.get("source_id", view.id), name)  # noqa: SLF001


def untold(members, rows: list[dict]) -> list:  # noqa: ANN001
    """The members no row tells yet, by kind and own id: document 1 is not note 1 (lane NT: "The other is" named
    the document a line above had told)."""
    told = {(r.get("kind") or "note", r["note_id"]) for r in rows}
    return [v for v in members if (kind_of(v), v.note.get("source_id", v.id)) not in told]


_IT_HAS = lazy_compile(r"^it has ", re.I)


def with_antecedent(said: str, view, above: list[str], heading_said) -> str:  # noqa: ANN001
    """"It has four sections: ..." opening a line names its note or document first, linked, unless a line above
    already named it (lane NT: the line's "It" had nothing to point back at)."""
    if not _IT_HAS.match(said):
        return said
    name = composer_frame.short_name(view.note, heading_said)
    if any(name.lower() in line.lower() for line in above):
        return said
    return linked(view, name[:1].upper() + name[1:]) + said[2:]


#: "when did I buy that gaming mouse": one thing that happened, asked for
#: its day, against "when are my uni days" (a habit, said as its days).
_WHEN_DID = lazy_compile(r"^\s*when (?:did|was|were|have|had|do i|i)\b", re.I)


_FIGURE_ITEM = re.compile(r"^[A-Za-z][A-Za-z ]{0,30} [$£€]?\d[\d,.]*\.?$")


def said_whole(out, lead, rest: list, your_note, row) -> bool:  # noqa: ANN001
    """A note that is one line of figure items ("Rent 1800. Groceries 380.
    Eating out 90."), every item found, said whole as its line, never its
    first item as the lead and the rest as "Also" (L-chat-489)."""
    view = lead.view
    said = view.sentences
    held = {f.sentence.key for f in (lead, *rest) if f.view.id == view.id}
    if len(said) < 2 or held != {s.key for s in said} or not all(_FIGURE_ITEM.match(s.text.strip()) for s in said):
        return False
    line = str(view.note.get("content") or "")[said[0].start:said[-1].end]
    if "\n" in line:
        return False
    name = your_note(view)
    out.lines.append(f"{name[:1].upper()}{name[1:]} says: {line}")
    out.rows.append(row(line, lead))
    return True


#: "what are my runs": every note of a plural thing, never the one the ranking put first (L-chat-626).
_EACH = lazy_compile(r"^\W*(?:what|which)\s+(?:are|were)\s+(?:all\s+)?my\s+([a-z]{3,}(?<![su])s)\W*$", re.I)


def wants_each(question: str) -> bool:
    """A bare "what are my <plural>" asks for each of them, as "all my jokes" asks for all."""
    from tessellate.ai import composer_jokes

    return bool(_EACH.match(question or "")) or composer_jokes.wants_all(question)


def off_label(out, lead, rest: list, row) -> list:  # noqa: ANN001
    """A sentence of its own after the lead's labelled one ("Newton's second law: force equals
    mass times acceleration. Momentum is conserved ...") is the note's next thing, not the
    label's: said plainly, never "**Newton's second law:** Momentum ..." (L-chat-625). A
    fragment under a label ("Pros: more time. Less stress.") keeps it. Returns the facts left."""
    if not lead.label:
        return rest
    kept = []
    for fact in rest:
        body = fact.body.strip()
        if fact.label == lead.label and fact.view.id == lead.view.id and body[:1].isupper() and composer_frame._FINITE.search(f" {body}"):  # noqa: SLF001
            line = body if body[-1:] in ".!?" else f"{body}."
            out.lines.append(line)
            out.rows.append(row(line, fact))
        else:
            kept.append(fact)
    return kept


#: "when is Jonas moving" over "Jonas climbs ... on Thursdays, ... is moving to Berlin in June": the weekdays are
#: another clause's habit; the clause with the asked verb answers (L-chat-623).
_WEEKDAYS_SAID = lazy_compile(r"\b(?:mon|tues|wednes|thurs|fri|satur|sun)days\b", re.I)
_ASK_FILLER = frozenset({"when", "does", "will", "would", "should", "have", "going", "there"})


def asked_clause(question: str, body: str, label: str = "") -> str | None:
    """The sentence a "when" ask is answered by, when its asked verb sits in a clause of its own with no habit's weekdays."""
    from tessellate.ai.composer_ask import _stem

    #: "Jonas: climbs at ...": the label is who the clauses are about.
    lead = re.match(r"^\s*([A-Z][a-z]+)\b", body) or re.fullmatch(r"\s*([A-Z][a-z]+)\s*", label or "")
    #: The person named leads every clause; only the asked verb picks one.
    asked = {_stem(w) for w in re.findall(r"\b[a-z]{4,}\b", question.lower()) if w not in _ASK_FILLER and (not lead or w != lead.group(1).lower())}
    clauses = re.split(r",\s*(?:and\s+)?|;\s*|\s+and\s+(?=(?:is|was|will|has)\b)", body.strip().rstrip("."))
    hits = [c for c in clauses if asked & {_stem(w) for w in re.findall(r"[a-z]+", c.lower())}]
    if not lead or len(hits) != 1 or _WEEKDAYS_SAID.search(hits[0]) or hits[0] == clauses[0]:
        return None
    return f"{lead.group(1)} {hits[0].strip()}"


def habit_or_clause(lead: Fact, question: str) -> tuple[Fact, re.Match | None]:
    """The habit's weekdays a "when" lead says, or None and the clause that answers the asked verb instead."""
    if re.match(r"\s*(?:at )?what time\b", question or "", re.I):  # the hour is asked, so the days alone ("Sundays") are no answer
        return lead, None
    days = _DAYS_PLURAL.search(lead.body)
    #: A habit is weekdays in the plural or more than one ("Tuesdays",
    #: "Monday and Thursday"); "moved to Friday" is one day, said with its
    #: date (composer-1031, item 4).
    habit = days and len(re.findall(r"day", days.group(0), re.I)) + bool(re.search(r"days\b", days.group(0), re.I)) > 1
    if habit and (clause := asked_clause(clean(question), lead.body, lead.label)):
        return Fact(lead.view, lead.sentence, lead.label, clause, lead.action), None
    #: With the hour that follows them: "Wednesdays at 5pm" answers when, "Wednesdays" is half of it.
    return lead, _DAYS_AT.match(lead.body, days.start()) if habit else None


_HOUR = rf"(?:{_TIME_VALUE.pattern.removeprefix('(?i)')})"
_DAYS_AT = lazy_compile(rf"{_DAYS_PLURAL.pattern}(?:\s*(?:at|from|@)\s*{_HOUR}(?:\s*(?:to|until|till|-|\u2013)\s*{_HOUR})?)?", re.I)


def named_members(asked: str, views: list) -> list:
    """The notes of the category the question names ("summarise my fitness notes" over a Fitness note and a
    Courses & Study note that says fitness): the named category is the subject, so the notes of the other are
    not counted in it. All of `views` when none is named or none is in it (L-chat-654)."""
    q = clean(asked).lower()
    found = {c for v in views if (c := str(v.note.get("category") or "").strip()) and c.lower() != "uncategorised"
             and re.search(rf"(?<!\w){re.escape(c.lower())}s?(?!\w)", q)}
    if not found:
        return views
    name = max(found, key=len)
    return [v for v in views if str(v.note.get("category") or "").strip() == name]


def leading_category(views: list) -> str:
    """The category most of `views` are in; "" when two tie, since the first of two equal categories is the
    counter's accident, not the notes' subject (L-chat-654)."""
    ranked = Counter(str(v.note.get("category") or "") for v in views).most_common(2)
    return "" if len(ranked) > 1 and ranked[0][1] == ranked[1][1] else ranked[0][0]


#: Here, not in composer_digest_lines (which re-exports it), so only_one_line
#: reads it without a lazy import back into lines (test_complexity's cycle rule).
def asks_for_a_topic(question: str) -> bool:
    """False for a request or an act ("I want to edit my pasta note", "can I
    open the pasta note"): "so far this is your only note on it" claims a
    topic's coverage, and a request has no topic (INBOX 1649)."""
    from tessellate.ai import intent

    return not re.match(rf"\s*{intent._REQUEST_FRAME}\b", question or "", re.IGNORECASE)


def is_the_only_one(question: str) -> bool:
    """The question names a topic, and at most one of the notes read holds it."""
    return asks_for_a_topic(question) and len(_scored_members(_subject(question), _VIEWS.get())) <= 1


def only_one_line(question: str) -> str:
    """The "only note" closing, or "". With several notes read the Sources footer counts them all, so
    "your only note on it" contradicts it (the owner, 2026-12-13), and "of the notes I read, just the one mentions
    that" after a right answer reads as a doubt of it (audit 1222): nothing is said then."""
    return PHRASES["only_note"] if len(_VIEWS.get()) <= 1 and is_the_only_one(question) else ""


_DECISION_ASK = lazy_compile(r"\b(?:decid\w*|chose|choose|choice|pick\w*|settle\w*|going with|landed|plans?|plan(?:ned|ning)|conclu\w+|verdict|outcome|result|agree\w*)\b", re.I)


def say_routine(out, lead, today, second_person, from_source, row) -> bool:  # noqa: ANN001
    """"I play golf Saturday at 9am" is a routine: said as written, never
    resolved to a day gone or a day ahead (L-chat-752)."""
    if not is_routine(lead.body):
        return False
    said = second_person(lead.body.strip().rstrip("."))
    out.lines.append(from_source(lead.view, said[:1].upper() + said[1:], today))
    out.rows.append(row(said, lead))
    return True


def unasked_decision(rest: list, question: str) -> list:
    """A decision line under an answer that was not about a decision ("what do
    I owe Tom") is another question's answer (L-chat-753)."""
    return [f for f in rest if f.label != "Where you landed" or _DECISION_ASK.search(question)]
