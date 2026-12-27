"""A chat message that reads as a dated intention, offered as a reminder.

"I need to call the dentist on Friday" is a reminder the person has said
aloud without asking for one. The chat shows a "Make this a reminder" chip
under the reply (CHAT_PLAN decision 79); one press creates it. Rules only,
no model (decision 75: with a model up the composer hands facts, so the chip
is never the model's job), and it offers, never creates.

It stays quiet when the person is asking (a question mark, a question word,
"do I have to"), when it is over (past tense, "I didn't need to"), when no
time is said, and when the chat already acts on the words ("remind me to ...",
`commands._reminder`, through `reminder_parser.reminder_head`), so one message never gets both a reminder and an offer.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from tessellate.ai import recognise, reminder_parser
from tessellate.ai.recognise_reminders import ASKS_APP
from tessellate.ai.recognise_repeats import says_repeat, second_question
from tessellate.ai.recognise_rules import next_occurrence
from tessellate.core import ring_times
from tessellate.core.sentence_end import SENTENCE_END

_MAX = 400

#: First-person intention, or a nudge to oneself. Past forms ("needed to",
#: "had to", "went to") do not match: each alternative ends on a word boundary
#: and is the present or future form.
_INTENT = re.compile(
    r"\b(?:"
    r"(?:i|we)\s*(?:'ll|will|need to|have to|must|should|ought to|want to|plan to|promised to|got to|gotta|gonna"
    r"|(?:'m|am|'re|are) going to|(?:have|'ve) got to)"
    r"|don'?t forget to|do not forget to|remember to|need to remember to|(?:i|we) need to remember to"
    r")\b",
    re.IGNORECASE,
)
#: A nudge with no "I": "must book the venue", "need to call", a bare to-do marker at the
#: head of a sentence (G10). "must have been" is a guess about the past, not a task.
_BARE_HEAD = re.compile(
    r"^(?:must(?!\s+(?:have|be|not)\b)|need to(?!\s+know\b)|have to|to-?do\s*:|todo\s*:)\s*",
    re.IGNORECASE,
)
#: A command to oneself with a time in it ("call mum on sunday", "take the bins out tonight").
_IMPERATIVE = re.compile(
    r"^(?:call|ring|phone|text|email|message|buy|get|book|pay|send|submit|renew|take|bring|pick up|drop off|order|"
    r"cancel|schedule|return|water|finish|write|clean|fix|check|visit|post|print|pack|prepare|register|sign|"
    r"reply|file|collect|charge|back up|feed|cook|wash|tidy|organise|organize|plan|apply|update|review|plant|sow|prune|mow|put|empty|hang|"
    r"replace|refill|top up|defrost|wrap|hand in|hand back|chase|confirm|sort|scan|upload|download|ask|tell|draft|invoice|thank|"
    r"move|read|delete|set up|stop(?=\s+(?:the|my|our)\s)|do(?=\s+(?!not\b))|have(?=\s+(?:the|my|our)\s)|"
    r"don'?t (?=(?:miss|be late|run out|lose)\b))\b",
    re.IGNORECASE,
)
#: A dated fact is a thing to be there for: "exam on 24 november at 9am", "the plumber is coming thursday".
_EVENT = re.compile(
    r"(?:\b(?:is|are)|\bit's) (?:coming|arriving|visiting|due|on|at|starting)\b|\b(?:arrives|starts|ends|opens|closes|expires|runs out|birthday|anniversary)\b|^(?:the |my |our )?"
    r"(?:exam|test|interview|appointment|meeting|flight|deadline|party|wedding|concert|lesson|class|dentist|doctor)\b",
    re.IGNORECASE,
)
_PAST = re.compile(
    r"\b(?:i|we)\s+(?:(?!need\b)\w+ed|went|saw|had|was|got|did|made|took|met|paid|sent|bought)\b|\b(?:was|were|had|did)\b",
    re.IGNORECASE,
)
#: The day itself, not its party or present: it comes round every year.
_YEARLY = re.compile(r"\b(?:birthday|anniversary)\b(?=\s+(?:is|falls|on)\b|\s*(?:[:,-]|$))", re.IGNORECASE)
_HOW_OFTEN = re.compile(r"\b(?:every|each|daily|weekly|monthly|quarterly|yearly|annually|fortnightly|nightly|\w+days)\b", re.IGNORECASE)
_JOIN = re.compile(r",? and |, |; ", re.IGNORECASE)
_SECOND = re.compile(r"\b(every|each) (?:second|2nd) (?=\w+day\b)", re.IGNORECASE)
#: What the date reader leaves behind once it takes the date out.
#: The hanging word alone; the separators before it are checked in code, so a
#: long blank run is never rescanned from every start (CodeQL 2134).
_DANGLING = re.compile(r"\b(?:(?:before|by|until|till|on|at|from|for|between|in) the|before|by|until|till|on|at|from|for|between|in|this|next)$", re.IGNORECASE)
_SEPARATORS = " \t\n\r\f\v,;:"
#: Verbal negation; which of them refuses a duty is `_refused`'s to say, by where it stands. "n't" has no word boundary
#: before it, so it stands outside the group.
_NEGATED = re.compile(r"n't\b|\b(?:not|never|cannot|no need|no longer)\b|^no\b", re.IGNORECASE)
#: A nudge in a negative's clothes ("I can't forget to"), a negated failure ("must not miss"), and two "not"s that refuse nothing.
_NUDGE = re.compile(r"\b(?:(?:i|we)\s+)?(?:do not|don't|dont|mustn't|must not|can't|cannot|won't) forget\b", re.IGNORECASE)
_FAILING = re.compile(r"\b(?:do not|don't|mustn't|must not|can't|cannot|won't|not|never) (?=(?:miss|be late|run out|lose)\b)", re.IGNORECASE)
_MUSTNT = re.compile(r"\bmustn't (?=(?:miss|be late|run out|lose)\b)", re.IGNORECASE)
_NO_LATER = re.compile(r"\bno later than\b", re.IGNORECASE)
_NOT_ONLY = re.compile(r"\bnot only\b", re.IGNORECASE)
_FORGET = re.compile(r"\bdon't forget\b", re.IGNORECASE)
_QUOTED = re.compile(r'"[^"]*"|“[^”]*”')
#: A first word that is a noun after all: "Book club isn't on", "Post is collected".
_NOUN_HEAD = re.compile(r"^(?:[\w-]+ ){1,2}(?:is|are|was|were|isn't|aren't|wasn't|won't|doesn't|hasn't)\b", re.IGNORECASE)
#: A question by its shape: a question word, or an auxiliary before its subject. "May 3", "Will's", "Do the taxes" and
#: "Have the car serviced" are a date, a name and two commands.
_QUESTION_FIRST = re.compile(
    r"^(?:what|who|where|when|how|why|which|whether|does|did|is|are|am|has|can|could|should|would|shall)\b(?!-)"
    r"|^(?:may|will|do|have)\s+(?:i|we|you|he|she|they|there)\b"
    r"|^will\s+(?:(?:it|the|my|our|this|that)\b|[\w-]+\s+(?:be|come|go|have|need|get)\b)"
    r"|^(?:do|have)\s+(?:(?:the|my|our|these|those)\s+)?[\w-]+\s+(?:go|goes|gone|come|got|been|have|need|get|start|happen|want|still|open|close)\b",
    re.IGNORECASE,
)
#: An "'s" left alone once the date before it was taken out.
_ORPHAN = re.compile(r"(?:^| )'s\b")
_HAVE_DONE = re.compile(r"\s*have \w+(?:ed|en)\b", re.IGNORECASE)


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(SENTENCE_END + r"\s+|\n+", text) if s.strip()]


def _imperative(sentence: str) -> bool:
    """A command to oneself: the verb leads, so nothing before it says who, whether or when it was."""
    return bool(_IMPERATIVE.match(sentence)) and not _NOUN_HEAD.match(sentence)


def clauses(sentence: str) -> list[str]:
    """A line with two repeats in it, cut between them ("Gym every Monday and swim every Thursday")."""
    if len(_HOW_OFTEN.findall(sentence)) < 2:
        return [sentence]
    spans = [s for s in recognise.recognise(sentence, now=datetime(2026, 1, 1), tense="future") if s.kind == "recurrence" and not s.rank]
    out, at = [], 0
    for first, second in zip(spans, spans[1:]):
        joins = list(_JOIN.finditer(sentence, first.end, second.start + 1))
        if joins:
            out.append(sentence[at:joins[-1].start()])
            at = joins[-1].end()
    return [*out, sentence[at:]]


def yearly(said: str, parsed: dict) -> dict:
    """A birthday or anniversary repeats every year, and is named without the verb that dated it."""
    if _YEARLY.search(said) and not (_imperative(said) or _INTENT.search(said)) and parsed.get("recurring", "none") == "none":
        parsed["recurring"] = "FREQ=YEARLY"
        parsed["text"] = re.sub(r"^(?:it'?s |it is )|\s+(?:(?:is|falls)(?: on)?|on)$", "", parsed["text"], flags=re.IGNORECASE)
    return parsed


def over(sentence: str) -> bool:
    """Whether it tells of something done. A command is ahead, whatever its object did; an intention is judged by
    what stands before it ("I need to call the man who was here")."""
    if _imperative(sentence):
        return False
    intent = _INTENT.search(sentence)
    if intent is None:
        return bool(_PAST.search(sentence))
    return bool(_PAST.search(sentence[:intent.start()]) or _HAVE_DONE.match(sentence, intent.end()))


def intends(sentence: str) -> bool:
    """A first-person intention, or a nudge to oneself, still ahead."""
    if sentence.endswith("?") or _QUESTION_FIRST.match(sentence) or over(sentence):
        return False
    return bool(_INTENT.search(sentence) or _BARE_HEAD.match(sentence)) and not _refused(sentence)


def _plain(sentence: str) -> str:
    """The sentence with its nudges read as nudges, not refusals."""
    said = _MUSTNT.sub("must not ", _NUDGE.sub("don't forget", sentence))
    return _NOT_ONLY.sub("also", _NO_LATER.sub("by", said))


def _refused(sentence: str) -> bool:
    """Whether the duty itself is negated. In a command only what stands up to the verb can do that: "Take back the
    shoes that don't fit" refuses nothing."""
    said = _FAILING.sub("", _FORGET.sub("remember", _plain(sentence))).strip()
    intent = _BARE_HEAD.match(said) or _INTENT.search(said)
    if _imperative(said):
        said = said.split()[0]
    elif intent is not None:
        said = " ".join([said[:intent.end()], *said[intent.end():].split()[:2]])
    return bool(_NEGATED.search(said))


