"""Which questions the tables answer in the chat, and which the composer answers better (L-chat-3660).

`chat_extra.table_events` reads a question as one about the notebook's own rows. It then asks here
whether a table is the better answer: a subject's notes are found by what they say as well as by
their tag, and a day's plan is of the dates in the notes and not only of reminders."""

from __future__ import annotations

import re

from tessellate.ai import composer_links, query_answer, query_say, question_noise, recognise, set_summary

_RECAP = re.compile(r"\bwhat(?:'d| did| have| had|'ve|s)? i\b|\bwhat was i\b", re.I)
_NOTES_SAID = re.compile(r"\b(?:notes?|entry|entries|pages?)\b", re.I)
_DUE = re.compile(r"\bdue\b|\boverdue\b", re.I)
_OF_THOSE = re.compile(r"\b(?:of|which|only|just) (?:those|these|them)\b", re.I)
_COMPARED = re.compile(r"\W*(?:please |can you )?compare\b", re.I)
_FINISHED = re.compile(r"\bwhat (?:have i|did i|i)\b.*\b(?:finish(?:ed)?|completed?|ticked|done)\b", re.I)
_WHEN_LAST = re.compile(r"\bwhen did i last\b", re.I)
_LINK_OR_LIST = re.compile(r"\b(?:with|have|has|having|contain(?:s|ing)?) (?:an? |any )?(?:links?|checklists?)\b", re.I)
_IN_A_PLACE = re.compile(r"\b(?:in|under|from) \w+\W*$", re.I)
_A_FIGURE = re.compile(r"\W*(?:what(?:'s| is|s)? (?:the |my )?)?(?:average|mean|median|total|sum of|how many .+ (?:are|do|does|have|has|will) )", re.I)

_TOWARD = re.compile(r"\btowards? (?:my|the|our) (?:\S+ ){0,3}(?:goal|target)\b", re.I)
_ABOUT_WHAT = re.compile(r"\bwhat\b.*\b(?:writ\w+|wrote|taking notes|noting)\b.*\babout(?: (?:lately|recently|most(?:ly)?))?\W*$", re.I)
_THIS_ONE = re.compile(r"\b(?:it|this(?: note)?|that(?: note)?|this one|that one)\W*$", re.I)



def says_what_is_missing(question: str, unread: query_answer.Unread) -> bool:
    """A tag that is not there is said, and so is a field nothing here has where a figure was asked for: the older
    readers count something else then ("how many characters are in my longest note": "You have 37 notes")."""
    if _TOWARD.search(question):  # the target and what counts towards it are both written in the notes
        return False
    return unread.why == "value" or unread.why == "field" and _no_such_figure(question, unread)


def _no_such_figure(question: str, unread: query_answer.Unread) -> bool:
    """The word not read is the thing to be counted: "how many characters are in it", and not "how many old notes"."""
    what = re.escape(unread.words[0]) if unread.words else ""
    return bool(what and _A_FIGURE.match(question) and re.search(rf"\b(?:how many|average|mean|median|total|sum of) (?:number of )?{what}\b(?! (?:notes?|entries)\b)|\b(?:have|has|with|without|no) (?:an? |the |any )?{what}\b", question, re.I))


_HOW_MANY = re.compile(r"\bhow many\b", re.I)


def _told_of_one(said: query_say.Said, question: str) -> bool:
    """A board's words and boxes, what a note has left to do and what links to it, are read by the readers that know a card from a drawing."""
    if said.plan.kind == "board":
        return said.plan.tells == ("cards",) and not said.found.rows[0].get("cards")
    if said.plan.kind == "note" and said.plan.tells == ("links",):
        #: The composer says the first few with their reasons; how many there are, and every one of a long list, only the table says.
        return not _HOW_MANY.search(question) and len(said.found.rows[0].get("links") or ()) <= composer_links.LINKS_MAX
    return said.plan.kind == "note" and said.plan.tells == ("left",)


_TITLE = re.compile(r"\b(?:titled?|called|headings?)\b", re.I)


