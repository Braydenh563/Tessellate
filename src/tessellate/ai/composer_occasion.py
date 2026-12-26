"""Pieces told with their facts: a retirement card, a poem for a relative, a toast, an invitation, a request, a message.

The older writers took one detail and left blanks for the rest. Each here reads the name, the years, the loves or the
story out of the whole message and puts every one of them in; with too little said it returns None and they answer.
"""

from __future__ import annotations

import datetime
import re

from tessellate.ai import composer_told
from tessellate.core.calendar_words import MONTHS_LOWER, WEEKDAY_ALT_LOWER, WEEKDAY_ANY

_KIN = r"(?:nan|nanna|gran|granny|grandma|grandad|grandpa|granddad|mum|mom|dad|sister|brother|aunt|auntie|uncle|friend|mate|wife|husband|partner|son|daughter|colleague)"
_MINUTES = re.compile(r"\b(\d{2,3}) ?min(?:ute)?s? each way\b", re.I)


#: Days, months and feasts that take a capital; "march" and "may" are words of their own.
_NAMED = re.compile(rf"\b({WEEKDAY_ALT_LOWER}|{'|'.join(m for m in MONTHS_LOWER if m not in ('march', 'may'))}|christmas|easter)\b")


def _up(text: str) -> str:
    text = text.strip()
    return _NAMED.sub(lambda m: m[0].capitalize(), text[:1].upper() + text[1:])


def _listed(text: str) -> list[str]:
    return [part.strip(" .!?") for part in re.split(r",\s*(?:and\s+)?|\s+and\s+(?=[a-z])", text) if part.strip(" .!?")]


def _retiring(said: str) -> str | None:
    if not re.search(r"\bcard\b", said, re.I) or not re.search(r"\bretir\w+", said, re.I):
        return None
    name = re.search(rf"\b(?:my|our) (?:{_KIN}|boss|manager|teacher|neighbour) ([A-Z][a-z'-]+)", said)
    years = re.search(r"\b(\d{1,2}) years?\b", said, re.I)
    where = re.search(r"\byears? (?:in|at|with|on) (?:the )?([a-z' -]{3,30}?)(?=\s+and\b|[,.]|$)", said, re.I)
    loves = re.search(r"\b(?:they|he|she) (?:really )?(?:loves?|likes?|enjoys?|is into) (?:their |his |her |the |a )?([a-z' -]{3,30}?)(?=[,.!]|\s+and\b|$)", said, re.I)
    time = f"{years[1]} years{f' in the {where[1].strip()}' if where else ''}" if years else "all those years"
    after = f"plenty of long days on your {loves[1]}" if loves and re.search(r"allotment|boat|bike|patch", loves[1]) else f"plenty of time for {loves[1]}" if loves else "slow mornings and whole days that are your own"
    return (f"Dear {name[1] if name else '[name]'},\n\nHappy retirement. After {time}, you've more than earned it. The place won't be quite the same without you.\n\n"
            f"Here's to {after}.\n\nWith warmest wishes,\\\n[your name]")


_POEM_FOR = re.compile(rf"\bpoem\b.{{0,20}}?\bfor (?:my|our) (?P<kin>{_KIN})(?:'s)?(?: (?P<age>\d{{1,3}})(?:st|nd|rd|th))?.*?\b(?:she|he|they) (?:really )?(?:likes?|loves?|enjoys?) (?P<loves>.+)$", re.I)


def _verse(love: str) -> str:
    if beats := re.match(r"(?:beating|thrashing) (?:everyone|everybody|us all|us) at (\w+)", love, re.I):
        game = beats[1].capitalize() if beats[1].lower() == "scrabble" else beats[1]
        return f"And when the {game} board comes out,  \nwe know how this will end:  \nyou'll beat the lot of us, and smile,  \nand ask to play again."
    return f"So here's to {love},  \na joy you've made your own,  \nand every hour you give to it  \nis some of the best you've known."