#: Somebody's habit, or a rule with no turn to be ready for.
_SOMEBODY = re.compile(
    r"\b(?:i|we|he|she|they|(?<!thank )you)(?:['\u2019]\w+)?\b|^it (?!is\b)|^(?:my |our )?(?:mum|mom|dad|everyone|everybody|people|someone|nobody)\b(?!['\u2019]s)",
    re.IGNORECASE)
_NO_TURN = re.compile(r"\b(?:used to|stopped|cancelled|canceled|closed|shut|except|nearly|almost)\b", re.IGNORECASE)


#: What a person does on their own, after their name.
_DOES = (
    r"(?:goes|has|does|plays|works|swims|runs|visits|takes|sees|attends|teaches|walks|rides|sings|dances|trains|volunteers|studies"
    r"|practi[cs]es|comes|leads|mows|hosts|chairs|makes|cooks|cleans|drives|drops|picks|brings|waters|washes|feeds)\b"
)
#: A lower-case first word that is a thing on a schedule, not a person typed without their capital.
_THING = (
    r"(?:the|a|an|this|that|our|my|it|rent|standup|payday|recycling|rubbish|garbage|post|school|work|training|club|choir|market|service"
    r"|practice|meeting|class|lesson|gym|yoga|pilates|football|netball|band|assembly|scrum|sync|review|rota|shift|term|bill)"
)
#: A telling, not a plan: what happened ("came every Sunday"), what a named person does, what nature does on its own.
_TOLD = re.compile(
    r"(?i:\b(?:came|went|ran|rang|was|were|had|took|got|met|did|ate|swam|drove|sang|visited|played|walked|called|happened)\b.*\b(?:every|each)\b)"
    r"|^(?!(?:The|A|An|This|That|Our|My)\b)[A-Z][a-z]+ " + _DOES
    + r"|^(?!" + _THING + r"\b)[a-z]+ " + _DOES + r"(?! (?:out|off|round)\b)"
    r"|^(?i:the|a|an) (?:\w+ )?\w+ (?:rises|sets|shines|sings|crows|barks|chirps|howls)\b"
    r"|^(?i:our|my|the) (?i:neighbou?r|boss|brother|sister|friend|flatmate|son|daughter|partner|wife|husband|landlord|manager|colleague|teacher) \w+s\b"
)
#: Said by somebody else, hedged, somebody else's outing, a shut door or a thing forgotten: a date in it is no duty
#: of the person's. "Forgot to call mum on Sunday" says the Sunday that was missed, so a next one would be invented.
_NOT_THEIRS = re.compile(
    r"\b(?:according to|apparently|reportedly|supposedly)\b|\b(?:web ?site|sign|poster|leaflet|flyer|timetable|article) (?:says|said)\b"
    r"|^(?:(?:and|but|so|oh) )?(?:i|we) (?:might|may|could)\b|^(?:might|could)\b"
    r"|^(?:he|she|they)(?:'s|'re| is| are) (?:going|off|heading|flying|driving|travelling)\b"
    r"|(?:\b(?:is|are|will be)|'s) (?:closed|shut)\b|^(?:(?:i|we) )?(?:totally |completely )?forgot\b",
    re.IGNORECASE,
)