def _a_name_it_holds(said: query_say.Said, question: str) -> bool:
    """ "What is the vet's name": the name the note holds, and not what the note is called."""
    return bool({"title", "name"} & set(said.plan.tells)) and not _TITLE.search(question)


def _kind_is_named(kind: query_answer.query_kinds.Kind, question: str) -> bool:
    words = (*kind.called, *(w for part in kind.parts for w in part.called))
    if re.search("|".join(rf"\b{re.escape(w)}\b" for w in words), question, re.I):
        return True
    #: "hw many remiders have i finished": named, and misspelt.
    return any(question_noise.nearest(w, set(words), english=False) for w in re.findall(r"[a-z]{6,}", question.lower()))


def _whats_due(said: query_say.Said, question: str) -> bool:
    """ "What's due tomorrow", which names no reminder: the notes hold dates too. "Do I have anything overdue" is yes or no."""
    if said.plan.asks_any and said.found and said.found.total:
        return False
    return said.plan.kind == "reminder" and bool(_DUE.search(question)) and not _OF_THOSE.search(question) and not _kind_is_named(query_answer.query_kinds.KINDS["reminder"], question)


def _named_by_what_was_done(said: query_say.Said, question: str) -> bool:
    """ "What have I finished", "compare November and October", which name no reminder and no note: the composer reads
    the lists ticked in the notes, and the figures the two notes hold."""
    ticked = said.plan.kind == "reminder" and ("done", "true") in {(c.key, c.op) for c in said.plan.conds}
    asked = ticked or _FINISHED.search(question) if said.plan.kind == "reminder" else _COMPARED.match(question)
    return bool(asked) and not _kind_is_named(query_answer.query_kinds.KINDS[said.plan.kind], question)


def _last_written(said: query_say.Said, question: str) -> bool:
    """ "What did I write most recently", "when did I last write about Harbor": what it says, and not only which it is."""
    plan = said.plan
    if _WHEN_LAST.search(question) and plan.kind == "note" and plan.conds:
        return True
    return plan.kind == "note" and (plan.sort, plan.limit) == ("created_at", 1) and not plan.conds and bool(_RECAP.search(question)) and not _NOTES_SAID.search(question)


def _all_that_is_open(said: query_say.Said, _question: str) -> bool:
    """Every open reminder, which the composer leads with the late ones."""
    plan = said.plan
    shaped = plan.agg or plan.sort or plan.group or plan.part or plan.limit
    return plan.kind == "reminder" and not shaped and all(c.key == "done" and c.op == "false" for c in plan.conds)


def _any_today(said: query_say.Said, _question: str) -> bool:
    """ "Do I have any reminders today": the composer tells the late ones with today's."""
    plan = said.plan
    return plan.kind == "reminder" and plan.asks_any and {c.said for c in plan.conds} == {"open", "due today"}


def _birthday_not_kept(said: query_say.Said) -> bool:
    """A contact with no birthday, which a note may give."""
    return said.plan.kind == "contact" and said.plan.tells == ("birthday",) and not said.found.rows[0].get("birthday")


def _none_kept_as_one(said: query_say.Said, _question: str) -> bool:
    """No goal, meeting or birthday is kept as one, and the notes may hold them."""
    plan = said.plan
    if said.found and said.found.total:
        return False
    if plan.kind == "reminder" and (plan.part or any(c.said == "overdue" for c in plan.conds)) or plan.kind == "contact" and {"birthday", "next_birthday"} & {plan.sort, *(c.key for c in plan.conds)}:
        return True
    if any(c.key != "done" for c in plan.conds):
        return False
    return plan.part is not None if plan.kind == "reminder" else plan.kind == "goal" and (plan.part is not None or not plan.group)


def _links_of_a_note(said: query_say.Said, question: str) -> bool:
    """ "What links to it", "what is linked to the dentist note": the composer says why each one is linked."""
    plan = said.plan
    return plan.kind == "link" and not (plan.agg or plan.sort or plan.group) and bool(plan.conds or _THIS_ONE.search(question))


def _what_they_are_about(said: query_say.Said, question: str) -> bool:
    """ "What have I been writing about" asks for the subjects, and not for the rows."""
    return said.plan.kind == "note" and not said.plan.conds and bool(_ABOUT_WHAT.search(question))