def _poem(said: str) -> str | None:
    found = _POEM_FOR.search(said)
    if not found:
        return None
    loves = _listed(found["loves"])[:4]
    kin = found["kin"].capitalize()
    born = bool(found["age"] or re.search(r"\bbirthday\b", said, re.I))
    age = f"{found['age'] + ' years' if found['age'] else 'Another year'}, and look at you,  \nstill the one we come to see." if born else "Here's a verse to say out loud  \nthe things we ought to say."
    return "\n\n".join([f"## For {kin}", f"{age}", *map(_verse, loves), f"Happy {'birthday, ' if born else 'days, '}{kin}.  \nWith all our love."])


def _toast(said: str) -> str | None:
    if not re.search(r"\b(?:toast|speech)\b", said, re.I):
        return None
    groom = re.search(r"\bgroom(?:'s name)? is ([A-Z][a-z'-]+)|\b([A-Z][a-z'-]+) is (?:the )?groom\b", said)
    bride = re.search(r"\bbride(?: is)? ([A-Z][a-z'-]+)", said)
    if not groom or not bride:
        return None
    him, her = groom[1] or groom[2], bride[1]
    since = re.search(r"\bknown (?:him|her) since (?:we were |i was )?([\w ]{1,20}?)(?=[,.]|$)", said, re.I)
    story = re.search(r"\b(?:he|she) once (.+?)(?=$|[.;])", said, re.I)
    known = f"I've known {him} since we were {since[1]}" if since and since[1].isdigit() else f"I've known {him} since {since[1]}" if since else f"I've known {him} a long time"
    tale = f"You should know that {him} once {story[1].strip()}." if story else f"[One short true story about {him}.]"
    return (f"Good evening, everyone. For those I haven't met, I'm [your name], and I have the honour of being {him}'s best man.\n\n"
            f"{known}, so I have years of material and about a minute to use it.\n\n{tale} I've been keeping that one for today, and it still makes me laugh.\n\n"
            f"But here's the thing. {him} has a knack for turning up in the right place in the end, and he's never done better than when he found {her}. {her}, you make him happier than I've ever seen him, and we're all glad you're stuck with him.\n\n"
            f"So please stand and raise your glasses. To {him} and {her}.")


def _surprise(said: str) -> str | None:
    if not re.search(r"\binvit\w+", said, re.I) or not re.search(r"\bsurprise\b", said, re.I):
        return None
    name = re.search(rf"\bfor (?:my |our )?(?:{_KIN} )?([A-Z][a-z'-]+)", said)
    age = re.search(r"\b(\d{1,3})(?:st|nd|rd|th)\b(?! (?:of )?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec))", said, re.I)
    day = re.search(rf"\b({WEEKDAY_ANY}(?: \d{{1,2}}(?:st|nd|rd|th)? \w+)?)", said, re.I)
    time = re.search(r"\b(\d{1,2}(?::\d\d)? ?(?:am|pm))\b", said, re.I)
    place = re.search(r"\b(?:at|in) ((?:[Tt]he )?[A-Z][\w']+(?: [A-Z][\w']+)*)(?:,\s*([\w ]*room[\w ]*))?", said)
    who = name[1] if name else "[name]"
    where = ", ".join(p for p in ((place[1].replace("the ", "The ", 1) if place else "[place]"), place[2].strip() if place and place[2] else "") if p)
    pattern = f"{age[1]}th" if age else "birthday"
    return (f"**Shh, it's a surprise**\n\nYou're invited to celebrate {who}'s {pattern if not age else pattern + ' birthday'}.\n\n"
            f"**When:** {day[1] if day else '[date]'}, {time[1] if time else '[time]'}\\\n**Where:** {where}\n\n"
            f"Please keep it secret: not a word to {who}. Arrive a little early so everyone is in place.\n\nLet me know by [reply date] if you can come.\n\n[your name]")


_ASKING_TO = re.compile(r"^(?:an? )?(?:short |quick )?(?:email|message|note|letter) to (?:my |the )?(?P<who>boss|manager|landlord|teacher|head|team lead)\b.{0,10}?\b(?:asking|to ask) (?:to |if i can )(?P<what>[^.]{5,80}?)\.\s+(?P<why>.{5,})$", re.I)


