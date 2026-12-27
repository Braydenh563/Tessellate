"""Emails, letters and messages written from what was said (L-chat-8402), and the word helpers the other draft files share.

A fact that was not given is a short [square-bracket] blank and never made up, because the result gets pasted and sent.
"""

from __future__ import annotations

import datetime
import re
import zlib
from dataclasses import dataclass

from tessellate.ai import composer_told
from tessellate.core import config
from tessellate.core.calendar_words import MONTH_ALT_LOWER, MONTHS_LOWER, WEEKDAY_ANY, WEEKDAYS_LOWER

#: The most of the person's own words that is ever echoed back in one part.
CAP = 200

_MONTHS = rf"(?:{MONTH_ALT_LOWER})"
_DATE = rf"(?:\d{{1,2}}(?:st|nd|rd|th)? (?:of )?{_MONTHS}|{_MONTHS} \d{{1,2}}(?:st|nd|rd|th)?)"
_ONE_WHEN = rf"(?:(?:next |this |on |last )?{WEEKDAY_ANY}(?:,? (?:the )?{_DATE})?|tomorrow|today|tonight|yesterday|(?:next|this|last) (?:week|month|weekend)|{_DATE})"
_WHEN = re.compile(rf"\b{_ONE_WHEN}(?: (?:to|until|and|-) {_ONE_WHEN})?\b", re.I)
_TIME = re.compile(r"\b(?:at |from )?(\d{1,2}(?::\d\d)? ?(?:am|pm)|\d{1,2}:\d\d|noon|midday)\b", re.I)
_PLACE = re.compile(r"\bat (my (?:place|house|flat)|the [a-z]{2,20}(?: [a-z]{2,20})?|(?-i:[A-Z])[\w']{1,20}(?: (?-i:[A-Z])[\w']{1,20})?)")
_MONEY = re.compile(r"(?:[$£€]\s?\d[\d,]{0,12}(?:\.\d\d)?|\b\d[\d,]{0,12}(?:\.\d\d)? (?:dollars|pounds|euros|bucks)\b)", re.I)
_PROPER = re.compile(
    rf"\b(?:{WEEKDAY_ANY}s?|spanish|french|german|italian|japanese|chinese|english|january|february|"
    rf"march(?=\s\d)|april|june|july|august|september|october|november|december|christmas|easter)\b",
    re.I,
)


def clip(text: str) -> str:
    """One echoed part: single spaced, without the characters that would break Markdown, and never long."""
    flat = " ".join(str(text or "").split()).strip(" ,.;:!?-\"'")
    flat = re.sub(r"[{}<>`*#|\[\]]", "", flat).replace("\u2014", ",").replace("–", "-").replace("!", "")
    return flat if len(flat) <= CAP else flat[:CAP].rsplit(" ", 1)[0]


def proper(text: str) -> str:
    """Days, months and "I" capitalised, the rest as it was typed."""
    out = _PROPER.sub(lambda m: m[0].capitalize(), text)
    out = re.sub(r"\bi(?=\b|')", "I", out)
    out = re.sub(r"\bill (?=(?:ring|call|text|be|come|get|see|bring|send|pick|do|have|let|meet|pay|take|give|make|try|go|catch|speak|talk|drop)\b)", "I'll ", out, flags=re.I)
    out = re.sub(r"(\d{1,2}(?:st|nd|rd|th)? (?:of )?)(march|may)\b", lambda m: m[1] + m[2].capitalize(), out, flags=re.I)
    out = re.sub(r"\b(with|to|from|and|for|called|named) (?!our\b)([a-z]{3,12})(?= |$|[,.?])", lambda m: m[0] if _is_word(m[2]) else f"{m[1]} {m[2].capitalize()}", out)
    return re.sub(
        r"\b(im|ive|cant|wont|dont|isnt|doesnt|didnt)\b",
        lambda m: {
            "im": "I'm",
            "ive": "I've",
            "cant": "can't",
            "wont": "won't",
            "dont": "don't",
            "isnt": "isn't",
            "doesnt": "doesn't",
            "didnt": "didn't",
        }[m[0].lower()],
        out,
        flags=re.I,
    )


def upper_first(text: str) -> str:
    return text[:1].upper() + text[1:]


def sentence(text: str) -> str:
    """The words as one sentence."""
    out = upper_first(proper(clip(text)))
    return out + "." if out and out[-1] not in ".?" else out


def article(word: str) -> str:
    """ "a" or "an" by the sound that follows, as far as spelling tells it."""
    low = word.lower()
    if low.startswith(("hour", "honest", "honour", "heir")):
        return "an"
    if low.startswith(("uni", "use", "user", "euro", "one", "ewe")):
        return "a"
    return "an" if low[:1] in "aeiou" else "a"


#: How the piece should come across, said after what it should say.
_MANNER = re.compile(r"[\s,]+(?:but )?(?:without (?:it |me |this )?(?:sounding|being|coming (?:across|off)|seeming) (?:too |like |as )*[\w' -]{3,40}|(?:in a |and )?(?:not (?:too|so) \w+)|(?:in a )(?:nice|kind|polite|friendly|calm|gentle|professional) way|(?<=,)\s*(?:keep it |make it |and )?(?:friendly|polite|casual|formal|informal|warm|short|funny|kind|firm|light|simple)(?: (?:and|but) \w+| (?:not|nothing) (?:too )?\w+)?)(?=$|[.,!?])", re.I)


@dataclass(frozen=True)
class Ask:
    """The writing request, its parts read once. `text` keeps the case typed."""

    text: str
    low: str
    seed: str = ""

    def __post_init__(self) -> None:
        """How it should come across is not part of what it says: "without sounding annoyed" was written into the text."""
        for name in ("text", "low"):
            object.__setattr__(self, name, _MANNER.sub("", composer_told.spelled(getattr(self, name))))

    def has(self, pattern: str) -> bool:
        return re.search(pattern, self.low) is not None

    def find(self, pattern: str) -> str:
        """The first group of `pattern`, cut from the typed text so names keep their capitals."""
        found = re.search(pattern, self.text, re.I)
        return clip(found[1]) if found and found[1] else ""

    def told(self) -> str:
        """What was told after the ask, as sentences in the writer's own voice; "" when nothing was."""
        return composer_told.as_sentences([proper(clip(c)) for c in composer_told.told(self.text)])

    def when(self) -> str:
        found = _WHEN.search(self.text)
        return proper(clip(found[0])) if found else ""

    def time(self) -> str:
        found = _TIME.search(self.text)
        return found[1].replace(" ", "") if found else ""

    def place(self) -> str:
        found = _PLACE.search(self.text)
        return clip(found[1]) if found else ""

    def money(self) -> str:
        found = _MONEY.search(self.text)
        return clip(found[0]) if found else ""


# -- who it is to -------------------------------------------------------------