def _an_empty_sum(said: query_say.Said, _question: str) -> bool:
    """No recording is as asked, so its length is none: the notes may say how long the thing took."""
    return said.plan.kind == "recording" and said.plan.agg == "sum" and not said.value and bool(said.plan.conds)


def _newest_on_a_subject(said: query_say.Said, _question: str) -> bool:
    plan = said.plan
    return plan.kind == "note" and not (plan.group or plan.agg) and bool(plan.limit) and plan.sort == "created_at" and bool(plan.conds) and all(c.op == "says" for c in plan.conds)


def _notes_on_a_subject(said: query_say.Said, question: str) -> bool | None:
    """ "My baking notes": by what they say too, and none of them tagged is not none. None where it is no such question."""
    plan = said.plan
    if plan.kind != "note" or plan.group or len(plan.conds) != 1 or plan.conds[0].key not in set_summary.SUBJECT or plan.conds[0].op != "is":
        return None
    if plan.agg == "count" or not said.found.total:
        return not said.value
    if plan.agg or plan.conds[0].key == "space":
        return False
    return not plan.sort or plan.sort == "created_at" and not _IN_A_PLACE.search(question)


def _on_what_they_say(plan: query_answer.query_read.Plan) -> bool:
    """ "My notes about Lisbon", "my Health notes about the physio"."""
    return any(c.op == "says" for c in plan.conds) and all(c.op == "says" or c.key in set_summary.SUBJECT and c.op == "is" for c in plan.conds)


def _a_recap_or_a_mention(said: query_say.Said, question: str) -> bool:
    """ "What did I write yesterday": the day's own recap, documents and all. "My notes about Lisbon": found by meaning
    and not by one word."""
    plan = said.plan
    if plan.kind != "note" or plan.agg or plan.sort or plan.group or not plan.conds:
        return False
    if all(c.op == "within" for c in plan.conds):
        return bool(_RECAP.search(question)) and not _NOTES_SAID.search(question)
    if _on_what_they_say(plan):
        return True
    if all(c.op in ("within", "says") for c in plan.conds) and _RECAP.search(question):
        return not _NOTES_SAID.search(question)
    return False


def _the_newest(said: query_say.Said, question: str) -> bool:
    """ "My recent notes", "show my newest notes": the composer gives a line of each."""
    plan = said.plan
    return plan.kind == "note" and plan.sort == "created_at" and plan.down and not (plan.conds or plan.agg or plan.group) and plan.limit != 1 and not re.search(r"\d", question) and bool(_NEWEST.match(question))


_NEWEST = re.compile(r"\W*(?:please |can you )?(?:(?:show|list|give)(?: me)? )?(?:the |my )?(?:newest|latest|recent|most recent)(?: \w+)? (?:notes|entries)\b", re.I)
_THE_LIST = re.compile(r"\b(?:the|my) checklist\b(?! (?:items?|progress))", re.I)


def _the_list_itself(said: query_say.Said, question: str) -> bool:
    """ "What is in my checklist", of one: the note of that name, its ticks shown."""
    return said.plan.kind == "note" and not said.plan.agg and bool(_THE_LIST.search(question))


def _goals_and_their_steps(said: query_say.Said, question: str) -> bool:
    """ "My goals", "what is left on the marathon": the composer says each one's steps and its day together."""
    plan = said.plan
    if plan.kind != "goal":
        return False
    if plan.agg == "tell":
        return bool(set(plan.tells) & {"steps", "steps_done", "left"})
    return not (plan.agg or plan.sort or plan.group or plan.part or plan.limit) and all(c.key == "done" and c.op == "false" for c in plan.conds)


def _notes_with_a_link_or_a_list(said: query_say.Said, question: str) -> bool:
    """A web address or a tick list written in a note or a document: the composer reads both."""
    plan = said.plan
    return plan.kind == "note" and not plan.agg and [c.op for c in plan.conds] == ["has"] and plan.conds[0].key in ("links", "boxes") and bool(_LINK_OR_LIST.search(question))


