"""Pieces written from the details in the ask: invitations, wishes, speeches, chasing notes, listings and references.

`answer` is the one door: the piece, or None when the ask is for something else or for the notebook's own.
"""

from __future__ import annotations

import datetime
import re

from tessellate.ai import composer_ideas, composer_told
from tessellate.ai.composer_details import Details, read, upper_first
from tessellate.ai.composer_request import Request
from tessellate.core.lazyre import kept_rx

#: Asked of their own record, never written fresh.
_RECORD = re.compile(
    r"\bnotes?\b(?! (?:to|for) )|\bnotebook\b|\bfrom my\b|^(?:what|who|when|where|why|did|have|has|is|are|was|were|find|show|open|list my|search|remind)\b(?!.*\bcould i call\b)|\b(?:i|we) (?:wrote|sent|said|saved|booked)\b", re.I)
#: Another writer's: a rhyme, or words about a day rather than for it.
_OTHER_FORM = re.compile(r"\b(?:poem|rhyme|verse|song|haiku|limerick|acrostic|captions?|sorry|apolog\w+|forgot\w*|forgetting|missed|belated|thank(?:s|ing)?)\b")
_NOT_WRITING = re.compile(r"^(?:how (?:do|can|should|to)|should)\b", re.I)


def _sign(*paragraphs: str, foot: str = "") -> str:
    body = "\n\n".join(p for p in paragraphs if p)
    return f"{body}\n\n*{foot}*" if foot else body


def _terms(details: Details) -> str:
    return " ".join(f"{upper_first(t)}." for t in details.terms)


def invitation(said: str, details: Details) -> str:
    what = re.search(r"\b(?:invit\w+(?: (?:for|to))?|invite(?: (?:people|everyone|friends))?(?: (?:for|to))?) (?:a |an |the |our |my )?([a-z' -]+?)(?=$| at | on | this | next | saturday| sunday| monday| tuesday| wednesday| thursday| friday| from |[,.])", said, re.I)
    event = what[1].strip() if what else "get-together"
    rows = [f"**When:** {details.day or '[date]'}, {('from ' + details.time) if details.time else '[time]'}", f"**Where:** {details.place or '[place]'}"]
    return _sign(f"**You're invited: {event}**", "Hi [name],", f"We're having a {event} and we'd love you to come.", "\\\n".join(rows), _terms(details),
                 "Let us know by [reply date] if you can make it.", "[your name]")


def birthday(said: str, details: Details) -> str:
    called = "" if details.kin in ("friend", "best friend", "mate", "boss", "manager", "coworker", "co-worker", "colleague", "teacher", "neighbour", "neighbor", "flatmate", "partner", "cousin", "niece", "nephew", "son", "daughter", "wife", "husband", "brother", "sister") else upper_first(details.kin)
    named = re.search(rf"\bmy {re.escape(details.kin)} (?!who\b|and\b|on\b|at\b|for\b|is\b)([a-z]{{2,14}})(?=\s*(?:,|$))", said.strip(" .!?"), re.I) if details.kin else None
    who = details.name or (upper_first(named[1]) if named else "") or called or "[name]"
    age = details.age
    lead = f"Happy {_ordinal(age)} birthday, {who}." if age else f"Happy birthday, {who}."
    older = age and int(age) >= 60
    middle = (f"{age} years, and you're still the one people want in the room." if older else f"{age} suits you." if age else "I hope the day treats you well.")
    if found := re.search(r"\bwho (?:really )?(?:loves|likes|enjoys|adores|is into) ([a-z' -]{3,30}?)(?=[,.!?]|$)", said, re.I):
        return _sign(lead, f"{middle} Here's to plenty of {found[1].strip()} in the year ahead, and good company to enjoy it with.", "With love,\\\n[your name]")
    if fact := composer_told.about_them(said):
        loves = re.match(r"you (?:really |just )?(?:love|like|adore|enjoy) (.+)", fact, re.I)
        line = f"I hope today has good food, good company and plenty of {loves[1]}." if loves else f"{upper_first(fact)}, and I wouldn't have you any other way."
        return _sign(lead, f"{middle} {line}", "With love,\\\n[your name]")
    return _sign(lead, f"{middle} Thank you for [something they do that you're glad of]. I hope today has good food, good company and at least one [their favourite thing].",
                 "With love,\\\n[your name]", foot="Warm and not soppy. Fill the brackets with something only you would know.")


