"""A sum of named things, or of a named note (audit 1030 Z29).

"Sum of rent and groceries", "how much is rent plus groceries", "add up the
budget", "total cost of the Lisbon trip": the amounts the named things hold,
added and said once, each cited to the sentence it came from. A name that is
a note's title (or its category) adds every amount in that note; any other
name adds the amount in the sentence that holds it. Amounts at different
rates ("$1,200 a month", "$80 a week") are added as written and the answer
says the periods differ, so nobody reads the figure as one month's cost. No
model, and the same with one on.
"""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer, composer_added, composer_lists, composer_money, composer_money_kind, realise, recognise

#: "what's the", "what does my": what is named after it, never a person's doing ("what did I spend").
_SUBJECT = r"what(?:'s|s| is| are| was| were| do| does| did)? (?!(?:i|we|you|he|she|they)\b)(?:my |the |our )?"
_ASKING = "what|how|who|when|where|which|why|is|are|was|were|do|does|did|can|could|have|has|had|show|list|count|find|add|i|we"
#: The phrasings that carry the names to add; the names are cut word by word
#: afterwards (one split, so no pattern can divide them two ways: CodeQL).
_LEADS = (
    re.compile(r"^(?:what(?:'s|s| is| was)? )?(?:the |my |our )?(?:sum|total(?: cost)?|combined cost|cost) (?:of|for) (?P<terms>\S.*)$", re.I),
    re.compile(r"^(?:please )?(?:add|total|sum) up (?P<terms>\S.*)$", re.I),
    re.compile(rf"^{_SUBJECT}(?P<terms>\S.*) (?:come to|add up to|total)$", re.I),
    re.compile(r"^how much (?:is|are|do|does|would) (?P<terms>\S.*)$", re.I),
    re.compile(r"^(?P<terms>\S+(?: \S+)? (?:plus|\+) \S.*)$", re.I),
    #: "how much did the dentist and the car service cost in total": a lookup unless it names two things (L716).
    re.compile(r"^how much (?:did|do|does|would|will) (?P<terms>\S.*?) cost(?: (?:in total|together|altogether|combined|all up))?$", re.I),
    #: "what's that in total" said of the note before, "paint costs altogether", "add the paint costs up".
    re.compile(rf"^{_SUBJECT}(?P<terms>\S.*) (?:in total|(?:all )?together|altogether|combined|in all|all up)$", re.I),
    re.compile(rf"^(?!(?:{_ASKING})\b)(?P<terms>\S.*) (?:in total|altogether|all together|combined)$", re.I),
    re.compile(r"^(?:please )?add (?P<terms>\S.*) (?:up|together)$", re.I),
)
_JOINERS = frozenset({"and", "plus", "+", "&", ","})
_TRAILERS = ("come to", "in all", "all together", "add up to", "cost together", "together", "altogether", "combined", "in total", "all up", "total")
_DROP = frozenset({"my", "the", "our", "your", "a", "an", "of", "cost", "costs", "total", "sum", "all", "money", "note", "notes", "spend", "spent", "paid"})
_PER = frozenset({"a", "an", "per", "each", "every"})
_COPULA = frozenset({"is", "are", "was", "were", "cost", "costs", "about"})


def _terms(rest: str) -> tuple[list[list[str]], bool]:
    """(the names to add, each as its words; whether the ask said "together")."""
    text = rest.strip(" .?!").lower().replace(",", " , ").replace("+", " + ").replace("&", " & ")
    together = False
    for trailer in _TRAILERS:
        if text.endswith(" " + trailer):
            text, together = text[: -len(trailer) - 1], together or trailer != "total"
    names: list[list[str]] = [[]]
    for word in text.split():
        if word in _JOINERS:
            names.append([])
        elif word not in _DROP:
            names[-1].append(word)
    return [n for n in names if n], together


def _read(question: str) -> tuple[list[list[str]], bool] | None:
    q = re.sub(r"^(?:(?:so|and|ok|okay|then|but) )+", "", " ".join(composer_lists._q(question).split()), flags=re.I)  # noqa: SLF001
    for lead in _LEADS:
        if (m := lead.match(q)):
            names, together = _terms(m.group("terms"))
            #: "How much is the jacket" is a lookup; a sum needs two names, or
            #: a sum word, or the "together" it said.
            summed = lead not in (_LEADS[3], _LEADS[5]) or len(names) > 1 or together
            return (names, together) if names and summed and all(len(n) < 4 for n in names) else None
    return None


def asks(question: str) -> bool:
    return _read(question) is not None