def _request(said: str) -> str | None:
    found = _ASKING_TO.match(said)
    if not found:
        return None
    what, why = found["what"].strip(), found["why"].strip(" .")
    why = re.sub(r"\bi\b", "I", why)
    reasons = [_up(r) for r in re.split(r"\s+and (?=(?:my|i|the|it)\b)|\.\s+", why, flags=re.I) if r]
    lines = [f"- {r}." for r in reasons]
    if minutes := _MINUTES.search(why):
        saved = int(minutes[1]) * 2
        lines.append(f"- That is {saved // 60 if saved % 60 == 0 else round(saved / 60, 1)} hours of travel saved on each of those days.")
    subject = _up(re.sub(r"\bon fridays\b", "on Fridays", what, flags=re.I))
    return (f"**Subject:** Request to {what.replace('fridays', 'Fridays')}\n\nHi [{found['who'].lower()}'s name],\n\nI'd like to ask if I could {what.replace('fridays', 'Fridays')}.\n\n" + "\n".join(lines)
            + "\n\nCould we try it for a month and then look at how it has gone? I'm happy to talk through how I'd stay easy to reach.\n\nThank you,\\\n[your name]") if subject else None


_SAYING = re.compile(r"^(?:an? )?(?:short |quick )?(?:text|message|sms) (?:to|for) (?:my |the |our )?(?P<who>[a-z]+) (?:saying|to say|that says) (?P<facts>.+)$", re.I)
_WANTED = re.compile(r"^(?:we |i )?(?:need|needs|want|would like) (?:someone|somebody) (?P<when>.+)$", re.I)


def _message(said: str) -> str | None:
    found = _SAYING.match(said)
    if not found:
        return None
    clauses = [c.strip(" .") for c in re.split(r",\s*|\.\s+", composer_told.spelled(found["facts"])) if c.strip(" .")]
    if len(clauses) < 3:
        return None
    body, asked = [], ""
    for clause in clauses:
        if wanted := _WANTED.match(clause):
            asked = f"Could you send someone {wanted['when']}, please?"
        else:
            body.append(_up(re.sub(r"^no ", "there's no ", re.sub(r"\bi\b", "I", clause))) + ".")
    hello = "Hi [landlord's name]," if found["who"].lower() == "landlord" else "Hi,"
    return "\n\n".join([hello, " ".join(body), asked or "Could you let me know what happens next?", "Thank you,\\\n[your name]"])


_CAPTION = re.compile(r"\bcaption\b.*?\bmy (?P<thing>(?:first(?: ever)? )?[\w ]{3,30}?),?\s+(?:it |which )?(?:came out|turned out|is|looks|was) (?:a )?(?:bit |little |slightly |very |so )?(?P<how>flat|wonky|burnt|lopsided|dense|messy|uneven|squashed|pale)\b", re.I)


def _caption(said: str) -> str | None:
    found = _CAPTION.search(said)
    if not found:
        return None
    thing, how = found["thing"].strip(), found["how"].lower()
    short = re.sub(r"^first(?: ever)? ", "", thing)
    return "## Captions\n\n" + "\n".join(f"{i}. {line}" for i, line in enumerate((
        f"{_up(thing)}. {_up(how)}, but mine", f"{_up(how)} is a shape too", f"We don't talk about the {how}. We talk about the taste",
        f"Attempt one: more {how} than planned, just as proud", f"The only way is up, {short}", f"Proof I made {short}. No further questions"), 1))


_WRITERS = (_retiring, _poem, _toast, _surprise, _request, _message, _caption)


def answer(question: str, today: datetime.date, seed: str = "") -> tuple[str, str] | None:
    """The piece and its kind, or None."""
    said = " ".join(str(question or "").replace("’", "'").split()).strip()
    if len(said) > 600 or re.search(r"\b(?:my notes?|notebook)\b", said, re.I):
        return None
    made = next(filter(None, (writer(said) for writer in _WRITERS)), None)
    return (made, "draft") if made else None