#: Done already: a past verb at the head with nobody named is the person telling what they did.
_DONE = re.compile(
    r"^(?![^:;]*[:;] )(?:(?:i|we)(?:'ve| have)? )?(?:already\b|(?:called|rang|phoned|booked|paid|sent|emailed|texted|messaged|bought|renewed|submitted|filed"
    r"|ordered|cancelled|canceled|posted|collected|picked up|dropped off|finished|cleaned|fixed|checked|visited|printed|packed|registered"
    r"|signed|replied|charged|fed|cooked|washed|moved|returned|updated|reviewed|watered|mowed|sorted|scanned|uploaded|downloaded|asked|told"
    r"|drafted|invoiced|thanked|wrote)\s)",
    re.IGNORECASE,
)
#: Another person's duty: a name, a relative or "he" in front of "has to". A thing ("the car needs to") is not one.
_OTHERS = re.compile(
    r"^(?:(?:my|our) (?:mum|mom|dad|sister|brother|boss|partner|wife|husband|son|daughter|friend|flatmate|neighbou?r|colleague|landlord)"
    r"|(?!(?:i|we|it|you|this|that|the|my|our|a|an|car|van|bike|boiler|dog|cat|house|rent|bins?|who|someone|somebody|still|also|then|and|just)\b)"
    r"[\w'-]+) (?:(?:has|needs|wants|plans|hopes|is going|is planning) to (?!be\b)|'s going to )",
    re.IGNORECASE,
)