_RELATIONS = {
    "hiring manager": "Dear hiring manager",
    "recruiter": "Dear [name]",
    "boss": "Hi [boss's name]",
    "manager": "Hi [manager's name]",
    "landlord": "Dear [landlord's name]",
    "landlady": "Dear [landlady's name]",
    "teacher": "Dear [teacher's name]",
    "professor": "Dear Professor [name]",
    "lecturer": "Dear [lecturer's name]",
    "tutor": "Hi [tutor's name]",
    "principal": "Dear [principal's name]",
    "mum": "Hi Mum",
    "mom": "Hi Mom",
    "dad": "Hi Dad",
    "grandma": "Dear Grandma",
    "grandpa": "Dear Grandpa",
    "nan": "Dear Nan",
    "grandad": "Dear Grandad",
    "granddad": "Dear Granddad",
    "granny": "Dear Granny",
    "aunt": "Dear [aunt's name]",
    "uncle": "Dear [uncle's name]",
    "best friend": "Hey [name]",
    "friend": "Hi [name]",
    "mate": "Hey [name]",
    "colleague": "Hi [name]",
    "coworker": "Hi [name]",
    "neighbour": "Hi [neighbour's name]",
    "neighbor": "Hi [neighbor's name]",
    "group chat": "Hi all",
    "group": "Hi all",
    "class": "Hi all",
    "delivery driver": "Hello",
    "courier": "Hello",
    "postman": "Hello",
    "cleaner": "Hi [name]",
    "team": "Hi all",
    "everyone": "Hi all",
    "staff": "Hi all",
    "client": "Dear [client's name]",
    "customer": "Dear [customer's name]",
    "company": "Hello",
    "council": "Dear Sir or Madam",
    "bank": "Dear Sir or Madam",
    "doctor": "Dear Dr [name]",
    "partner": "Hi love",
    "wife": "Hi love",
    "husband": "Hi love",
    "girlfriend": "Hi love",
    "boyfriend": "Hi love",
    "brother": "Hey [name]",
    "sister": "Hey [name]",
    "flatmate": "Hey [name]",
    "roommate": "Hey [name]",
    "parents": "Hi Mum and Dad",
}
_NOT_NAMES = frozenset(
    "a an the my our his her their your some this that it me us them him you "
    "work school leave friday monday tuesday wednesday thursday saturday sunday "
    "tomorrow today next last asking saying about for to say tell thank invite being missing late not being sick off refund help new "
    "email letter message text note card short long formal casual friendly polite firm quick nice funny birthday party dinner lunch wedding "
    "i i'm im i'll i've declining mr mrs ms miss mx dr santa's job role position company time "
    "money rent work sorry attending coming getting having passing winning taking making sending".split()
)


def relation(ask: Ask) -> str:
    """The relation word the letter goes to: the one named first after "to", "for" or the asking verb."""
    words = "|".join(sorted(_RELATIONS, key=len, reverse=True))
    found = re.search(
        rf"\b(?:to|for|email|text|message|ask|asking|tell|thank|thanking|invite|inviting|congratulate) (?:(?:my|the|our|a|an) )?({words})s?\b",
        ask.low,
    )
    return found[1] if found else next(iter(re.findall(rf"\b(?:my|our) ({words})\b", ask.low)), "")


_THEN_SAID = re.compile(r" (?:asking|saying|telling|thanking|to (?:say|ask|tell|thank))\b", re.I)


def name_of(ask: Ask) -> str:
    """A person's name: after "to", "for" or the asking verb, or after the relation ("my friend Sam")."""
    for pattern in (
        r"\b(?:to|for|email|text|message|tell|ask|asking|thank|thanking|invite|congratulate|dear) (?=(?!my |the |our )([A-Za-z][a-z'-]{1,20})\b)",
        r"\bmy (?:[a-z]+ )?(?:friend|colleague|boss|teacher|landlord|neighbour|mate|brother|sister) ([A-Z][a-z'-]{1,20})\b",
    ):
        for found in re.finditer(pattern, ask.text):
            word = found[1]
            plain = word.lower() in _NOT_NAMES or word.lower() in _RELATIONS or (word.islower() and word.endswith("ing"))
            #: "a text to tom asking for it back": what comes after says "tom" is who it is to, not the cat.
            if not plain and (word[0].isupper() or not _is_word(word) or _THEN_SAID.match(ask.text, found.end(1))):
                return word.capitalize()
    return ""


def _is_word(word: str) -> bool:
    from tessellate.ai import composer_reference as reference

    return reference.is_word(word)


# -- the shape of a letter ----------------------------------------------------


@dataclass
class Letter:
    subject: str
    body: list[str]
    close: str = "Thanks"
    greeting: str = ""
    offer: str = "Say if you want it shorter or more formal."


_SPOKEN = r"\b(?:text|message|sms|whatsapp|card|dm)\b"


def greeting(ask: Ask) -> str:
    who, name = relation(ask), name_of(ask)
    titled = re.search(r"\b(mr|mrs|ms|miss|mx|dr)\.? (?!(?:for|about|to|asking|saying|and|who)\b)([a-z][a-z'-]{1,20})\b", ask.text, re.I)
    if titled:
        return f"Dear {titled[1].capitalize()} {upper_first(titled[2])}"
    if name:
        lead = "Dear" if ask.has(r"\bformal\b|\bletter\b") or who in ("landlord", "professor", "client") else "Hi"
        return f"{lead} {name}"
    hello = _RELATIONS.get(who, "Hi [name]")
    #: "aunt meera": the relation and their name are what they are called.
    if who in ("aunt", "uncle", "auntie", "grandma", "grandpa", "cousin") and (known := re.search(rf"\b{who} (?!(?:for|about|that|to|saying|and|who|on|in|please)\b)([a-z][a-z'-]{{1,20}})\b", ask.low)):
        return f"Dear {who.capitalize() + ' ' if who != 'cousin' else ''}{known[1].capitalize()}"
    if ask.has(r"\bformal\b"):
        return hello.replace("Hi ", "Dear ", 1).replace("Hey ", "Dear ", 1)
    return hello


def _by_hand(ask: Ask) -> bool:
    """A note through the door has no subject line."""
    return ask.has(r"\bnotes? (?:to|for) ") and not ask.has(r"\bemail\b")


def render(ask: Ask, letter: Letter) -> str:
    """The letter as Markdown. A text message has no subject line and no formal close."""
    spoken = ask.has(_SPOKEN) and not ask.has(r"\bemail\b|\bletter\b")
    close = "Yours sincerely" if ask.has(r"\bformal\b") else letter.close
    if ask.has(r"\bcasual\b|\binformal\b") and close in ("Kind regards", "Yours sincerely", "Thank you"):
        close = "Cheers"
    body = letter.body[:2] if ask.has(r"\b(?:short|brief|quick)\b") else letter.body
    parts = [] if spoken or _by_hand(ask) or not letter.subject else [f"**Subject:** {upper_first(letter.subject)}"]
    parts.append(f"{letter.greeting or greeting(ask)},")
    parts += body
    if close and not (spoken and close in ("Thanks", "Sincerely", "Kind regards")):
        parts.append(f"{close},\\\n[your name]")
    if letter.offer and not spoken:
        parts.append(f"*{letter.offer}*")
    return "\n\n".join(parts)


# -- reasons and topics -------------------------------------------------------


def reason(ask: Ask) -> str:
    """The reason given ("because my car broke down"), as a clause in the writer's own voice."""
    found = ask.find(r"\b(?:because|since|as|cos|coz|cause) ((?:i|my|the|we|our|there|it|a|an|of)\b.{2,200})") or ask.find(
        r",\s*((?:i|i've|i'm|im|my|we|our) (?:was|were|am|have|had|got|been|'ve|is|are|can't|cant|couldn't|broke|lost|missed)?\b.{2,120})$")
    return proper(found.removeprefix("of ")) if found else ""


def to_you(text: str) -> str:
    """Words about the reader turned to speak to them: "if he can fix his fence" is "if you can fix your fence"."""
    for before, after in (("is", "are"), ("has", "have"), ("was", "were"), ("does", "do")):
        text = re.sub(rf"\b(?:he|she|they) {before}(n't)?\b", lambda m, a=after: f"you {a}{m[1] or ''}", text)
    text = re.sub(r"\b(?:he|she) (\w{2,}[^s\W])s\b", r"you \1", text)
    text = re.sub(r"\b(?:his|her|their)\b", "your", _HER_ALONE.sub("you", text))
    return re.sub(r"\b(?:he|she|they|him|them)\b", "you", text)


#: "I'll ring her tonight": the person, not what is theirs, so it is "you" and never "your".
_HER_ALONE = re.compile(rf"\bher(?=$|[.,;!?]| (?:tonight|today|tomorrow|later|soon|back|now|at|on|in|after|before|when|if|and|but|for|to|this|next|about|{WEEKDAY_ANY})\b)", re.I)