def _notes_with_a_picture(said: query_say.Said, _question: str) -> bool:
    """The composer draws the pictures themselves, each beside its note."""
    plan = said.plan
    return plan.kind == "note" and [(c.key, c.op) for c in plan.conds] == [("images", "has")] and not (plan.agg or plan.sort or plan.group or plan.limit) and all(r["images"] and "/media/" in r["content"] for r in said.found.rows)


_USED = re.compile(r"\b(?:most|least|often|frequently|much) (?:used|opened|visited|edited)\b|\bhow (?:often|many times)\b", re.I)


def _listed_whole(plan: query_answer.query_read.Plan) -> bool:
    """Every one of a kind, or those of some days or some words, with nothing else asked of them."""
    return not (plan.group or plan.agg or plan.sort) and all(c.op in ("within", "says") for c in plan.conds)


def _a_board_by_its_own_reader(said: query_say.Said, _question: str) -> bool:
    """ "My boards", "how many boards do I have", "my newest board": a mind map is said as one, with what each holds
    (L-chat-636), and the last one edited is a whiteboard with a newer mind map named beside it (L-chat-674). The one with
    the most cards is the table's."""
    plan = said.plan
    return plan.kind == "board" and not plan.group and plan.sort in (None, "", "created_at", "updated_at") and plan.agg in (None, "", "count") and all(c.op == "within" or c.key == "type" for c in plan.conds)


def _a_library_kind_by_its_own_reader(said: query_say.Said, question: str) -> bool:
    """A document or a file by what was used, by its days, or none found by its name: their reader weighs the use, reads
    the text and says what else the library holds (L-chat-223, L-chat-673). Every file attached is the table's: that
    reader leaves the pictures to the picture list."""
    plan = said.plan
    if plan.kind not in _LIBRARY or plan.group or plan.agg:
        return False
    return bool(_USED.search(question)) or plan.kind != "file" and _listed_whole(plan) or not (said.found and said.found.total)


def _drawn_with_its_shares(said: query_say.Said, _question: str) -> bool:
    """ "My tags", "what are my most common tags": the list comes with its bars or its ranking (L-chat-717, L-chat-1333).
    More of them than its line names are the table's, which holds every one."""
    plan = said.plan
    return plan.kind in ("tag", "category") and not (plan.group or plan.agg or plan.conds or plan.limit) and plan.sort == "notes"


def _none_of_it_then(said: query_say.Said, _question: str) -> bool:
    """No note says the word, or none of those days does: the composer looks by meaning, and names the last one there was."""
    plan = said.plan
    found = bool(said.found and said.found.total)
    return plan.kind == "note" and not (found or plan.agg == "count" and not plan.group or plan.sort) and "says" in {c.op for c in plan.conds} <= {"says", "within"}


def _changes_counted(question: str) -> bool:
    """ "How many times have I edited the launch plan": the history of its edits, which is no field of its row; how
    often it was opened is one."""
    return bool(re.search(r"\bhow (?:often|many times)\b.*\b(?:edit|chang|revis|updat)\w*", question, re.I))


_LIBRARY = frozenset({"document", "file", "image"})
_BETTER_TOLD = (_a_board_by_its_own_reader, _a_library_kind_by_its_own_reader, _drawn_with_its_shares, _none_of_it_then, _the_newest, _the_list_itself, _notes_with_a_picture, _whats_due, _all_that_is_open, _any_today, _none_kept_as_one, _an_empty_sum, _named_by_what_was_done, _last_written, _goals_and_their_steps,
                _notes_with_a_link_or_a_list, _newest_on_a_subject, _links_of_a_note, _what_they_are_about)


def handed_to_the_model(said: query_say.Said) -> bool:
    """One reminder's day, or whether there is any: the model writes that from the reminder it is handed
    (`chat_extra.facts_events`), and a list or a figure is said word for word."""
    return said.plan.kind == "reminder" and (said.plan.agg == "tell" or said.plan.asks_any)


def of_the_open_note(said: query_say.Said, question: str) -> bool:
    """ "How many are left" with a note open, which names no kind of thing: that note's own list."""
    return not said.plan.sides and not _kind_is_named(query_answer.query_kinds.KINDS[said.plan.kind], question)