def declined(sentence: str) -> bool:
    """A question, what is refused or over, or an ask of the app: not even a bare date in such a line is offered."""
    plain = _FORGET.sub("", _plain(sentence)).strip()
    if plain.endswith("?") or _QUESTION_FIRST.match(plain) or _refused(sentence):
        return True
    if intends(_plain(sentence)):
        return False
    return bool(over(plain) or _DONE.match(plain) or _OTHERS.match(plain) or ASKS_APP.search(plain) or (not _imperative(plain) and _NOT_THEIRS.search(plain)))


def no_duty(sentence: str) -> bool:
    """Whether a sentence states nothing of the person's own still ahead, whatever time it names: declined, or
    somebody else's habit. What is left still has to be a thing to do or a thing due (`_read`, `comes_round`)."""
    if declined(sentence):
        return True
    plain = _FORGET.sub("", _plain(sentence)).strip()
    if intends(_plain(sentence)) or _imperative(plain):
        return False
    return bool(_NO_TURN.search(plain) or _TOLD.search(plain) or _SOMEBODY.search(plain))


#: What happens to a thing on a schedule ("Bins go out", "Rent is due").
_HAPPENS = re.compile(
    r"\b(?:go(?:es)? (?:out|off)|(?:is|are|gets?) (?:due|collected|emptied|payable|paid|delivered|on)|due|collected|renews|comes? (?:out|round))\b",
    re.IGNORECASE,
)
#: A clause about something, not the name of a thing.
_CLAUSE_WORDS = frozenset("am is are was were be being feel feels seem seems look looks get gets will would me us him her them".split())
_DETERMINERS = ("the ", "a ", "an ", "my ", "our ")


