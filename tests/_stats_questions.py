"""The questions the Statistics page's ask box is held to, each with its answer counted from the rows in
`_stats_notebook.py` and never by the app. `ASKED` is (question, what was asked just before it, what is right).

Not named `test_*.py` on purpose."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from tests import _stats_notebook as nb

N = nb.notes


@dataclass(frozen=True)
class Right:
    """`n` is the first number the answer must state; `has` the words and further numbers it must hold; `first` the one
    of several names it must say before the others; `refuse` that it must claim no count at all."""

    n: int | None = None
    has: tuple[str, ...] = ()
    first: str = ""
    refuse: bool = False


_MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
_DAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
#: Dates and the days of a period are not the count.
_DATES = re.compile(rf"\b(?:(?:{_DAYS})s? )?\d{{1,2}}(?:st|nd|rd|th)? (?:{_MONTHS})(?: \d{{4}})?\b|\b(?:{_MONTHS}) \d{{4}}\b|\bin \d{{4}}\b|\b(?:last|past) \d+ (?:days|weeks|months)\b|\b\d{{1,2}}:\d\d\b", re.I)


_SMALL = "one two three four five six seven eight nine ten".split()


def numbers(text: str) -> list[int]:
    bare = _DATES.sub(" ", text)
    bare = re.sub(rf"\b(?:{'|'.join(_SMALL)})\b", lambda m: str(_SMALL.index(m.group().lower()) + 1), bare, flags=re.I)
    found = [int(n.replace(",", "")) for n in re.findall(r"(?<![\w.])\d[\d,]*(?![\w])", bare)]
    return found or ([0] if re.search(r"\b(?:no|none|nothing|not one|never)\b", text, re.I) else [])


def is_right(kind: str, text: str, want: Right) -> bool:
    if want.refuse:
        return kind == "none"
    said = numbers(text)
    if want.n is not None and (kind == "none" or not said or said[0] != want.n):
        return False
    low = text.lower()
    if want.first and not re.match(rf"^\W*(?:[\w']+\W+){{0,8}}?{re.escape(want.first.lower())}", low):
        return False
    return kind != "none" and all((int(h) in said) if h.isdigit() else h.lower() in low for h in want.has)


def _top(key, rows=None) -> str:  # noqa: ANN001
    counts = Counter(k for n in (rows if rows is not None else nb.NOTES) for k in key(n))
    (best, n), (_, second) = counts.most_common(2)
    assert n > second, "a tie is no question"
    return best


_done = [r for r in nb.REMINDERS if r.done]
YEAR = ("2026-01-01", "2026-10-14")
JUNE, JULY, MAY, SEPT = (("2026-06-01", "2026-06-30"), ("2026-07-01", "2026-07-31"), ("2026-05-01", "2026-05-31"), ("2026-09-01", "2026-09-30"))
OCT, WEEK, LAST_WEEK = ("2026-10-01", "2026-10-14"), ("2026-10-12", "2026-10-14"), ("2026-10-05", "2026-10-11")


def _c(*args, **kw) -> int:
    return len(N(*args, **kw))


def _done_in(first: str, last: str) -> int:
    return sum(first <= r.done.date().isoformat() <= last for r in _done)


def _q(asked: str, n: int | None = None, *has: str, first: str = "", after: tuple[str, ...] = (), refuse: bool = False):  # noqa: ANN202
    return asked, after, Right(n, tuple(str(h) for h in has), first, refuse)


_wd = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()


def _night(note) -> bool:  # noqa: ANN001
    return note.at.hour >= 18


ASKED = [
    # Any period.
    _q("How many notes do I have?", _c()),
    _q("how many notes did I write in June?", _c(*JUNE)),
    _q("how many notes did I write in June 2025", _c("2025-06-01", "2025-06-30")),
    _q("how many notes in 2025?", _c("2025-01-01", "2025-12-31")),
    _q("how many notes have I written this year", _c(*YEAR)),
    _q("how many notes did I write last Tuesday", _c("2026-10-13")),
    _q("notes yesterday?", _c("2026-10-13")),
    _q("notes from yesterday", _c("2026-10-13")),
    _q("notes from yesterday on", _c("2026-10-13", "2026-10-14")),
    _q("what did I write yesterday", _c("2026-10-13")),
    _q("how many notes today", _c("2026-10-14")),
    _q("how many notes this week", _c(*WEEK)),
    _q("how many notes did I make last week?", _c(*LAST_WEEK)),
    _q("how many notes this month", _c(*OCT)),
    _q("how many notes since March", _c("2026-03-01", "2026-10-14")),
    _q("how many notes between 3 June and 9 July", _c("2026-06-03", "2026-07-09")),
    _q("how many notes from July to September", _c("2026-07-01", "2026-09-30")),
    _q("how many notes in the last 30 days", _c("2026-09-14", "2026-10-14")),
    _q("how many notes did I write on 13 June", _c("2026-06-13")),
    _q("how many notes did I write before June", _c("2025-01-01", "2026-05-31")),
    _q("how many notes did I write last month", _c(*SEPT)),
    _q("how many notes did I write on weekends", _c(keep=lambda n: n.at.weekday() > 4)),
    _q("how many notes did I write on weekends this year", _c(*YEAR, keep=lambda n: n.at.weekday() > 4)),
    _q("how many notes do I write in the mornings", _c(keep=lambda n: n.at.hour < 12)),
    _q("how many notes did I write in the evenings in June", _c(*JUNE, keep=lambda n: n.at.hour >= 17)),
    _q("how many notes on Mondays", _c(keep=lambda n: n.at.weekday() == 0)),
    _q("average words per note by month this year", None, round(nb.words(N(*JUNE)) / _c(*JUNE)), round(nb.words(N(*JULY)) / _c(*JULY))),
    _q("notes about the budget meeting", sum("meeting" in n.tags and "budget" in (*n.says, *n.tags) for n in nb.NOTES)),
    # Anything the page counts.
    _q("how many words did I write in June?", nb.words(N(*JUNE))),
    _q("how many words have I written", nb.words(N())),
    _q("total words this month", nb.words(N(*OCT))),
    _q("how many reminders did I finish in June", _done_in(*JUNE)),
    _q("how many reminders did I finish last week", _done_in(*LAST_WEEK)),
    _q("how many reminders have I done", len(_done)),
    _q("how many reminders were done late", sum(r.done.date() > r.due.date() for r in _done)),
    _q("how many reminders did I finish on time", sum(r.done.date() <= r.due.date() for r in _done)),
    _q("how many overdue reminders do I have", sum(not r.done and r.due < nb.NOW for r in nb.REMINDERS)),
    _q("how many reminders did I make in October", sum(r.made.month == 10 for r in nb.REMINDERS)),
    _q("how many links do I have?", len(nb.LINKS)),
    _q("how many links did I make in June 2026", sum("2026-06" in at for *_, at in nb.LINKS)),
    _q("how many notes have no links", len(nb.NOTES) - len({i for a, b, _ in nb.LINKS for i in (a, b)})),
    _q("how many documents do I have", len(nb.DOCUMENTS)),
    _q("how many documents did I make in June", sum("2026-06" in at for at in nb.DOCUMENTS)),
    _q("how many code files do I have", len(nb.CODE)),
    _q("how many boards this month", sum("2026-10" in at for at in nb.BOARDS)),
    _q("how many mind maps do I have", len(nb.MAPS)),
    _q("how many pictures did I add this year", len(nb.PICTURES)),
    _q("how many goals did I finish this year", len(nb.GOALS_DONE)),
    _q("how many tags do I use", len({t for n in nb.NOTES for t in n.tags})),
    _q("how many tags did I use in July", len({t for n in N(*JULY) for t in n.tags})),
    _q("how many people do my notes mention", len({p for n in nb.NOTES for p in n.names})),
    _q("how many untagged notes", _c(keep=lambda n: not n.tags)),
    _q("any lacking tags?", _c(keep=lambda n: not n.tags)),
    _q("which notes are missing a tag?", _c(keep=lambda n: not n.tags)),
    _q("how many lack tags?", _c(keep=lambda n: not n.tags)),
    _q("which ones have no tags?", _c(keep=lambda n: not n.tags)),
    _q("do I have any missing tags?", _c(keep=lambda n: not n.tags)),
    _q("what needs tagging?", _c(keep=lambda n: not n.tags)),
    _q("how many notes lack tags in June", _c("2026-06-01", "2026-06-30", keep=lambda n: not n.tags)),
    _q("any notes missing a category?", 0),
    _q("how many documents lack tags?", len(nb.DOCUMENTS)),
    _q("which month lacks tags?", None, *(str(n) for n in Counter(f"{n.at:%B %Y}" for n in nb.NOTES if not n.tags).values()), *Counter(f"{n.at:%B %Y}" for n in nb.NOTES if not n.tags)),
    _q("how many words did I add to old notes", 0),
    # Narrowed.
    _q("how many notes are in Work?", _c(category="Work")),
    _q("how many Garden notes did I write in September", _c(*SEPT, category="Garden")),
    _q("how many notes are tagged seeds", _c(tag="seeds")),
    _q("how many notes tagged budget this year", _c(*YEAR, tag="budget")),
    _q("how many words are in my Reading notes", nb.words(N(category="Reading"))),
    _q("how many notes mention tomato", _c(says="tomato")),
    _q("how many notes mention tomato in September", _c(*SEPT, says="tomato")),
    #: A note tagged budget is about the budget, whatever its words say; "mention" is of the words alone.
    _q("how many notes about budget did I write this year", _c(*YEAR, keep=lambda n: "budget" in (*n.says, *n.tags))),
    _q("how many notes mention budget this year", _c(*YEAR, says="budget")),
    _q("how many notes mention Priya", _c(keep=lambda n: "Priya" in n.names)),
    # Grouped, and the ends of a grouping.
    _q("notes per month this year", None, first="", *[str(_c(*JUNE)), "june"]),
    _q("and in june?", _c(*JUNE), after=("notes per month this year",)),
    _q("notes by category", None, "work", _c(category="Work"), "garden", _c(category="Garden")),
    _q("which month did I write most", None, first=_top(lambda n: [f"{n.at:%B}"], N(*YEAR))),
    _q("which month had the most notes this year", None, _top(lambda n: [f"{n.at:%B}"], N(*YEAR))),
    _q("what day of the week do I write most", None, first=_top(lambda n: [_wd[n.at.weekday()]])),
    _q("which category has the most notes", None, _c(category="Work"), first="Work"),
    _q("which category has the fewest notes", None, _c(category="Home"), first="Home"),
    _q("which tag do I use most", None, _c(tag="seeds"), first="seeds"),
    _q("what was my busiest day this month", None, "13 October", _c("2026-10-13")),
    _q("who do I write about most", None, first=_top(lambda n: n.names)),
    _q("what is my longest note", None, "page 24", max(n.words for n in nb.NOTES)),
    # Compared.
    _q("compare June and July", None, _c(*JUNE), _c(*JULY)),
    _q("did I write more in June than in July?", None, "yes", _c(*JUNE), _c(*JULY)),
    _q("am I writing more this week than last week", None, _c(*WEEK), _c("2026-10-05", "2026-10-07")),
    _q("am I writing more than last month?", None, _c(*OCT), _c("2026-09-01", "2026-09-14")),
    _q("do I have more Work notes or Garden notes", None, _c(category="Work"), _c(category="Garden"), first="Work"),
    _q("compare words in May and June", None, nb.words(N(*MAY)), nb.words(N(*JUNE))),
    _q("reminders finished in June vs July", None, _done_in(*JUNE), _done_in(*JULY)),
    # Averages, shares, streaks, the last time.
    _q("what is my average note length", round(nb.words(N()) / _c())),
    _q("average words per note in June", round(nb.words(N(*JUNE)) / _c(*JUNE))),
    _q("what share of my notes are in Work", None, _c(category="Work"), _c(), f"{round(100 * _c(category='Work') / _c())}%"),
    _q("what percentage of my notes this year are tagged idea", None, _c(*YEAR, tag="idea"), _c(*YEAR)),
    _q("what is my longest streak", 4),
    _q("what's my current streak", 4),
    _q("what was my longest streak in June", 3),
    _q("when did I last write about tomato", None, "9 October"),
    _q("how long since I last wrote about Lisbon", None, "122", "14 June"),
    _q("when did I last write in Reading", None, "13 October"),
    _q("when did I last finish a reminder", None, "13 October"),
    _q("how long since I made a board", 4),
    # Misspelt.
    _q("how mny notes did i wrtie in jnue", _c(*JUNE)),
    _q("hwo many remidners did i finish last week", _done_in(*LAST_WEEK)),
    _q("how manny words in septmber", nb.words(N(*SEPT))),
    _q("wich categry has the most notes", None, first="Work"),
    _q("how many nots in Gardn", _c(category="Garden")),
    _q("longest streek", 4),
    _q("compaer june and july", None, _c(*JUNE), _c(*JULY)),
    _q("avrage words per note", round(nb.words(N()) / _c())),
    _q("how many pictuers do i have", len(nb.PICTURES)),
    # Follow-ons.
    _q("and in June?", _c(*JUNE), after=("how many notes did I write in July?",)),
    _q("and last month?", _c(*SEPT), after=("how many notes this month",)),
    _q("what about reminders?", sum(r.made.month == 6 for r in nb.REMINDERS), after=("how many notes did I write in June",)),
    _q("what about words?", nb.words(N(*JUNE)), after=("how many notes did I write in June",)),
    _q("and in Garden?", _c(*JUNE, category="Garden"), after=("how many Work notes did I write in June",)),
    _q("only the work ones", _c(*JUNE, category="Work"), after=("how many notes did I write in June",)),
    _q("by category", None, "work", _c(*JUNE, category="Work"), "travel", _c(*JUNE, category="Travel"), after=("how many notes did I write in June",)),
    _q("waht about jluy?", _c(*JULY), after=("how many notes did I write in June",)),
    _q("compare that with July", None, _c(*JUNE), _c(*JULY), after=("how many notes did I write in June",)),
    _q("why?", None, _c(*JUNE), "work", "travel", after=("how many notes did I write in June",)),
    _q("and the year before?", _c("2025-01-01", "2025-12-31"), after=("how many notes in 2026",)),
    # What it cannot count: never a number.
    _q("how many calories did I eat in June", refuse=True),
    _q("how many notes did my doctor write", refuse=True),
    _q("how much money did I spend this year", refuse=True),
    _q("how many hours did I sleep last week", refuse=True),
    _q("how many notes did Priya send me in June", refuse=True),
    _q("how many steps did I walk yesterday", refuse=True),
    _q("how many emails did I write last month", refuse=True),
    _q("how many notes will I write next month", refuse=True),
    _q("which month was the hottest", refuse=True),
    # A sum, a distance or a day the notes may say: a tag of that name is not what was asked (Chat's own tests caught
    # "how much did I save in October" said as words written).
    _q("how much did I save in October", refuse=True),
    _q("how much on the budget", refuse=True),
    _q("how far in total for trip", refuse=True),
    _q("what is the total for budget", refuse=True),
    _q("how many days until christmas", refuse=True),
    _q("when is the budget meeting", refuse=True),
    _q("where is the budget", refuse=True),
    _q("who am I going with", refuse=True),
    _q("is the trip in June", refuse=True),
    _q("do I have notes on tomato", _c(says="tomato")),
    _q("what did I say about budget last week", 0),
    _q("who gets the most mentions", None, first=_top(lambda n: n.names)),
    _q("what is due today", 0),
    # What a new user typed that was answered wrong, refused or failed (the blind test, 2026-12-22).
    _q("do I write more at night or in the morning", None, _c(keep=lambda n: n.at.hour < 12), _c(keep=_night), first="morning"),
    _q("am I a morning or a night person", None, _c(keep=lambda n: n.at.hour < 12), _c(keep=_night), first="morning"),
    _q("do I write more on weekends or weekdays", None, _c(keep=lambda n: n.at.weekday() > 4), _c(keep=lambda n: n.at.weekday() < 5), first="weekdays"),
    _q("do I write more in June or July", None, _c(*JUNE), _c(*JULY), abs(_c(*JUNE) - _c(*JULY)), first="June" if _c(*JUNE) > _c(*JULY) else "July"),
    _q("do I write more about work or garden", None, _c(category="Work"), _c(category="Garden"), _c(category="Work") - _c(category="Garden"), first="Work"),
    _q("do I write less in the category Garden or in Work", None, _c(category="Work"), _c(category="Garden"), first="Garden"),
    _q("why did I write so little this week", _c(*WEEK), _c("2026-10-05", "2026-10-07"), after=("how many notes on 13 June",)),
    _q("why did I write so much in June", _c(*JUNE), "May"),
    _q("what about work", _c(category="Work"), after=("how many notes do I have",)),
    _q("and work?", _c(*JUNE, category="Work"), after=("how many notes did I write in June",)),
    _q("what did i write about most this year", None, first=_top(lambda n: n.tags, N(*YEAR))),
    _q("tell me about my notebook", _c(), nb.words(N())),
    _q("summarise my notebook", _c(), nb.words(N())),
    _q("when is my next reminder", None, "16 October"),
    _q("how many seeds tags did I use in September", _c(*SEPT, tag="seeds")),
    _q("how many times have I written tomato in September", _c(*SEPT, says="tomato")),
    _q("how many notes about seeds", _c(tag="seeds")),
    _q("do I write more about seeds than lisbon", None, _c(tag="seeds"), _c(says="lisbon"), _c(tag="seeds") - _c(says="lisbon"), first="Tagged seeds"),
    _q("do I write more about train or garden", None, _c(category="Garden"), _c(says="train"), first="Garden"),
    _q("am I more of a morning or evening person", None, "In the morning", first="In the morning", after=("how many people did I mention",)),
    _q("tell me about June", _c(*JUNE), after=("how many people did I mention",)),
    _q("what did I write most recently", None, "Page 41"),
    _q("how many notes have a tag", _c(keep=lambda n: n.tags)),
    _q("how many tagged notes did I write in June", _c(*JUNE, keep=lambda n: n.tags)),
    _q("how many notes are unlinked", len(nb.NOTES) - len({i for a, b, _ in nb.LINKS for i in (a, b)})),
    _q("how many days since 1 October", refuse=True),
    _q("how many notes have photos", len({note for _, note, _ in nb.PICTURES})),
    _q("how many notes with no pictures", len(nb.NOTES) - len({note for _, note, _ in nb.PICTURES})),
    _q("which do you mean", refuse=True),
    _q('how many words in "the quick brown fox jumps"', refuse=True),
    _q("what is the best note about Lisbon", refuse=True),
    _q("how many days between 1 November and 25 December", refuse=True),
    _q("how many reminders do I have this week", sum(not r.done and "2026-10-12" <= r.due.date().isoformat() <= "2026-10-18" for r in nb.REMINDERS)),
    _q("top words", refuse=True),
    _q("which words do I use most", refuse=True),
]