def _ordinal(n: str) -> str:
    value = int(n)
    return f"{value}{'th' if 10 < value % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(value % 10, 'th')}"


def toast(said: str, details: Details) -> str:
    pair = re.search(r"\b(?:called|named) (\w+)\b.*?\b(?:marrying|and) (\w+)", said, re.I)
    partner = (re.search(r"\bmarrying (\w+)", said, re.I) or [None, ""])[1]
    partner = upper_first(partner) if partner and partner.lower() not in ("my", "the", "a", "our", "his", "her") else "[partner's name]"
    who = upper_first(pair[1]) if pair else details.name or "[name]"
    kin = details.kin
    tie = f"my {kin}" if kin else "someone I'm very fond of"
    story = " ".join(f"{upper_first(f)}." for f in composer_told.told(said) if re.match(r"(?:he|she|they|we)\b", f, re.I))
    return _sign(
        "Good evening, everyone. If I could have your attention for two minutes, I promise to give it back.",
        f"For anyone I haven't met, I'm [your name], and {who} is {tie}. I've had [how long] to get ready for this, which sounds like plenty until someone hands you a glass and everyone goes quiet.",
        f"When I think of {who}, the first thing that comes to mind is [one quality]. You see it in small things. {story or f'[A short true story that shows it: where you were, what {who} did, and what happened next.]'}",
        f"That is who {who} is, and it's why the people here turned up today looking so pleased. It isn't only the food, although I have high hopes for the food.",
        f"Then along came {partner}. I knew this was different when [the moment you noticed: something {who} said or did that they had never said or done before]. "
        f"{partner}, you make {who} [happier, calmer, braver: pick the true one]. We noticed, and we're grateful. Welcome. You're stuck with us now.",
        f"{who}, I've seen you on good days and on bad ones, and I've never seen you as sure of anything as you are of this wedding and the person beside you. I'm so proud to be your {kin or 'friend'}.",
        "So please stand if you can, and raise your glasses. To a long marriage, a kind home, plenty of laughing, and someone to share the washing up.",
        f"To {who} and {partner}.",
        foot="About two minutes read slowly. Tell me the story and the partner's name and I'll fit them in.")


def eulogy(said: str, details: Details) -> str:
    who = details.name or (f"my {details.kin}" if details.kin else "[name]")
    short = upper_first(details.name or details.kin or "[name]")
    did = re.search(r"\b(?:she|he|they|who) ((?:really |always )?(?:made|loved?|liked|enjoyed|adored|taught|grew|sang|baked|kept|ran|told|worked|played|fixed|knitted)\b[^.;]*)", said, re.I)
    if did and (loved := re.match(r"(?:really |always )?(?:loved?|liked|enjoyed|adored) (.+)", did[1].strip(" ,"), re.I)):
        known = f"If you knew {who}, you knew about {loved[1]}."
    elif did:
        verb = did[1].strip(" ,")
        known = f"{short} {verb}, and anyone who knew {who} will tell you that stayed with them."
        if verb.startswith("made the best"):
            known = f"{short} {verb}. Anyone who had one will tell you so, and probably ask if there are any left."
    else:
        known = f"If you knew {who}, you knew about [what they loved]."
    return _sign("Good morning, everyone.", f"Thank you for coming. I'm [your name], and I'd like to say a few words about {who}.", known,
                 "It was never only that. It was the way of looking after people: [one small, true story, with where you were and what was said].",
                 f"We'll miss {who} on ordinary days most of all.", foot="An opening. Tell me another memory and I'll carry it on.")