def _named(words: str) -> bool:
    """Whether what stands before the time is the name of a thing ("Gym", "Team meeting"), not a remark."""
    said = words.strip(" ,;:-.").lower()
    head = next((word for word in _DETERMINERS if said.startswith(word)), "")
    named = said[len(head):].split()
    return 0 < len(named) <= (2 if head.strip() in ("the", "a", "an") else 3) and not _CLAUSE_WORDS.intersection(named)


def _scheduled(sentence: str, spans: list) -> bool:
    """A repeat's line is a task ("put the bins out"), a happening ("Rent is due") or a named thing ("Gym")."""
    plain = _FORGET.sub("", _plain(sentence)).strip()
    if plain != _plain(sentence).strip() or intends(sentence) or _EVENT.search(plain) or _HAPPENS.search(plain):
        return True
    first = min(spans, key=lambda span: span.start)
    lead = sentence[:first.start].strip().lower()
    if lead in ("", "on", "from"):
        return bool(_IMPERATIVE.match(sentence[first.end:].lstrip(" ,:-")) or _IMPERATIVE.match(plain))
    return bool(_IMPERATIVE.match(plain)) or _named(sentence[:first.start])


def _turn(spans: list) -> bool | None:
    """Whether the repeat these spans state says its time of day; None when they state none, or none with a day to start on."""
    turn = next((span for span in spans if span.kind == "recurrence"), None)
    if turn is None or not (says_repeat(turn.text) or "BYMONTHDAY=" in turn.value or "of" in turn.text.split()):
        return None
    clock = "BYHOUR=" in turn.value or any(span.kind in ("time", "datetime") for span in spans)
    dated = "BYDAY=" in turn.value or "BYMONTHDAY=" in turn.value or any(span.kind == "date" for span in spans)
    return clock if clock or dated else None


def comes_round(sentence: str, now: datetime) -> tuple[dict, bool] | None:
    """(the repeating reminder a sentence states, read from `now`; whether it says its time of day), or None: the one
    reader for a note's line (`repeats_noted`), the chat's chip and the note editor's. A line counts when it says which
    day or what time and tells of a thing rather than of somebody ("I run every morning" is a diary)."""
    if no_duty(sentence):
        return None
    spans = [span for span in recognise.recognise(sentence, now=now, tense="future") if span.rank == 0]
    clock = _turn(spans)
    if clock is None or not _scheduled(sentence, spans):
        return None
    said = reminder_parser.read_by_rule(sentence, now)
    if said is None or said.get("due_at") is None or said.get("recurring", "none") == "none" or not said["text"].strip():
        return None
    return said, clock


def _tidy(text: str) -> str:
    """The reminder's words without a preposition the date left hanging."""
    out = text.strip()
    while True:
        hang = _DANGLING.search(out)
        if hang is None or hang.start() == 0 or out[hang.start() - 1] not in _SEPARATORS:
            return out
        out = out[: hang.start()].rstrip(_SEPARATORS)


def _one_time(sentence: str, now: datetime) -> dict | None:
    """The reading of a sentence with one time in it: an offer never asks which of two was meant."""
    parsed = reminder_parser.read_by_rule(sentence, now)
    return None if parsed is not None and parsed["due_at"] is None else parsed


def _own_words(sentence: str) -> str:
    """What the duty is read from: nudges as nudges, and words in quotes taken out, as they are somebody's; what is
    left has to carry the duty and its time."""
    return " ".join(_QUOTED.sub(" ", _plain(sentence)).split())


def _intended(sentence: str, head: re.Pattern, now: datetime) -> dict | None:
    """The reading of an intention: what follows "I need to"."""
    #: "I must not miss the train" is "Don't miss the train".
    task = re.sub(r"^not (?=(?:miss|be late|run out|lose)\b)", "don't ", " ".join(head.sub(" ", sentence, count=1).split()))
    parsed = _one_time(task, now)
    if parsed is None and _FORGET.search(sentence):
        #: "Don't forget to buy milk": an explicit nudge with no time is
        #: offered for tomorrow at the usual ring time, marked as a guess for the chip to say.
        words = reminder_parser.worded(task)
        at = ring_times.default_time()
        due = (now + timedelta(days=1)).replace(hour=at.hour, minute=at.minute, second=0, microsecond=0)
        return {"text": words, "due_at": due, "priority": "normal", "guess": True}
    return parsed