#: "asking them", "to ask", "ask my manager": the words that come before what is being asked.
_ASK = r"(?:asking|to ask|^ask)(?: (?:my|the|our) [\w']+)?(?: (?:him|her|them))?"

_TOPIC = (
    (rf"\b{_ASK} (?:if|whether) (.+)", "I wanted to ask whether {}."),
    (rf"\b{_ASK} for (.+)", "I'm writing to ask for {}."),
    (rf"\b{_ASK} to (.+)", "Could you please {}?"),
    (r"\b(?:asking|to ask) (?:him |her |them )?about (.+)", "I wanted to ask about {}."),
    (
        r"\b(?:saying|to say|announcing|informing (?:him|her|them)|telling (?:him|her|them)|to tell (?:him|her|them)|to let (?:him|her|them) know)(?: that)? (.+)",
        "I wanted to let you know that {}.",
    ),
    (r"\bto (introduce|announce) (.+?)(?= to (?:our |the )?(?:customers|clients|team|staff)\b|$)", "I'm writing to {} {}."),
    (r"\b(?:about|regarding|re|concerning) (.+)", "I'm writing about {}."),
    (r"\b(?:to|for) (?:(?:my|the|our) )?[\w'-]+ that (.+)", "I wanted to let you know that {}."),
    (r"^(?:write (?:a |an )(?=(?:text|message|e-?mail) (?:my|the|our)\b))?(?:text|message|tell|e-?mail|let) (?:my|the|our) (?:[\w'-]+ ){1,3}(?:know )?that (.+)", "{}."),
    (
        r"^(?:text|message|tell|e-?mail) (?:(?:my|the|our) )?[\w'-]+ (?:that "
        r")?((?:i|i'm|im|i'll|we|we're|can't|cant|can|could|are|do|don't|running)\b.+)",
        "{}.",
    ),
)


#: "it has moved to 7pm and bring a light shirt": news, then a thing asked of them.
_AND_DO = re.compile(r"(?:,| and|, and) (?:please )?(?=(?:bring|wear|let (?:me|us) know|remember|don't forget|come|meet|text|reply|tell|call|ring)\b(?! (?:to|it)\b))", re.I)


def topic(ask: Ask) -> tuple[str, str]:
    """(the sentence that states the purpose, the bare words of it)."""
    for pattern, frame in _TOPIC:
        found = re.search(pattern, ask.text, re.I)
        if found:
            parts = [clip(g) for g in found.groups()]
            words = parts[-1]
            words = re.sub(r"^(?:that )", "", to_you(words))
            words = _AND_DO.sub(". Please ", words)
            said = upper_first(frame.format(*parts[:-1], proper(words)))
            return (said[:-1] + "?" if re.match(r"(?:Can|Could|Are|Do) ", said) else said), words
    return "", ""


# -- the kinds ----------------------------------------------------------------


def _notice(ask: Ask) -> Letter:
    """A note through the neighbours' doors about a party or building work."""
    works = ask.has(r"\bbuild\w*|\bworks?\b|\bdrill|\brenovat|\bscaffold")
    when = ask.when() or "[date]"
    on = when if re.match(r"(?i)next |this |tomorrow|today|tonight", when) else f"on {when}"
    thing = "having some building work done" if works else "having a party"
    ends = "It should run from [start time] to [end time]" if works else "We'll turn the music down by [time] and keep people inside after that"
    body = [f"Just to let you know that we're {thing} {on}, so there may be some noise. {ends}.",
            f"If it gets too much, please ring or text me on [your number] and I'll sort it out straight away.{'' if works else ' You are very welcome to come and say hello too.'}",
            "Thank you for bearing with us."]
    return Letter("", body, "[your name], number [your house]", "Hello neighbours", "")


def _days_off(ask: Ask) -> Letter:
    when = ask.when() or "[dates]"
    on = when if re.match(r"(?i)next |this |tomorrow|today", when) or " to " in when else f"on {when}"
    why = reason(ask)
    first = f"I'd like to take {when} off" if on == f"on {when}" else f"I'd like to take leave {on}"
    body = [
        f"{first}{f' because {why}' if why else ''}. Would that be all right?",
        "I'll make sure my work is up to date before then and hand over anything that can't wait.",
    ]
    return Letter(f"Leave request: {when}", body)


def _wishes(ask: Ask, subject: str, body: list[str], close: str = "All the best") -> Letter:
    return Letter(subject, body, close, offer="")


def _get_well(ask: Ask) -> Letter:
    body = [
        "I heard you've been unwell and I wanted to send my best. Rest up, and don't rush back into things.",
        "If I can bring anything round or take something off your plate, just say.",
    ]
    return _wishes(ask, "Get well soon", body, "Thinking of you")


def _farewell(ask: Ask) -> Letter:
    body = [
        "I can't let you go without saying thank you. It's been a pleasure working with you, and you've made the place better.",
        "I hope the next chapter is everything you want it to be. Please stay in touch.",
    ]
    return _wishes(ask, "Farewell and good luck", body)


def _new_year(ask: Ask) -> Letter:
    body = ["Happy new year. I hope it brings you good health, good company and a few pleasant surprises."]
    return _wishes(ask, "Happy new year", body)


#: "Priya covers invoices": who has what while the writer is away.
_COVERS = re.compile(r"\b(?:and )?([A-Z][a-z'-]{1,20}) (?:covers|is covering|will (?:cover|handle|deal with|look after)|is handling|handles|looks after) (?:the |my )?([\w ]{3,30}?)(?=$|[,.]| and\b| while\b)")


#: "21-22 january", "from 3 to 7 May": the days away, so the day back is the next working one after the last.
_SPAN_AWAY = re.compile(rf"\b(?P<first>\d{{1,2}})(?:st|nd|rd|th)?(?: (?P<m1>{'|'.join(MONTHS_LOWER)}))? ?(?:-|\u2013|to|until|and) ?(?P<last>\d{{1,2}})(?:st|nd|rd|th)? (?P<m2>{'|'.join(MONTHS_LOWER)})\b", re.I)


def _back_after(found: re.Match) -> tuple[str, str]:
    """(the days away as said, the first working day after them)."""
    today = config.loaded_user_now().date()
    month = MONTHS_LOWER.index(found["m2"].lower()) + 1
    try:
        last = datetime.date(today.year, month, int(found["last"]))
        last = last.replace(year=last.year + 1) if last < today else last
    except ValueError:
        return "", ""
    back = last + datetime.timedelta(days=1)
    while back.weekday() > 4:
        back += datetime.timedelta(days=1)
    first = f"{found['first']}{' ' + found['m1'].capitalize() if found['m1'] else ''}"
    return f"from {first} to {int(found['last'])} {found['m2'].capitalize()}", f"{WEEKDAYS_LOWER[back.weekday()].capitalize()} {back.day} {MONTHS_LOWER[back.month - 1].capitalize()}"


def _away(ask: Ask) -> Letter:
    days, back = _back_after(span) if (span := _SPAN_AWAY.search(ask.text)) else ("", "")
    until = back or ask.when() or "[return date]"
    cover = (ask.find(r"\b(?:go(?:es)?|contact|speak|talk|ask|email|call|ring|directed|sent?|forwarded)(?: \w+){0,2}? (?:to )?([a-z][a-z'-]{1,20})$") or ask.find(r"\burgent\b.*?\b(?:to|contact|ask|email|call|ring) ([a-z][a-z'-]{1,20})\b") or ask.find(r"\b(?:contact|email|call|ring) (?!me\b|my\b|us\b|the\b|for\b)([a-z][a-z'-]{1,20})\b") or "[name]").removeprefix("to ")
    cover = cover if cover.startswith("[") else upper_first(cover)
    body = [
        f"Thanks for your message. I'm away {days or 'at the moment'} and will be back on {until}.",
        f"I'll reply when I return. If it's urgent, please contact {cover} at [email].",
    ]
    if found := _COVERS.search(ask.text):
        body[1] = f"I'll reply when I return. For {found[2].strip()}, please contact {found[1]} at [email]."
    return Letter("Out of office", body, "Kind regards", "Hello")