def retirement(said: str, details: Details) -> str:
    who = details.name or "[name]"
    years = details.years or "[number] years"
    return _sign("Can I have everyone for a minute?", f"We're here to say goodbye to {who}, who is retiring after {years}.",
                 f"{upper_first(years)} is a lot of Monday mornings. In that time {who} has [something they built or fixed], taught [someone] how to [something], and somehow never [a small running joke].",
                 f"What we'll miss most is [the thing people go to {who} for].", f"{who}, thank you. We hope retirement gives you [what they're looking forward to], with no meetings at all.",
                 f"Please raise a glass to {who}.", foot="Give me the name, one story and what comes next for them, and I'll put them in.")


def chase(said: str, details: Details) -> str:
    late = re.search(r"\b((?:\d+|one|two|three|four|five|six|a) (?:days?|weeks?|months?)) (?:overdue|late|past due)\b", said, re.I)
    number = re.search(r"\binvoice (?:number |no\.? |#)?(\d+)\b", said, re.I)
    name = f"invoice {number[1] if number else '[number]'}"
    overdue = f"{late[1]} overdue" if late else "now overdue"
    amount = details.price or "[amount]"
    return _sign(f"**Subject:** {upper_first(name)}, {overdue}", "Hi [name],", f"I hope you're well. I'm following up on {name} for {amount}, which is {overdue}. It was due on [due date].",
                 "Could you let me know when to expect payment? If there's a problem with it, tell me and we'll sort it out.", "If it has already gone through, thank you, and please ignore this.", "Kind regards,\\\n[your name]")


def move_booking(said: str, details: Details) -> str:
    what = re.search(r"\b(?:move|reschedule|rearrange|change|push(?: back)?) (?:my|our|the) ([a-z' -]+?)(?: appointment| booking)?(?= to | until | from |$|[,.])", said, re.I)
    thing = what[1].strip() if what else "appointment"
    when = details.day or "[new date]"
    return _sign(f"**Subject:** Moving my {thing}", "Hi [name],", f"Could I move my {thing} on [current date] to {when}? Any time that suits you is fine.", "Thanks,\\\n[your name]")


def rsvp_no(said: str, details: Details) -> str:
    what = re.search(r"\b(bbq|barbecue|party|dinner|wedding|lunch|drinks|birthday|do|picnic|housewarming)\b", said, re.I)
    thing = what[1].lower() if what else "get-together"
    on = f" on {details.day}" if details.day else ""
    return _sign(f"Hi {details.name or '[name]'},", f"Thank you so much for asking me to the {thing}{on}. I can't make it this time, and I'm sorry to miss it.",
                 "I hope you get a lovely day for it, and that everyone goes home full. I'd love to hear how it goes.", "[your name]")


def rsvp_card(said: str, details: Details) -> str:
    return _sign("**Kindly reply by** ______ (date)", "Name(s): ______________________", "☐ Joyfully accept, we will attend\\\n☐ Regretfully decline", "Number attending: ____",
                 "Dietary needs or allergies: ______________________", "A song that will get you dancing: ______________________", foot="Write your own reply by date and, if you like, where to send it.")


def for_sale(said: str, details: Details) -> str:
    what = re.search(r"\b(?:for sale (?:post|ad|listing) for|sell(?:ing)?|(?:ad|listing|post) (?:to sell|for))\s+(?:an? |my |our |the )?([^,.]+)", said, re.I)
    item = what[1].strip() if what else "[item]"
    rest = said[what.end():] if what else ""
    facts = [p.strip(" .") for p in rest.split(",") if p.strip(" .") and not re.search(r"quid|[£$€]|pounds", p, re.I)]
    how = [p for p in facts if re.search(r"(?i)collect|cash|deliver|pick ?up", p)]
    facts = [p for p in facts if p not in how]
    lead = f"**For sale: {item}{', ' + details.price if details.price else ''}**"
    rows = [f"- {upper_first(f)}" for f in facts] + ["- Condition: [how worn it is, any marks]", "- Size: [measurements]", f"- Price: {details.price or '[price]'}"]
    return _sign(lead, "\n".join(rows), (" ".join(f"{upper_first(h)}." for h in how) or "Collection from [area].") + " From [area]. Message me if you'd like to see it.")