def _fact_words(sentence: str, now: datetime) -> str:
    """A fact reads as itself: the words before its time, not the parser's remains."""
    phrases = recognise.find(sentence) or [
        (x.start, x.end, x.text) for x in recognise.recognise(sentence, now=now, tense="future") if x.kind in ("date", "datetime")]
    #: "is coming thursday": the recogniser takes "coming thursday" as the date, but "coming" is the fact's verb.
    cut = phrases[0][0] + (len("coming") if phrases[0][2].lower().startswith("coming ") else 0) if phrases else len(sentence)
    #: "My exam is on 24 November" is "My exam".
    return re.sub(r"\s+(?:is|are)$", "", _tidy(reminder_parser.worded(sentence[:cut])), flags=re.IGNORECASE)


def _read(sentence: str, now: datetime) -> dict | None:
    """The reminder a sentence states: an intention (with or without "I"),
    a command with a time, a dated fact, or a thing that comes round."""
    bare = _BARE_HEAD.match(sentence)
    if bare or _INTENT.search(sentence):
        return _intended(sentence, _BARE_HEAD if bare else _INTENT, now)
    if not (_IMPERATIVE.match(sentence) or _EVENT.search(sentence)):
        found = comes_round(sentence, now)
        return found[0] if found else None
    parsed = _one_time(sentence, now)
    #: A repeat's words are already without its days ("Dentist every Tuesday" is "Dentist").
    if parsed is None or _IMPERATIVE.match(sentence) or parsed.get("recurring"):
        return parsed
    if _EVENT.search(sentence):
        parsed["text"] = _fact_words(sentence, now)
        return parsed
    return None


def _rolled(parsed: dict, now: datetime) -> None:
    """A repeat's turn that is now or gone has a next one."""
    start = due = parsed["due_at"]
    rule = parsed.get("recurring", "none")
    if rule == "none" or due is None:
        return
    while due <= now.replace(tzinfo=due.tzinfo):
        due = next_occurrence(rule, due, start.day)
    parsed["due_at"], parsed["recurring"] = due, reminder_parser.anchored(rule, start.month, start.day, due)


def _offer(sentence: str, now: datetime) -> dict | None:
    """The offer one sentence (or one of its two repeats) makes."""
    #: The task is what follows the intention: "I should email Priya
    #: tomorrow" is "Email Priya", whatever the verb that carried it.
    said = _own_words(sentence)
    #: "Every second Friday" is every two weeks to most: offered as that, marked a guess, the repeat said on the chip.
    said, guessed = _SECOND.subn(r"\1 other ", said) if second_question(said) else (said, 0)
    parsed = None if no_duty(said) else _read(said, now)
    if parsed is None:
        return None
    if guessed:
        parsed["guess"] = True
    parsed["text"] = _tidy(parsed["text"]) or parsed["text"]
    if _ORPHAN.search(parsed["text"]):
        #: "Call about tomorrow's meeting": the day is the meeting's too, so the words keep it.
        parsed["text"] = reminder_parser.worded(_INTENT.sub(" ", _BARE_HEAD.sub("", said), count=1).strip())
    yearly(said, parsed)
    _rolled(parsed, now)
    #: A time already gone ("yesterday", "a week ago") is the recogniser's
    #: to read (tests/test_one_reader.py): a due time not ahead is no offer.
    return parsed if parsed["due_at"] > now.replace(tzinfo=parsed["due_at"].tzinfo) else None


def suggest(text: str, now: datetime, noted: bool = False) -> dict | None:
    """`{"text", "due_at", "priority", ...}` for the first sentence of `text`
    that states a dated intention to come, or a thing that comes round, else None. `now` is the person's
    clock, as everywhere a time is read. `noted`: a note's line, where "remind me to" acts on nothing."""
    said = " ".join((text or "").replace("’", "'").split())[:_MAX]
    for sentence in (part for line in _sentences(said) for part in clauses(line)):
        if (noted or reminder_parser.reminder_head(sentence)[1] is None) and (parsed := _offer(sentence, now)) is not None:
            return parsed
    return None