#: What is called off with a friend, as against a subscription ended with a company.
_PLANS = r"(?:dinner|lunch|brunch|breakfast|drinks|coffee|plans|catch[- ]?up|meet[- ]?up|visit|date|cinema|movie night|game|walk)(?!\s+(?:club|membership|subscription|plan|delivery|box))"


def _cancel(ask: Ask) -> Letter:
    what = ask.find(r"\bcancel(?:ling)? (?:my |the |our |a |an )?([\w ]{3,40}?)(?= because| as\b| from\b| on\b|$|[,.])") or "[what you're cancelling]"
    why = reason(ask)
    if plan := re.search(rf"\b{_PLANS}\b", what, re.I):
        when = f" {ask.when()}" if ask.when() else ""
        sorry = [f"Sorry, I need to cancel {plan[0].lower()}{when}{f' because {why}' if why else ''}.", "Can we find another time?"]
        return Letter(f"Cancelling {plan[0].lower()}", sorry, "Thanks")
    body = [
        f"I'd like to cancel my {what}, starting {ask.when() or 'as soon as possible'}{f', because {why}' if why else ''}.",
        ("Please confirm that it has been cancelled and that no further payments will be taken. My account details are [account or member number]."),
    ]
    return Letter(f"Cancel my {what}", body, "Kind regards")


def _appointment(ask: Ask) -> Letter:
    whom = ask.find(r"\b(doctor|dentist|physio|vet|hairdresser|optometrist)")
    body = [
        f"I'd like to book an appointment{f' with the {whom.lower()}' if whom else ''}. It's about [reason].",
        f"Would {ask.when() or '[day]'} at {ask.time() or '[time]'} suit? If not, please send me the next times you have free.",
    ]
    return Letter("Appointment request", body, "Kind regards", "Hello")


def _speech(ask: Ask) -> Letter:
    who = re.sub(r"(?i)^(?:an? |the )?(?:retirement|wedding|birthday|farewell|party|leaving do)$", "", ask.find(r"\bfor (?:my |an? |the )?([\w' ]{2,30}?)(?= at\b| on\b|$|[,.])")) or "[name]"
    who = re.sub(r"(?i)'?s? (?:the )?(?:\d+(?:st|nd|rd|th)(?: birthday)?|birthday|wedding|retirement|farewell)$", "", who)
    who = f"[{who.lower()}'s name]" if who.lower().split()[-1] in _RELATIONS else upper_first(who)
    occasion = next((o for o in ("wedding", "birthday", "farewell", "retirement") if ask.has(o)), "birthday" if ask.has(r"\d(?:st|nd|rd|th)\b(?! anniversary)") else "celebration")
    told = ask.told()
    if known := re.search(r"I've (?:known|met) (?:him|her|them) ([^.]+)\.\s*", told):
        told = told.replace(known[0], "").strip()
    body = [
        f"Good evening, everyone. For those who don't know me, I'm [your name], and I've {f'known {who} {known[1]}' if known else f'had the luck of knowing {who} for [how long]'}.",
        f"{told} None of us would change a thing." if told else "The first thing you learn is that [a quality you love]. I saw it best when [a short true story, one minute at most].",
        f"A {occasion} is a good moment to say what we don't often say: we're very glad you're in our lives.",
        f"So please raise your glasses. To {who}.",
    ]
    return Letter("", body, "", "Friends and family", "Say who it is and share one memory and I'll shape it around that.")


def _moving_out(ask: Ask) -> Letter:
    when = ask.when() or "[date]"
    body = [
        f"Please accept this as written notice that I'll be moving out of [address]. My last day will be {when}.",
        "Could you let me know what you need from me for the final inspection, the keys and the return of my bond?",
        "Thank you for your help during the tenancy.",
    ]
    return Letter("Notice that I'm moving out", body, "Kind regards")


def _sick(ask: Ask) -> Letter:
    when = ask.when() or "today"
    ill = ask.find(r"\b(flu|cold|migraine|fever|stomach bug|food poisoning|headache|covid)\b")
    named = {"flu": "the flu", "covid": "covid"}.get(ill.lower()) or (f"{article(ill)} {ill.lower()}" if ill else "")
    unwell = ask.has(r"\b(?:sick|ill|unwell)\b")
    given = reason(ask)
    why = given if given and not (named and re.match(r"I have\b", given)) else (f"I've got {named}" if named else "I'm not well" if unwell else "[reason]")
    after = (
        "I'll keep an eye on anything urgent when I can, and I'll let you know how I'm going by tomorrow morning."
        if named or unwell
        else "I'll make sure anything urgent is covered, and you can reach me on [phone or email] if needed."
    )
    body = [
        f"I won't be able to work {when} because {why}.",
        after,
    ]
    return Letter(f"Sick day: {when}" if named or unwell else f"Away {when}", body)


def _resign(ask: Ask) -> Letter:
    notice = ask.find(r"\b((?:\d+|one|two|three|four) (?:weeks?|months?)(?:'|s)? notice)") or "[notice period] notice"
    notice = re.sub(r"(weeks|months)'? notice", r"\1' notice", notice)
    last = ask.when()
    body = [
        f"Please accept this as formal notice of my resignation from my role as [job "
        f"title]. I'm giving {notice}, so my last day will be {last or '[last day]'}.",
        "Thank you for the opportunities and support I've had here. I've learnt a lot and I've valued working with the team.",
        "I'll do what I can to make the handover smooth. Please tell me what you'd like finished or passed on before I go.",
    ]
    return Letter("Resignation", body, "Kind regards")


def _complaint(ask: Ask) -> Letter:
    what = (
        ask.find(r"\b(?:about|regarding|because|over) (.+)")
        or ask.find(r"\bcomplaint (?:letter |email )?(?:for|to [\w' ]{2,30}? about) (.+)")
        or "[the problem]"
    )
    what = proper(re.sub(r"^(?:the|a) (?=noise|service)", "the ", what))
    if (told := composer_told.to_them(ask.told())) and "[" in what:
        put_right = "refund what I'm owed" if ask.has(r"\bcharg\w+|\bbill\w*|\bpaid\b|\bpayment\b|\bmoney\b") else "put it right"
        body = ["I'm writing to make a complaint.", told[:1].upper() + re.sub(r"(?<=\. )y", "Y", told[1:]), f"Please {put_right} and confirm in writing within 14 days. I have kept a record and can send details if that helps."]
        return Letter("Complaint", body, "Yours sincerely", "Dear Sir or Madam" if not (name_of(ask) or relation(ask)) else "")
    if ask.has(r"\b(?:deliver\w*|order|parcel|package)\b"):
        body = [
            "I'm writing about order [order number], placed on [date]. It was due on [promised date] and " + ("has still not arrived." if not ask.has(r"\bdamaged|\bbroken|\bwrong") else "arrived [damaged, or not as ordered]."),
            "The delay has meant [what it stopped you doing]. [If you've already contacted them, say when and what they said.]",
            "Please confirm by [date] when it will arrive, and refund the delivery charge. If it can't be here by then, I'd like the order cancelled and refunded in full.",
        ]
        return Letter("Complaint about order [order number]", body, "Yours sincerely", "Dear Sir or Madam")
    body = [
        f"I'm writing to complain about {what}.",
        "This started on [date]. It has not been acceptable, and I would like it put right.",
        "Please tell me within 14 days what you will do to fix it. I have kept a record and can send details if that helps.",
    ]
    return Letter(f"Complaint about {what}"[:90], body, "Yours sincerely", "Dear Sir or Madam" if not (name_of(ask) or relation(ask)) else "")