_ONE_OF_THE_LIST = re.compile(r"\W*(?:and |ok |so |what about |how about |tell me (?:more )?about )*(?:the )?(?:first|second|third|fourth|fifth|last|1st|2nd|3rd|4th|5th)(?: one)?\W*$", re.I)


_LEFT_OF_IT = re.compile(r"\W*(?:and |so |ok )*how many (?:are|is) (?:still )?(?:left|remaining|to go|unticked|done|ticked)\W*$", re.I)


def picks_from_the_composer(question: str, earlier: list[str], session, now) -> bool:  # noqa: ANN001
    """ "The last one", after a list the composer wrote in an order of its own; "how many are left",
    after a list of the ticks in a note."""
    left = bool(_LEFT_OF_IT.match(question))
    if not earlier or not (left or _ONE_OF_THE_LIST.match(question)):
        return False
    before = query_answer.answer(earlier[-1], session, now, earlier[:-1])
    return left and before is None or isinstance(before, query_say.Said) and left_to_the_composer(before, earlier[-1])


def the_notes_say_more(said: query_say.Said, book: query_answer.query_kinds.Book) -> bool:
    """ "When is my exam", which a reminder holds and a note tells the hall of: the composer says both."""
    if said.plan.kind != "reminder" or said.plan.agg != "tell" or said.plan.tells != ("due_at",):
        return False
    row = said.found.rows[0]
    words = set(re.findall(r"\w+", row["_title"].lower()))
    #: A date too: a note that names the dentist and "in six months" has nothing to add to when it is.
    return any(words <= set(re.findall(r"\w+", note["content"].lower())) and recognise.date_mentions(note["content"].lower()) for note in book.rows("note"))


#: A note that keeps goals: titled or headed for them, a "Goals:" line, or "my goal is". "Scored two goals" is not one.
_KEEPS_GOALS = re.compile(r"(?im)^\s*#[^\n]*\b(?:goals?|targets?|resolutions?)\b|^\W*(?:[\w']+ ){0,3}(?:goals?|targets?)\s*:|\b(?:my|our) (?:[\w']+ ){0,2}(?:goals?|targets?)\b")


def none_and_only_the_word(said: query_say.Said, book: query_answer.query_kinds.Book) -> bool:
    """ "Goals" with none set and no note that keeps any: "you have none" is the answer, not a note that says the word."""
    plan = said.plan
    if plan.kind != "goal" or plan.part or plan.agg == "tell" or any(c.key != "done" for c in plan.conds) or said.found and said.found.total:
        return False
    return not any(_KEEPS_GOALS.search(f"# {note['_title']}\n{note['content']}") for note in book.rows("note"))


_SHOWN = re.compile(r"\W*(?:show|list|give)\b", re.I)


def _shown_in_ask(said: query_say.Said) -> bool:
    """A list with rows in it; a subject's notes are ranked by the composer, the one it is defined in first, in both boxes."""
    plan = said.plan
    of_a_subject = plan.kind == "note" and any(c.op == "says" or c.key == "tags" and c.op == "is" for c in plan.conds)
    return bool(said.found and said.found.total) and not (plan.agg or plan.limit or of_a_subject)


def left_to_the_composer(said: query_say.Said, question: str, *, ask: bool = False, model_up: bool = False) -> bool:
    """The questions the composer answers better than a table does. In the Ask box it has no list of its own to show, and
    with a model up a ranking would be the model's one line in place of its rows."""
    if model_up and _drawn_with_its_shares(said, question):
        return False
    if _changes_counted(question):
        return True
    if ask and _SHOWN.match(question) and _shown_in_ask(said):
        return False
    if said.plan.agg == "tell":
        return _told_of_one(said, question) or _a_name_it_holds(said, question) or _birthday_not_kept(said) or _goals_and_their_steps(said, question)
    if any(rule(said, question) for rule in _BETTER_TOLD):
        return True
    on_a_subject = _notes_on_a_subject(said, question)
    return _a_recap_or_a_mention(said, question) if on_a_subject is None else on_a_subject