def reference(said: str, details: Details) -> str:
    who = details.name or f"[{details.kin or 'their'} name]"
    role = details.kin or "[role]"
    span = details.years or "[how long]"
    praise = [w for w in ("lovely", "reliable", "kind", "honest", "tidy", "quiet", "hardworking", "punctual", "friendly", "careful", "trustworthy", "patient", "great", "brilliant") if re.search(rf"\b{w}\b", said, re.I)]
    paid = " They always paid on time." if re.search(r"(?i)paid (?:\w+ )?on time|never (?:missed|late with) (?:a )?(?:payment|rent)", said) else ""
    warm = f"In that time I have found them {' and '.join(praise)}." if praise else "In that time I have been glad to have them."
    return _sign("To whom it may concern,", f"I'm writing as a reference for {who}, who has been my {role} for {span}.", f"{warm}{paid} [One example that shows it.]",
                 f"I'm happy to recommend them, and I'd welcome them as a {role} again.", "You can reach me on [phone or email].", "Yours faithfully,\\\n[your name]")


#: (what the ask says, its writer); the first that fits.
_KINDS = (
    (r"\brsvp\b.*\b(?:card|wording)\b.*\b(?:guests?|fill)\b|\brsvp card\b", rsvp_card),
    (r"\b(?:rsvp no|say(?:ing)? no to|declin\w+|turn(?:ing)? down)\b.*\b(?:bbq|barbecue|party|dinner|wedding|lunch|drinks|invit\w+|picnic|housewarming)\b|\brsvp\b.*\b(?:can'?t|cannot|not coming|no\b)", rsvp_no),
    (r"\bfor[- ]sale\b.*\b(?:post|ad|listing)\b|\b(?:post|ad|listing)\b.*\b(?:to sell|for sale)\b|\b(?:for sale|selling|sale) (?:post|ad|listing)\b", for_sale),
    (r"\b(?:write|need|draft|give|do)\b.*\breference for\b|^(?:a )?reference for\b|\breference for (?:a|my) (?:lodger|tenant|babysitter|cleaner|nanny|employee|intern)\b", reference),
    (r"\b(?:chas\w+|follow(?:ing)?[- ]?up)\b.*\binvoice\b|\binvoice\b.*\b(?:overdue|late|past due|chas\w+)\b", chase),
    (r"\b(?:e-?mail|ask|message|text|write)\b.*\b(?:move|reschedule|rearrange|push back)\b (?:my|our) ", move_booking),
    (r"\beulogy\b|\bfuneral\b.*\b(?:speech|words)\b|\b(?:speech|words)\b.*\bfuneral\b", eulogy),
    (r"\b(?:speech|toast)\b.*\bretir\w+|\bretir\w+\b.*\b(?:speech|toast)\b", retirement),
    (r"\b(?:toast|speech)\b.*\b(?:wedding|marry\w*)\b|\b(?:wedding|marry\w*)\b.*\b(?:toast|speech)\b", toast),
    (r"\bbirthday\b.*\b(?:message|card|wish\w*)\b|\b(?:message|card|wish\w*)\b.*\bbirthday\b", birthday),
    (r"\binvit(?:e|ation)\b.*\b(?:bbq|barbecue|party|housewarming|picnic|dinner|drinks|get[- ]together|brunch|lunch)\b", invitation),
)


def answer(request: Request, today: datetime.date) -> str | None:
    said = " ".join(request.raw.replace("’", "'").split())
    low = re.sub(r"^(?:(?:hi|hey|ok|please|pls)\b[ ,]*|(?:can|could|would) (?:you|u) (?:please )?)+", "", said.lower())
    if len(said) > 300 or _RECORD.search(low):
        return None
    if (made := composer_ideas.answer(said, low, request.seed)) is not None:
        return made
    if _NOT_WRITING.match(low):
        return None
    if _OTHER_FORM.search(low):
        return None
    writer = next((w for pattern, w in _KINDS if kept_rx(pattern).search(low)), None)
    return writer(said, read(said)) if writer else None