def _apology(ask: Ask) -> Letter:
    what = ask.find(r"\b(?:sorry|apologi[sz]\w*|apology)\b.*?\b(?:for|about) (?!my (?:boss|friend|manager|teacher|mum|dad)\b)(.+)")
    what = proper(re.sub(r"^an? ", "the ", what)) if what else "what happened"
    if owned := ask.find(r"\b(?:sorry|apologi[sz]\w*)(?: to (?:my |a |an |the |our )?\w+(?: \w+)?)?(?: that| because| for)? (i (?:forgot|missed|broke|lost|was|didn't|couldn't|can't|never|ruined|spilt|spilled|shouted|snapped)\b.*)"):
        done = re.sub(r"\b(?:their|his|her)\b", "your", re.sub(r"\bi\b", "I", owned))  # said to the person it is about
        return Letter("Sorry", [f"I'm so sorry {done}. That's on me, and you deserved better.", "I'd like to make it up to you: [coffee, dinner, your pick]?"], "Love" if relation(ask) in _CLOSE else "", offer="")
    if relation(ask) in _CLOSE or ask.has(_SPOKEN) and not ask.has(r"\b(?:boss|manager|client|customer|teacher|formal)\b"):
        late = "You shouldn't have been left waiting. I'll set off earlier next time." if ask.has(r"\blate\b") else "You didn't deserve that, and I'll do better."
        return Letter("Sorry", [f"I'm so sorry for {what}. That's on me. {late}", "Let me make it up to you: [coffee, dinner, your pick]?"], "", offer="")
    body = [
        f"I'm really sorry for {what}. That was my fault, and I understand why it would be frustrating.",
        "I'm going to make sure it doesn't happen again. If there's anything I can do to put it right, please tell me.",
    ]
    return Letter(f"Apology for {what}"[:90], body, "Sincerely")


def _thanks(ask: Ask) -> Letter:
    if ask.has(r"\bteacher\b") and ask.has(r"\b(?:kids?|child(?:ren)?|son|daughter)'?s?\b"):
        body = ["Thank you for everything you've done for [child's name] this term. Your patience and encouragement have made a real difference, and it shows at home.",
                "I hope you get a restful break. You've earned it."]
        return Letter("Thank you", body, "With thanks", offer="")
    what = ask.find(r"\b(?:thank\w*(?: you)?|thanks)\b.*?\bfor (?!(?:my )?(?:boss|friend|manager|teacher|mum|mom|dad|grandma|grandpa|nan)\b)(.+)")
    if told := composer_told.to_them(ask.told()):
        return Letter("Thank you", [f"Thank you so much. {upper_first(told)}", "It has made a real difference, and I didn't want to let it pass without saying so."], "With thanks", offer="")
    what = proper(re.sub(r"^(all (?:of )?)?(?:his|her|their) ", r"\1your ", what)) if what else "your help"
    body = [
        f"Thank you so much for {what}. It made a real difference, and I didn't want to let it pass without saying so.",
        "I really appreciate the time and care you put in.",
    ]
    return Letter(f"Thank you for {what}"[:90], body, "With thanks")


def _invite(ask: Ask) -> Letter:
    event = ask.find(
        r"\b(?:to|for) (?:a |an |my |our |the )?((?:[\w']+ ){0,2}(?:party|dinner|lunch|"
        r"wedding|barbecue|bbq|drinks|meeting|shower|picnic|brunch|housewarming|graduation))\b"
    )
    event = event or ask.find(r"\b((?:birthday |engagement )?(?:party|dinner|lunch|wedding|barbecue|bbq|drinks|picnic|brunch|housewarming|graduation|baby shower)) invit")
    event = event or ask.find(r"\binvit\w+ (?:[\w' ]{0,30}?)\bto (?!my [\w]+ )(.{3,80})") or "[event]"
    mine = (
        "our"
        if ask.has(rf"\bour (?:[\w']+ )?{re.escape(event.split()[-1].lower())}\b")
        else "my"
        if ask.has(rf"\bmy (?:[\w']+ )?{re.escape(event.split()[-1].lower())}\b")
        else ""
        if event.split()[-1].lower() in ("dinner", "lunch", "drinks", "brunch")
        else article(event)
    )
    where = ask.place() or "[place]"
    when = upper_first(re.sub(r"^on ", "", ask.when())) or "[date]"
    body = [
        " ".join(f"I'd love you to come to {mine} {event}.".split()),
        f"**When:** {when}, {ask.time() or '[time]'}\\\n**Where:** {where}",
        "Let me know by [reply date] if you can make it. It would be great to have you there.",
    ]
    return Letter(f"You're invited: {event}", body, "Hope to see you", offer="")


def _congrats(ask: Ask) -> Letter:
    what = ask.find(
        r"\b(?:on|for) (?!my (?:friend|boss|colleague|brother|sister)\b)((?:getting|"
        r"passing|winning|the|their|his|her|your|a|an|having|being|finishing)\b.{1,120})"
    )
    what = re.sub(r"^(?:their|his|her) ", "your ", what) or "your news"
    body = [
        f"Congratulations on {proper(what)}. That's wonderful news, and you've earned it.",
        "I'm really happy for you. I hope you take a moment to enjoy it.",
    ]
    return Letter(f"Congratulations on {proper(what)}"[:90], body, "All the best", offer="")


def _birthday(ask: Ask) -> Letter:
    age = ask.find(r"\b(\d{1,3})(?:st|nd|rd|th)\b") or ask.find(r"\bturning (\d{1,3})\b")
    nth = f"{age}{'th' if age[-2:] in ('11', '12', '13') else {'1': 'st', '2': 'nd', '3': 'rd'}.get(age[-1], 'th')} " if age else ""
    wishes = (
        "I hope your day is full of good food, good company and at least one lovely surprise.",
        "I hope today is easy, happy and spent with people who make you laugh.",
        "I hope you get spoilt today, because you deserve every bit of it.",
    )
    who = relation(ask)
    dear = f" I'm so lucky to have you as my {who}." if who in ("sister", "brother", "mum", "mom", "dad", "grandma", "grandpa", "grandad", "granddad", "granny", "nan", "best friend", "wife", "husband") else ""
    body = [f"Happy {nth}birthday.{dear} {wishes[zlib.crc32(f'{ask.seed}|{ask.low}'.encode()) % len(wishes)]} Here's to a brilliant year ahead."]
    return Letter(
        f"Happy {nth}birthday",
        body,
        "Love" if who in _CLOSE else "All the best",
        offer="",
    )


def _condolence(ask: Ask) -> Letter:
    lost = ask.find(r"\bwhose ([a-z]{3,20}) (?:has )?(?:died|passed)") or ask.find(
        (
            r"\b(?:loss of|death of|passing of|who lost|"
            r"lost) (?:their |his |her )(?!job|keys|phone|way)([\w' ]{2,40})"
        )
    )
    lost = f"your {lost}" if lost else "your loss"
    pet = ask.has(r"\b(?:dog|cat|pet|rabbit|horse)\b")
    body = [
        f"I was so sorry to hear about {lost}. I'm thinking of you.",
        "They were clearly a much loved part of your life."
        if pet
        else "There are no words that fix this, but please know you don't have to get through it alone.",
        "I'm here if you want to talk, or if it would help to have a meal dropped round or an errand done. No need to reply.",
    ]
    return Letter("Thinking of you", body, "With love" if not ask.has(r"colleague|boss|client") else "With sympathy", offer="")