def _period(sentence, value: float) -> str:  # noqa: ANN001
    """The word a rate is per ("a month" gives "month"), or "": the first
    amount of `value` and the two words after it."""
    for measure in recognise.measures(sentence.text):
        if measure[0] == "money" and measure[1] == value:
            tail = sentence.text[measure.end:].split()
            return tail[1].strip(".,;") if len(tail) > 1 and tail[0].lower() in _PER else ""
    return ""


def _label(item) -> str:  # noqa: ANN001
    words = item.label.split()
    while words and words[-1].lower() in _COPULA:
        words.pop()
    return " ".join(words) or item.label


def _by_note(views: list, stems: set[str]):  # noqa: ANN202
    """The notes the name is the title of, or the category of."""
    #: A title-less note is named by its first words: that is not its title.
    return [v for v in sorted(views, key=lambda v: v.rank) if stems <= (set(v.title_words) if v.titled else set()) or stems <= set(v.filed_words)]


def _items_in(view) -> list:  # noqa: ANN001
    return [i for s in view.sentences for i in composer_money._clause_items(view, s, refunds=False, billed=True)]  # noqa: SLF001


def _items_for(views: list, name: list[str]) -> tuple[list, bool]:
    """(the amounts a name holds, whether the name is a whole note)."""
    stems = {w for w in composer._words(" ".join(name)) if w}  # noqa: SLF001
    if not stems:
        return [], False
    if noted := _by_note(views, stems):
        #: The first named note that holds an amount: a heading note named for the
        #: subject now ranks first (L-chat-318) and may hold none ("# Dentist", a booking).
        return next((items for view in noted if (items := _items_in(view))), []), True
    for view in sorted(views, key=lambda v: v.rank):
        for sentence in view.sentences:
            if composer_money._about(view, sentence, sorted(stems)):  # noqa: SLF001
                if found := composer_money._clause_items(view, sentence, refunds=False):  # noqa: SLF001
                    return found[:1], False
    return [], False


def _said(items: list, whole: bool) -> list[str]:
    parts = []
    for item in items:
        period = _period(item.sentence, item.value)
        label = _label(item)
        parts.append(f"{label if whole else label.lower()} {composer_money._money(item.symbol, item.value)}{' a ' + period if period else ''}")  # noqa: SLF001
    return parts


def _total_line(items: list, whole: bool, label: str) -> str:
    symbol = items[0].symbol
    items = [i for i in items if i.symbol == symbol]
    total = composer_money._money(symbol, sum(i.value for i in items))  # noqa: SLF001
    periods = {_period(i.sentence, i.value) for i in items}
    parts = realise.listed(_said(items, whole))
    tail = ", though the periods differ" if len(periods) > 1 else ""
    if whole and len(items) == 1:
        return f"{label} holds one amount: {parts}."
    if whole:
        return f"{label} holds {parts}: {total} in all{tail}."
    if len(items) == 1:
        return f"{parts.capitalize()}."
    return f"{parts.capitalize()} come to {total} as written{tail}."


#: What asks for a total and names nothing: "how much is my trip budget in total".
_ASKS_ONLY = frozenset({"how", "much", "what", "whats", "what's", "is", "was", "are", "does", "do", "did", "come", "comes", "to", "in", "for", "up", "add", "adds", "please", "altogether", "together", "overall"})


def listed(out, question: str, views: list) -> bool:  # noqa: ANN001
    """The total of one line that lists the amounts of the thing asked: "Trip budget: 120 pounds for petrol and 80 pounds
    for food" is 200 pounds. A reader of single amounts gave the last, and a small model then said it (2026-12-26)."""
    q = " ".join(composer_lists._q(question).split()).rstrip("?.! ")  # noqa: SLF001
    name = [w for w in q.lower().split() if w not in _DROP | _ASKS_ONLY]
    stems = {w for w in composer._words(" ".join(name)) if w}  # noqa: SLF001
    if not stems or set(q.lower().split()) & _JOINERS:
        return False
    for view in sorted(views, key=lambda v: v.rank):
        for sentence in view.sentences:
            head, colon, rest = sentence.text.partition(":")
            if not colon or len(head.split()) > 6 or not stems <= set(composer._words(head)):  # noqa: SLF001
                continue
            #: "Add up my trip budget" and "total trip budget" ask the same.
            if found := composer_added.of_list(q, rest):
                line = f"Your {composer_lists._title(view) if view.titled else ' '.join(name)} adds up to {composer_added.worded(*found)}: {rest.strip().rstrip('.')}."  # noqa: SLF001
                out.lines.append(line)
                composer_lists._cite(out, view, sentence, line)  # noqa: SLF001
                return True
    return False


def _one_of_many(items: list) -> bool:
    """One amount of a note that holds several: never said for the total of it."""
    return len(items) == 1 and len([m for s in items[0].view.sentences for m in recognise.measures(s.text) if m[0] == "money"]) > 1