_CLOSE = frozenset("mum mom dad grandma grandpa grandad granddad granny aunt uncle nan partner wife husband girlfriend boyfriend sister brother friend mate parents".split()) | {"best friend"}
_SHIFTS = r"barista|waiter|waitress|server|bar|chef|cook|kitchen|shop|retail|sales assistant|cashier|cleaner|warehouse"
#: (the job, what someone in it has done, why it appeals). Said as a draft to correct, so nothing is claimed that is not usual in the job.
_TRADES = (
    (r"barista|coffee", "made drinks to order through the morning rush, kept the machine and counter clean, and got to know the regulars", "I enjoy good coffee and the pace of a busy counter, and I like being the friendly start to someone's day."),
    (r"waiter|waitress|server|front of house|\bbar(?: staff|tender|maid|man)?\b", "looked after several tables at once, took orders accurately, and handled complaints before they grew", "I like working with people, and I enjoy a busy service that runs well."),
    (r"chef|cook|kitchen", "prepped and ran a section through service, kept to food safety rules, and cut waste", "I care about food that goes out right every time, and I work well in a team under pressure."),
    (r"retail|shop|sales assistant|cashier|store", "served customers, handled the till, and kept shelves stocked and tidy", "I like helping people find what they came in for, and I'm comfortable on my feet all day."),
    (r"clean(?:er|ing)|housekeep", "cleaned to a checklist and a deadline, looked after supplies, and was trusted with keys", "I take pride in leaving a place better than I found it, and I can work without being watched."),
    (r"warehouse|driver|courier|delivery", "picked, packed and delivered on time, followed safety rules, and kept records straight", "I'm careful, punctual and happy with physical work."),
    (r"developer|engineer|programmer|software", "built and maintained software used every day, reviewed code with others, and fixed faults at the cause", "I like solving real problems with simple, well tested code, and your work on [product] caught my eye."),
    (r"design", "took work from a rough brief to a finished design, tested it with real people, and handed it over clearly", "I like making things clear and pleasant to use, and your work on [product] caught my eye."),
    (r"teach|tutor|teaching assistant", "planned lessons for mixed abilities, kept a calm room, and helped students who had fallen behind", "I like the moment something finally makes sense to a student, and I'd like to give more of them that."),
    (r"nurse|carer|care (?:worker|assistant)|support worker", "gave day to day care with patience and respect, kept accurate notes, and worked closely with families", "I want work that makes someone's day easier, and I take that trust seriously."),
    (r"reception|admin|office|assistant|secretary", "answered calls and emails, kept diaries and records in order, and was the first face visitors met", "I like keeping things organised so that everyone else can get on with their work."),
    (r"market|social media|content", "planned and wrote campaigns, watched what worked, and changed what didn't", "I like finding the plain way to say why something matters, and I'd enjoy doing that for [company's product]."),
    (r"account|financ|bookkeep", "kept accurate books, closed the month on time, and explained the numbers to people who don't work with them", "I like getting figures exactly right, and I'm careful with what I'm trusted with."),
)


def _cover(ask: Ask) -> Letter:
    job = ask.find(r"\b(?:for|as) (?:a |an |the )?((?:[\w-]+ ){0,3}?[\w-]+?)(?: (?:role|job|position))?(?= at\b| with\b| because\b|$|[,.])")
    job = re.sub(r"(?:^| )(?:job|role|position)$", "", job) or "[job title]"
    firm = ask.find(r"\b(?:at|with) ((?:[\w&'.-]+ ?){1,4}?)(?=$|[,.]| as\b| because\b)") or "[company]"
    firm = firm if firm.startswith("[") else upper_first(firm)
    done, want = next(((d, w) for pattern, d, w in _TRADES if re.search(pattern, job, re.I)), ("", ""))
    if done:
        body = [
            f"I'm applying for the {job} role at {firm}. {want}",
            f"In my last role at [employer] I {done}. [One moment you're proud of, with a number if you have one.]",
            "I'm reliable, I learn quickly and I stay calm when it's busy. I'm free to work [days and hours] and could start on [date].",
            "Thank you for reading my application. I'd be glad to come in for a trial shift or a chat, and my CV is attached." if re.search(_SHIFTS, job, re.I) else "Thank you for reading my application. I'd welcome the chance to talk, and my CV is attached.",
        ]
        return Letter(f"Application for the {job} role", body, "Kind regards", "Dear hiring manager", "Change any line that isn't true of you, and add one thing you like about the place.")
    body = [
        f"I'm applying for the {job} role at {firm}. It caught my attention because it matches both what I do well and what I want to do next.",
        "In my most recent role at [current or last employer] I [one result you're "
        "proud of, with a number if you have one]. That work taught me to stay organised, "
        "communicate clearly and follow things through.",
        f"I'd bring the same care to {firm}, and I'm keen to learn how your team works.",
        "Thank you for reading my application. I'd welcome the chance to talk, and my CV is attached.",
    ]
    return Letter(
        f"Application for the {job} role",
        body,
        "Kind regards",
        "Dear hiring manager",
        "Swap in two skills from the job ad and it will read as written for them.",
    )


def _reference(ask: Ask) -> Letter:
    for_what = ask.find(r"\breference (?:letter |request )?for (?:a |an |my )?(?!my |boss|manager|teacher)([\w' ]{3,60})") or "[the role or course]"
    body = [
        f"I hope you're well. I'm applying for {for_what}, and I wondered whether you'd be willing to be a referee for me.",
        "I enjoyed working with you, especially on [project or subject], and I think you could speak fairly about how I work.",
        f"The application closes on {ask.when() or '[date]'}. I can send my CV and "
        f"the role details to make it easy. No problem at all if you'd rather not.",
    ]
    return Letter("Would you be a referee for me?", body, "Kind regards")


def _followup(ask: Ask) -> Letter:
    job = ask.find(r"\binterview for (?:a |an |the )?([\w -]{3,50}?)(?: role| position| job)?(?= at\b| on\b| last\b|$|[,.])") or "[job title]"
    when = ask.when()
    body = [
        f"Thank you for taking the time to talk with me "
        f"{'on ' + when if when and when[0].isupper() else when or 'the other day'} about the {job} role.",
        "I enjoyed hearing about the team, and our conversation about [something you discussed] made me even keener.",
        "Please let me know if there's anything else you need from me. I look forward to hearing about the next step.",
    ]
    return Letter(f"Thank you for the interview: {job}", body, "Kind regards")


_BROKEN = r"\b(?:broken|leaking|leaky|blocked|faulty|damaged|mouldy|no)\b"
#: "the boiler's been broken since tuesday": the thing, then its state.
_GONE_WRONG = re.compile(r"\b(?:the|my|our) (?P<thing>(?!landlord|agent|neighbour|council|manager)[a-z]+?(?: (?!is\b|has\b)[a-z]+?)?)(?:'s| is| has|s)?(?: been)? (?P<state>broken|leaking|leaky|blocked|faulty|damaged|mouldy|not working)\b", re.I)


def _fault(ask: Ask) -> str:
    """What needs fixing, as a noun phrase: "broken heater" is "the heater is broken"."""
    if gone := _GONE_WRONG.search(ask.low):
        return f"the {gone['thing'].strip()} is {gone['state']}"
    found = ask.find(rf"({_BROKEN} (?!since\b|for\b|and\b|again\b)[\w ]{{2,30}}?)(?=$|[,.]| in\b| and\b| since\b| for\b)")
    if found:
        state, _, thing = found.partition(" ")
        thing = re.sub(r"^(?:the|my|a) ", "", thing)
        return f"there is no {thing}" if state.lower() == "no" else f"the {thing} is {state.lower()}"
    said = ask.find(r"\b(?:the|my) ((?!landlord|agent|neighbour|council|manager)[\w ]{2,30}? (?:is|has been|isn't|won't|doesn't|keeps)\b[\w' ]{0,60})")
    if said:
        return f"the {said}"
    #: "about the leak": the fault itself; "about the boiler": the thing it is with.
    about = ask.find(r"\babout (?:the |my |a |an |some )?([\w ]{3,30}?)(?=$|[,.?!]| in\b| and\b| since\b| for\b)")
    if not about:
        return ""
    return f"there is {'' if re.search(_MASS, about) else 'a '}{about}" if re.search(_TROUBLE, about) else f"there is a problem with the {about}"


#: What goes wrong in a home by its own name, and which of those take no "a".
_TROUBLE = r"(?i)\b(?:leak|crack|draught|draft|smell|blockage|hole|short|fault|mould|mold|damp|noise|mice|rats|ants|cockroaches|condensation|water damage)$"
_MASS = r"(?i)\b(?:mould|mold|damp|noise|mice|rats|ants|cockroaches|condensation|water damage)$"


def _repair(ask: Ask) -> Letter:
    fault = _fault(ask) or topic(ask)[1] or "[what is wrong]"
    since = ask.find(r"\b(since (?:last |this )?\w{3,12}|for (?:\d+|a|two|three|a few) (?:days?|weeks?|months?))")
    since = proper(since)
    soon = ask.find(r"\b(today|tomorrow|this week|by \w+day|before the weekend|next week)\b")
    if ask.has(_SPOKEN) and not fault.startswith("["):
        been = re.sub(r"^the (.+) is (.+)$", rf"the \1 has been \2 {since}", fault) if since else fault
        return Letter("", [f"Just to let you know that {been}. Could someone come and look at it {soon or 'as soon as possible'}, please? I can be here to let them in, so tell me a time that works."], "Thanks", offer="")
    body = [
        f"I'm writing to let you know that {fault} at "
        f"[address]{f', and has been {since}' if since.startswith('for') else f' {since}' if since else ''}.",
        f"Could you please arrange a repair {soon or 'as soon as possible'}? I'm happy to give access, and [times that suit you] would work well.",
        "Please confirm when someone can come. I can send photos if that helps.",
    ]
    thing = re.sub(r"^(?:the |there is (?:no |a problem with the |a )?)|(?: is \w+)$", "", fault)
    return Letter("Repair request" if fault.startswith("[") else f"Repair request: {thing}"[:80], body, "Kind regards")


def _refund(ask: Ask) -> Letter:
    item = ask.find(r"\brefund\b[^,.]{0,30}?\b(?:for|on) (?:a |an |the |my )?(.{3,60}?)(?= because| as\b| that\b|$|[,.])") or "[item or order]"
    state = re.match(r"(?i)(broken|faulty|damaged) ", item)
    item = item[state.end() :] if state else item
    why = reason(ask) or (f"it is {state[1].lower()}" if state else "[what was wrong with it]")
    paid = ask.money() or "[amount]"
    body = [
        f"I'd like a refund of {paid} for my {item}, order [order number], bought on [date].",
        f"The reason is that {why}.",
        "Please refund the original payment method and confirm within 14 days. I can send the receipt and photos.",
    ]
    return Letter(f"Refund request: {item}", body, "Kind regards", "" if relation(ask) or name_of(ask) else "Hello")


def _extension(ask: Ask) -> Letter:
    work = (
        ask.find(
            r"\b(?:on|for) (?:the |my |our )((?:[\w-]+ ){0,3}?(?:essay|assignment|report|project|lab|homework|thesis|coursework|paper|portfolio))\b"
        )
        or "[assignment]"
    )
    until = ask.find(r"\b(?:until|till|to) ((?:next )?(?:[a-z]+day|\d{1,2}(?:st|nd|rd|th)? [a-z]+))")
    why = reason(ask) or "[a short, honest reason]"
    body = [
        f"Would it be possible to have an extension on the {work}? I'm asking because {why}.",
        f"I could hand it in by {proper(until) if until else '[new date]'}. I've "
        f"already [what you've done so far], so I'm confident I can finish it by then.",
        "Thank you for considering it.",
    ]
    return Letter(f"Extension request: {work}", body, "Kind regards")


def _intro(ask: Ask) -> Letter:
    role = ask.find(r"\b(?:as (?:a |an |the )|i'm (?:a |an |the )|i am (?:a |an |the ))([\w -]{3,50}?)(?= at\b| in\b|$|[,.])")
    role = role.removeprefix("new ")
    me = f"I'm {article(role)} {role}" if role else "I'm [your role]"
    new = "new here" if ask.has(r"\bnew\b|\bstart") else "getting in touch"
    body = [
        f"I wanted to introduce myself, as I'm {new}. My name is [your name] and {me}.",
        "I'm looking forward to working with you. Outside work I enjoy [something about you].",
        "If you've got ten minutes this week, I'd love to say hello properly and hear what you're working on.",
    ]
    return Letter("Introducing myself", body, "Kind regards")


def _payment(ask: Ask) -> Letter:
    paid = ask.money() or "[amount]"
    what = ask.find(r"\bfor (?:the )?(?!my )((?:invoice|rent|dinner|tickets?|trip|work|bill)\b[\w #-]{0,30})") or "[what it was for]"
    body = [
        f"Just a friendly reminder that {paid} for {what} is still outstanding{f', due {ask.when()}' if ask.when() else ''}.",
        "Could you send it through when you get a chance? My details are [payment details].",
        "If you've already paid, thank you, and please ignore this.",
    ]
    return Letter(f"Reminder: payment of {paid}", body)


def _decline(ask: Ask) -> Letter:
    what = ask.find(
        r"\b(?:no to|declin\w+|turn\w* down|can't make|cannot make|not (?:coming|"
        r"going) to) (?!politely)((?:the |a |an |my |their |his |her )?[\w' -]{2,60})"
    )
    what = re.sub(r"\s+(?:invite|invitation)$", "", re.sub(r"^(?:their|his|her) ", "your ", what)) or "this one"
    why = reason(ask)
    body = [
        f"Thank you for thinking of me. I'm going to have to say no to {what}{f' because {why}' if why else ''}.",
        "I hope it goes really well, and please do keep me in mind another time.",
    ]
    return Letter(f"Re: {what}" if what != "this one" else "Thank you, but not this time", body)


def _meeting(ask: Ask) -> Letter:
    about = ask.find(r"\b(?:about|to discuss|to talk about|on the topic of|regarding) (.{3,100}?)(?= on \w+day| next| at \d|$)") or "[topic]"
    when = ask.when()
    slot = f"{when}{' at ' + ask.time() if ask.time() else ''}" if when else "[day and time]"
    body = [
        f"Could we meet to talk about {proper(about)}? I think half an hour would be enough.",
        f"Would {slot} work for you? If not, send me a couple of times that suit and I'll fit around them.",
    ]
    return Letter(f"Meeting about {proper(about)}"[:90], body)


def _telling(ask: Ask) -> Letter | None:
    """"a text telling my flatmate to clean the kitchen nicely": the thing to do, asked of them."""
    asked = ask.find(r"\b(?:telling|asking|tell|ask|remind(?:ing)?) (?:my |the |our |your )?(?:\w+ ){1,3}?(?:not )?to (?!(?:my|the|a|an)\b)(.+)")
    if not asked:
        return None
    refuse = "stop " if ask.has(r"\bnot to\b") else ""
    deed = re.sub(r"\bi\b", "I", re.sub(r"\b(?:their|his|her)\b", "your", re.sub(r"\s+(?:nicely|politely|kindly|gently|firmly)$", "", asked)))
    if refuse:
        return Letter("", [f"Would you mind not {_ing(deed)}?", "It would make a real difference to me."], "Thanks", offer="")
    return Letter("", [f"Could you please {deed} when you get a chance?", "It would really help me out."], "Thanks", offer="")


def _ing(deed: str) -> str:
    verb, _, rest = deed.partition(" ")
    verb = f"{verb[:-1]}ing" if verb.endswith("e") and not verb.endswith("ee") else f"{verb}ing"
    return f"{verb} {rest}".strip()


#: Read by the one person it speaks of: "he hasn't replied" is said to a landlord as "you haven't".
_ONE_READER = ("landlord", "landlady", "boss", "manager", "neighbour", "neighbor", "teacher", "agent", "builder", "plumber")