def answer(out, question: str, views: list, today: date, *, whole: bool = False) -> bool:  # noqa: ANN001, ARG001
    """A sum of the named things; False when `question` names no sum or a name holds no amount. `whole`: only the
    figures of a note named, which are all added before any one of them is looked up."""
    read = _read(question)
    if read is None:
        return False
    found, missing, whole_note = [], [], False
    for name in read[0]:
        items, noted = _items_for(views, name)
        if whole and not noted:
            return False
        if items:
            found.extend(items)
        else:
            missing.append(" ".join(name))
        whole_note = whole_note or noted
    if not found or (len(read[0]) == 1 and not whole_note and _one_of_many(found)):
        return False
    label = composer_lists._title(found[0].view)  # noqa: SLF001
    line = _total_line(found, whole_note and len(read[0]) == 1, label)
    out.lines.append(line)
    composer_money._cite_all(out, found, line)  # noqa: SLF001
    if missing:
        out.lines.append(f"I found no amount for {realise.listed(missing)}.")
    return True


#: "What's the biggest expense in my budget", "the priciest thing on the list",
#: "what's the cheapest thing I bought" (audit 1030 Z31): the size word, the
#: kind of thing and, when it names one, the note or category it is in.
_MOST = re.compile(
    r"^what(?:'s| is| was| were)? (?:my |the |our )?(?P<size>biggest|largest|highest|greatest|smallest|cheapest|lowest|priciest|most expensive|least expensive|costliest) "
    r"(?P<noun>\S.*)$",
    re.I,
)
_SMALL = frozenset({"smallest", "cheapest", "lowest", "least expensive"})
_KINDS = frozenset({"expense", "expenses", "cost", "costs", "bill", "bills", "purchase", "purchases", "payment", "payments", "spend", "spending", "thing", "item", "amount", "buy", "bought", "paid", "spent"})
_AMOUNT_SIZES = frozenset({"biggest", "largest", "highest", "greatest", "smallest", "lowest"})
_SCOPE_AT = frozenset({"in", "on", "from", "of"})


def _most_read(question: str) -> tuple[str, list[str]] | None:
    """(the size word, the scope's words) of a superlative about amounts, or None."""
    m = _MOST.match(" ".join(composer_lists._q(question).split()))  # noqa: SLF001
    if not m:
        return None
    words = m.group("noun").lower().split()
    at = next((i for i, w in enumerate(words) if w in _SCOPE_AT), len(words))
    if not set(words[:at]) & _KINDS:
        return None
    return m.group("size").lower(), [w for w in words[at + 1:] if w not in _DROP]


def asks_most(question: str) -> bool:
    return _most_read(question) is not None


def _holds_none(out, views: list, scope: list[str]) -> bool:  # noqa: ANN001
    """The named note is there and holds no amount: said, not guessed at."""
    stems = {w for w in composer._words(" ".join(scope)) if w}  # noqa: SLF001
    if not (stems and (noted := _by_note(views, stems))):
        return False
    out.lines.append(f"{composer_lists._title(noted[0])} holds no amounts.")  # noqa: SLF001
    return True


def most(out, question: str, views: list, today: date) -> bool:  # noqa: ANN001
    """The biggest or smallest amount in the named note, or among those spent."""
    read = _most_read(question)
    if read is None:
        return False
    size, scope = read
    items = _items_for(views, scope)[0] if scope else composer_money.spent_only(composer_money._items(views), today)  # noqa: SLF001
    if not items:
        return _holds_none(out, views, scope)
    #: A dollar and a pound are not ranked: composer_money says the biggest of each currency.
    if len({i.symbol for i in items}) > 1:
        return False
    pick = (min if size in _SMALL else max)(items, key=lambda i: i.value)
    where = f" in {composer_lists._title(pick.view)}" if scope or len({id(i.view) for i in items}) == 1 else ""  # noqa: SLF001
    line = f"{_label(pick)}, at {composer_money._money(pick.symbol, pick.value)}, is the {size} {'amount' if size in _AMOUNT_SIZES else 'one'}{where}."  # noqa: SLF001
    out.lines.append(line)
    composer_money._cite_all(out, [pick], line)  # noqa: SLF001
    return True


def holds_amount(question: str, text: str) -> bool:
    """Whether a note belongs in the pool of a scoped superlative ("the
    biggest expense in my budget"): it holds an amount, and the ask is one;
    or a note titled by what a cost or spend ask is about (L-chat-498)."""
    return (asks_most(question) and any(m[0] == "money" for m in recognise.measures(text))) or composer_money_kind.holds(question, text)