def _as_told(ask: Ask, told: str) -> Letter:
    """What they said to say, as one letter's body."""
    if re.match(r"(?!The |My |Your |Our |I |We |It |There |You |Please )(?:[A-Z][a-z]+) (?:can|is|are|has|will|needs?|should|must|goes|go)\b", told):
        told = "The " + told[:1].lower() + told[1:]
    if relation(ask) in _ONE_READER:
        told = upper_first(composer_told.to_them(told))
    subject = re.split(r"(?:,| and| but) |\.", told)[0]
    return Letter("" if ask.has(_SPOKEN) or ask.has(r"\bnote\b") else subject if len(subject) < 60 else "[subject]", [told], "Thank you", offer="")


def _closing(stated: str) -> str:
    if "to ask whether" in stated:
        return "Let me know either way."
    return "Thank you, I appreciate it." if stated.endswith("?") else "Let me know if you have any questions."


def _next_door(ask: Ask) -> Letter:
    """A note through the neighbour's door about something of theirs: friendly first, and no accusation."""
    about = to_you(ask.find(r"\b(?:about|regarding) (.+)") or "[what it is]")
    body = [f"Just a friendly note about {about}. I know it's easily done, so no hard feelings.",
            "Would you mind sorting it when you get a chance? If it helps to talk it over, please knock."]
    return Letter("", body, "Thanks so much", "Hi there", "")


def _general(ask: Ask) -> Letter:
    if (told := _telling(ask)) is not None and ask.has(r"\b(?:text|message|sms|note)\b"):
        return told
    stated, words = topic(ask)
    told = ask.told()
    if not stated and told:
        return _as_told(ask, told)
    if not stated:
        stated, words = "I'm writing about [what you need to say].", ""
    body = [stated] if ask.has(_SPOKEN) or ask.has(r"^(?:text|message) ") else [stated, _closing(stated)]
    if ask.has(r"\b(?:will|going to|might|may) be (?:a (?:bit|little|few days) )?(?:late|delayed)\b"):
        body = [stated, f"I expect to have it sorted by {ask.when() or '[date]'}.", "I'm sorry for the trouble, and thank you for understanding."]
    short = re.sub(r"(?i)^(i) (can|could|may) (.+)", r"\2 \1 \3?", re.split(r",| and | because ", words)[0])
    subject = upper_first(proper(short))[:70] or "[subject]"
    if ask.has(r"^(?:text|message) "):
        return Letter("", body, "Thanks", offer="")
    if ask.has(r"\bcouncil\b|\bbank\b"):
        return Letter(subject, body, "Yours faithfully")
    return Letter(subject, ["I hope you're well.", *body] if ask.has(r"\b(?:email|letter)\b") else body)


#: (what gives the kind away, its writer). Order matters: the narrower purpose is read first.
_KINDS = (
    (r"\bneighbou?rs?\b(?=.*\b(?:party|build\w*|works?|drill\w*|renovat\w*|scaffold\w*|noise)\b)(?!.*\bcomplain)(?!.*\b(?:their|his|her) (?:party|noise|dog|music))|\b(?:party|building work|works?)\b.*\bneighbou?rs?\b", _notice),
    (r"\bcover(?:ing)? letter\b|\bjob application\b|\bapply(?:ing)? for (?:a |the )?(?:job|role|position)", _cover),
    (r"\b(?:sorry|apologi[sz]\w*)\b(?: to (?:my |a |an |the |our )?\w+(?: \w+)?)?(?: that| because| for)? i \w+", _apology),
    (r"\bnote\b(?=.*\bneighbou?rs?\b)(?=.*\babout\b)|\bneighbou?rs?\b.*\bnote\b.*\babout\b", _next_door),
    (r"\bget well\b|\bfeel(?:ing)? better\b", _get_well),
    (r"\bfarewell\b|\bgoodbye\b|\bwho is leaving\b", _farewell),
    (r"\bnew year\b", _new_year),
    (r"\bout[- ]of[- ]office\b|\baway message\b|\bauto[- ]?reply\b", _away),
    (r"\bcancel", _cancel),
    (r"\bappointment\b", _appointment),
    (r"\bspeech\b|\btoast\b", _speech),
    (r"\bnotice\b.*\b(?:mov(?:ing|e) out|leaving|vacat)|\bmoving out\b|\bend (?:my|the|our) (?:lease|tenancy)\b", _moving_out),
    (r"\bthank[- ]?you (?:card|note|message|email|letter)\b", _thanks),
    (r"\bresign|\bquitting\b|\bquit my job\b|\btwo weeks'? notice\b", _resign),
    (r"\bfollow[- ]?up\b.*\binterview\b|\bafter (?:an |the |my )?interview\b", _followup),
    (r"\breference\b|\breferee\b", _reference),
    (r"\bextension\b", _extension),
    (r"\brefund\b|\bmoney back\b", _refund),
    (r"\bcomplain", _complaint),
    (r"\bcondolence|\bsympathy\b|\bsorry for (?:your|their|his|her) loss|\bpassed away\b|\bdied\b", _condolence),
    (
        r"\bcan'?t (?:make it|come) (?:in\b|to work)|\b(?:sick|ill|flu|migraine|unwell)\b.*\b(?:day|leave|work|today|tomorrow|"
        r"off|boss|manager)\b|\bsick (?:day|leave|note|email)\b|\bcall(?:ing)? in sick\b",
        _sick,
    ),
    (
        r"\bleave\b|\bday(?:s)? off\b|\b(?:friday|monday|tuesday|wednesday|thursday|week) "
        r"off\b|\btime off\b|\bholiday (?:request|from work)\b|\boff (?:next|on|this)\b",
        _days_off,
    ),
    (
        r"\bbirthday (?:message|card|wish|text|email|note)|\bhappy birthday\b|\bwish\w* "
        r".*\bbirthday\b|\b(?:message|card|note|text) .*\bbirthday\b(?!.*\b(?:invit|party)\b)",
        _birthday,
    ),
    (r"\bcongrat", _congrats),
    (
        r"\b(?:repair|landlord|landlady)\b.*\b(?:broken|leak|blocked|heater|heating|"
        r"fix|repair|mould|no hot water|faulty)|\b(?:broken|leaking|faulty)\b|\brepair\b"
        r"|\b(?:fan|boiler|heating|heater|oven|cooker|shower|toilet|tap|radiator|fridge|freezer|washing machine|dishwasher|lights?|window|lock|sink|drain|buzzer)\b.*\b(?:stopped working|not working|isn'?t working|won'?t (?:work|turn on|close|open|lock))\b",
        _repair,
    ),
    (r"\bapolog|\bsorry\b", _apology),
    (r"\b(?:remind\w*|chas\w+)\b.*\b(?:pay|owe|invoice|rent|money)|\bpayment reminder\b|\bowes? me\b|\bask(?:ing)? [a-z]+ for (?:the |my )?(?:money|[£$€]\s?\d|\d+ (?:pounds|dollars|euros|bucks)\b)", _payment),
    (r"\bsay(?:ing)? no\b|\bdeclin|\bturn(?:ing)? down\b|\bcan(?:'t|not) make\b", _decline),
    (r"\binvit", _invite),
    (r"\bmeeting (?:request|invite)\b|\b(?:request|ask|set up|schedule|arrange)\w* .*\bmeeting\b|\bask\w* .*\bto meet\b", _meeting),
    (r"\bintroduc\w+ (?:myself|me\b)|\bintroduction\b|\bintroduc.*\bi'?m\b", _intro),
    (r"\bthank", _thanks),
)


def letter(ask: Ask) -> str | None:
    """The letter for this ask. A bare "write an email" still gets a frame, with its purpose left blank."""
    writer = next((w for pattern, w in _KINDS if ask.has(pattern)), _general)
    return render(ask, writer(ask))
