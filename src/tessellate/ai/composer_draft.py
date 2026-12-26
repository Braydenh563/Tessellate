"""A finished piece of writing for a writing request, with no model: letters, plans, verse, stories, lists, code (L-chat-8402).

The form is the one named first in the ask ("an email about a party" is an email). Anything that would act on the
person's notebook, and anything there is no real way to write, is None so that another reader can take it.
"""

from __future__ import annotations

import datetime
import difflib
import re

from tessellate.ai import composer_code_said, composer_draft_code, composer_draft_letters, composer_draft_plans, composer_draft_verse
from tessellate.ai.composer_draft_letters import Ask, article, proper, upper_first
from tessellate.ai.composer_draft_verse import shuffled, tables
from tessellate.ai.composer_request import Request

#: Words a slipped letter is mended towards, so "emial lanlord" still reads.
_VOCABULARY = (
    "email letter message resignation complaint apology invitation birthday "
    "condolence landlord manager teacher heater broken refund extension meeting "
    "poem haiku limerick acrostic story packing itinerary workout timetable "
    "revision budget agenda python javascript function captions slogans names ideas"
).split()

_LEAD = re.compile(
    r"^(?:(?:hey|hi|hello|ok|okay|so|um+|atlas|please|pls|plz)\b[\s,:!.-]*"
    r"|(?:can|could|would|will) (?:you|u|ya) (?:please |pls |plz |just )?"
    r"|(?:i want|i'd like|id like|i would like|i need) (?:you|u) to )",
    re.I,
)
_END = re.compile(r"(?:[\s,]+(?:please|pls|plz|thx))+[\s.!?]*$", re.I)

#: Asks that change the notebook or read it: other readers own these.
_NOTEBOOK = (
    r"^(?:make|create|add|start|open|new|set up|give me)\s+(?:me )?(?:a |an |another |some )?(?:new |blank )?"
    r"(?:note|task|reminder|board|document|doc|folder|category|tag|flashcard|quiz|deck|template|mind ?map|diagram|flowchart|chart|to-?do)s?\b",
    r"\bflash ?cards?\b|\bfrom my\b|\b(?:in|of|about) my (?:notes|tasks)\b|\b(?:to|on) my (?:\w+ )?list\b|\bremind me\b",
    r"\bmy (?:notes|tasks|reminders|boards|documents|notebook|journal|flashcards)\b(?!.{0,4}\bto\b)",
    r"\bplan (?:out )?my (?:week|day|morning|afternoon)\b(?! off)|\b(?:plan|summary|list|overview|recap) (?:of|for) my (?:week|day)\b(?! off)",
    r"\b(?:write|jot|take|make) (?:down )?(?:a |an )?note (?:that|about|saying|called|of|:)|^note\b",
)


def _mended(text: str) -> str:
    from tessellate.ai import composer_reference as reference

    def fix(found: re.Match) -> str:
        word = found[0]
        low = word.lower()
        if low in _VOCABULARY or reference.is_word(low):
            return word
        return next(iter(difflib.get_close_matches(low, _VOCABULARY, 1, 0.8)), word)

    return re.sub(r"\b[A-Za-z]{4,15}\b", fix, text)


def _source(raw: str) -> str:
    text = " ".join(str(raw or "").replace("’", "'").split())[:2000]
    while (cut := _LEAD.sub("", text, count=1)) != text and cut:
        text = cut
    return _END.sub("", text).rstrip(" .!?") or text


# -- names and ideas ----------------------------------------------------------

_NAME_KINDS = (
    ("baby", r"\b(?:baby|babies|girl|boy|daughter|son|newborn|child)(?:'?s)?\b"),
    ("pet", r"\b(?:cat|dog|pet|kitten|puppy|rabbit|bunny|fish|hamster|horse|bird|chicken)s?\b"),
    ("team", r"\b(?:team|quiz|trivia|group|club|squad)\b"),
    ("blog", r"\bblog|\bnewsletter|\bpodcast"),
    ("app", r"\bapp\b|\bsoftware\b|\btool\b"),
    ("band", r"\bband\b"),
    ("business", r"\b(?:business|company|shop|store|cafe|bakery|brand|startup|studio|salon|restaurant|agency|stall)\b"),
)


#: (a kind of business, a word its name might be built on)
_TRADES = (
    ("bak", "Crumb"),
    ("cafe", "Bean"),
    ("coffee", "Bean"),
    ("flor", "Petal"),
    ("flower", "Petal"),
    ("garden", "Sprout"),
    ("book", "Page"),
    ("clean", "Sparkle"),
    ("pet", "Paw"),
    ("dog", "Paw"),
    ("salon", "Mirror"),
    ("hair", "Mirror"),
    ("bike", "Spoke"),
    ("candle", "Wick"),
)


def _count(ask: Ask, unit: str, default: int) -> int:
    return composer_draft_plans.number(ask, unit, default, 30)


def _numbered(title: str, items: list[str], wanted: int) -> str:
    rows = "\n".join(f"{i}. {item}" for i, item in enumerate(items[:wanted], 1))
    short = f"\n\n*That's all {len(items)} I have for this.*" if wanted > len(items) else ""
    return f"## {title}\n\n{rows}{short}"


def _stock(ask: Ask, kind: str, title: str, unit: str, default: int, extra: tuple = ()) -> str:
    items = [*extra, *[i for i in shuffled(tables()["lists"][kind], ask.seed, ask.low) if i not in extra]]
    return _numbered(title, items, _count(ask, unit, default))


def _babies(ask: Ask) -> str:
    """First names, by the letter and the kind asked for."""
    held = tables()["babies"]
    sort = "girl" if ask.has(r"\b(?:girl|daughter)") else "boy" if ask.has(r"\b(?:boy|son)\b") else ""
    letter = ask.find(r"\b(?:start(?:ing|s)?|begin(?:ning|s)?) with (?:the letter |an? )?([a-z])\b").lower()
    pool = [n for key in ([sort] if sort else ["girl", "boy", "either"]) for n in held[key].split()] + (held["either"].split() if sort else [])
    fits = [n for n in shuffled(pool, ask.seed, ask.low) if not letter or n[0].lower() == letter]
    title = f"{sort.title() + 's' if sort else 'Baby'} names{' starting with ' + letter.upper() if letter else ''}".replace("Girls names", "Girls' names").replace("Boys names", "Boys' names")
    return _numbered(title, fits, _count(ask, "(?:[a-z]+ ){0,2}names?", 10)) if fits else _numbered("Baby names", shuffled(pool, ask.seed, ask.low), 10)


#: Names by the look of the animal: "a tabby kitten" gets stripes and spices before any name for any pet.
_BY_COAT = {
    "black and white": "Domino Oreo Humbug Badger Pingu Figaro Tux Panda Liquorice", "tabby": "Bramble Tiger Marbles Pretzel Nutmeg Hazel", "ginger": "Marmalade Paprika Rusty Saffron Clementine Biscuit", "black": "Sooty Onyx Liquorice Raven Inky Domino", "white": "Snowdrop Pearl Casper Chalk Dove Frost",
    "grey": "Ash Pebble Misty Slate Smudge Flint", "gray": "Ash Pebble Misty Slate Smudge Flint", "tortoiseshell": "Amber Maple Mosaic Autumn Ember Toffee", "calico": "Patches Mosaic Poppy Confetti Maple Quilt", "brown": "Mocha Acorn Truffle Conker Bracken Cocoa", "spotted": "Dot Domino Pepper Speckle Freckles Dice"}
_BY_ANIMAL = {"cat": "Pixel Figaro Tansy Moth Juno Wren Pickle Sprocket Olive Fig Tuppence Noodle", "dog": "Bramble Scout Otis Juniper Moss Hattie Rolo Fern Banjo Piper Waffles Clover"}


def _pet_names(ask: Ask, animal: str) -> str:
    coat = next((c for c in _BY_COAT if ask.has(rf"\b{c}\b")), "")
    first = shuffled(_BY_COAT[coat].split(), ask.seed, ask.low) if coat else []
    rest = [n for n in shuffled(_BY_ANIMAL[animal].split(), ask.seed, ask.low) if n not in first]
    return _numbered(f"Names for a {coat + ' ' if coat else ''}{animal}", [*first, *rest], _count(ask, "(?:[\\w]+ )?names?", 10))


def names(ask: Ask) -> str | None:
    kind = next((k for k, pattern in _NAME_KINDS if ask.has(pattern)), "")
    if kind in ("", "baby"):
        return _babies(ask) if kind else None
    if kind == "pet" and (animal := ask.find(r"\b(cat|kitten|dog|puppy)s?\b").lower()):
        return _pet_names(ask, "cat" if animal in ("cat", "kitten") else "dog")
    what = ask.find(r"\bnames? (?:ideas )?for (?:(?:my|a|an|the|our) )?(?:new )?([\w' -]{2,30}?)(?=$| that| which| who|[,.])")
    word = next((w for trade, w in _TRADES if kind == "business" and trade in what.lower()), "")
    extra = tuple(shuffled([f"The Daily {word}", f"Little {word} Co", f"{word} & Co", f"Corner {word}"], ask.seed, ask.low)[:3]) if word else ()
    noun = {"pet": "Pet", "team": "Team", "blog": "Blog", "app": "App", "band": "Band", "business": "Business"}[kind]
    return _stock(ask, kind, f"{noun} name ideas", "(?:[\\w]+ )?names?", 10, extra)


def _about(ask: Ask) -> str:
    found = ask.find(r"\b(?:about|for|on|of) (?:(?:my|a|an|the|our) )?(.{2,60}?)$")
    return re.sub(r"(?i)^(?:photo|picture|pic) of (?:me |us )?(?:(?:my|a|an|the) )?|\s+(?:photo|picture|pic|post)$", "", found)


def captions(ask: Ask) -> str:
    what = _about(ask)
    if done := re.match(r"(?i)(finishing|completing|running|passing|getting|starting|graduating|moving|reaching|hitting|winning|making|climbing|learning)\b ?(?:my |the |our |a |an )?(.*)$", what):
        thing = proper(done[2]) or done[1]
        first = re.sub(r"(?i)^first ", "", thing)
        past = {"running": "Ran", "getting": "Got", "making": "Made", "winning": "Won", "hitting": "Hit"}.get(done[1].lower(), "")
        own = "first" in done[2].lower()
        return _numbered("Captions", [
            f"{upper_first(thing)}: done" if not past else f"{past} it: {thing}", f"{'First ' + first + '. Not the last.' if own else 'Worth every bit of it.'}",
            "Past me would not believe this", f"Slow, proud and finished: {thing}" if done[1].lower() in ("finishing", "completing", "running") else f"Officially {done[1].lower()} {thing}",
            "Did the thing", "Ask me how my legs feel" if re.search(r"\d ?k\b|run|marathon|race|climb", what) else "Small steps, big day"], _count(ask, "captions?", 6))
    extra = (f"Starring {what if re.match(r'[A-Z]', what) else 'the ' + what}", f"More {what}, please", f"Today belonged to {what if re.match(r'[A-Z]', what) else 'the ' + what}") if what else ()
    return _stock(ask, "caption", "Captions", "captions?", 6, extra)


def slogans(ask: Ask) -> str:
    what = re.sub(r"(?i)\b(?:business|company|shop|brand|store)$", "", _about(ask)).strip()
    extra = (f"{upper_first(what)}, done properly", f"Your place for {what}", f"{upper_first(what)} made with care") if what else ()
    return _stock(ask, "slogan", "Slogans", "(?:slogan|tagline)s?", 6, extra)


def tweets(ask: Ask) -> str:
    what = proper(_about(ask)) or "[your topic]"
    ours = [
        f"Our {what} is here. Come and say hello.",
        f"Something new from us: our {what}. We'd love to know what you think.",
        f"We've been busy. Meet our {what}.",
    ]
    mine = re.sub(r"^my (?:new )?", "", ask.find(r"\babout (my .{2,60})$"), flags=re.I)
    made = [
        f"My new {mine} is up. Come and tell me what you think.",
        f"I've been quietly working on something, and today it's out: my {mine}.",
        f"New {mine}, first one done. It's small, it's mine, and I'm a bit proud of it.",
    ]
    frames = made if mine else (
        ours
        if ask.has(r"\babout our\b")
        else [
            f"Spent some time on {what} today. More to it than I thought.",
            f"Small thought about {what}: start before you feel ready.",
            f"What's one thing you wish you'd known about {what}?",
            f"Trying to get better at {what}. Tips welcome.",
            f"{upper_first(what)} has been on my mind, and I'm not sorry.",
        ]
    )
    return _numbered("Tweets", shuffled(frames, ask.seed, ask.low), _count(ask, "tweets?", 3))


def bio(ask: Ask) -> str:
    role = ask.find(r"\b(?:i'?m|i am|as) (?:a |an |the )([\w -]{3,40}?)(?= who| and| from| based| living| in | at |$|[,.])") or ask.find(
        r"\bbio for (?:a |an )([\w -]{3,40}?)(?= who| and|$|[,.])"
    )
    likes = ask.find(r"\b(?:who )?(?:i )?(?:like|love|enjoy)s? ([\w ,'-]{3,80}?)(?=$|\.)")
    place = ask.find(r"\b(?:from|based in|live in|living in) ((?-i:[A-Z])[\w-]+(?: (?-i:[A-Z])[\w-]+)?)")
    role = role or "[what you do]"
    likes = likes or "[two things you enjoy]"
    where = f" in {place}" if place else ""
    short = f"**Short**\\\n{upper_first(role)}{where}. Likes {likes}."
    friendly = (
        f"**Friendly**\\\nHi, I'm [your name], {article(role) if not role.startswith('[') else ''} "
        f"{role}{where}. When I'm not working you'll find me enjoying {likes}."
    )
    formal = (
        f"**Professional**\\\n[Your name] is {article(role) + ' ' if not role.startswith('[') else ''}{role}{' based in ' + place if place else ''}, "
        f"with a focus on [your strength]. Outside work, they enjoy {likes}."
    )
    return "\n\n".join([short, friendly.replace(",  ", ", "), formal])


def icebreakers(ask: Ask) -> str:
    return _stock(ask, "icebreaker", "Icebreaker questions", "(?:icebreaker|question)s?", 8)


def starters(ask: Ask) -> str:
    return _stock(ask, "conversation", "Conversation starters", "(?:starter|question|topic)s?", 8)


def relation_of(ask: Ask) -> str:
    return ask.find(r"\b(?:my|a|an|our) (?:[\w-]+ )??(mum|mom|dad|sister|brother|friend|mate|boss|teacher|husband|wife|partner|girlfriend|boyfriend|nan|grandad|uncle|aunt|son|daughter)\b").lower()


def _wants_nothing(ask: Ask, who: str) -> str:
    """For somebody who says they want nothing: things used up or done together, inside the budget said."""
    said = ask.find(r"\b(?:budget|under|around|about|up to|max|spend|less than)(?: \w+){0,2}? ([£$€]?\d{1,4})\b")
    limit = f"{'' if not said or said[0] in '£$€' else '£' if '£' in ask.text or not ask.has(r'dollar|euro') else ''}{said}"
    rows = shuffled(["Something that gets used up: good coffee, chilli sauce, cheese or a nice bottle", "A better version of a thing they use every day: socks, a mug, a torch, a penknife", "A meal you cook at home, theirs to choose", "A framed photo of a day they talk about",
                     "A bird feeder, seeds or a plant that looks after itself", "A book on the place, team or person they follow", "Tickets to a local match, talk or film, with you along", "The job they keep putting off, done for them"], ask.seed, ask.low)
    return f"## Gifts for {'your ' + who if who != 'them' else who}{f', about {limit}' if limit else ''}\n\nWhen someone says they don't want anything, they mean nothing to store. Pick something used up, used daily or done together.\n\n" + "\n".join(f"{i}. {row}" for i, row in enumerate(rows[:6], 1))


def gifts(ask: Ask) -> str:
    who = ask.find(r"\b(?:get|buy|give) (?:(?:my|a|an|the|our) )?([\w' -]{2,30}?)(?= for )") or ask.find(r"\b(?:for) (?:(?:my|a|an|the|our) )?([\w' -]{2,30}?)(?= who| that|$|[,.])")
    if ask.has(r"\b(?:doesn't|don't|does not|do not|never|didn't) (?:really )?(?:want|need|like)s? (?:anything|a thing|any|presents|gifts)\b|\bhas everything\b|\bnothing\b"):
        return _wants_nothing(ask, relation_of(ask) or "them")
    whose = "your" if ask.has(r"\b(?:my|our)\b") else "a"
    loves = ask.find(r"\b(?:who|that) (?:really )?(?:likes?|loves?|is into|enjoys?) ([\w ,'-]{3,50}?)(?=$|[.])")
    extra = (f"Something for {loves} they wouldn't buy themselves", f"A class, book or day out built around {loves}") if loves else ()
    return _stock(ask, "gift", f"Gift ideas{f' for {whose} {who}' if who else ''}", "(?:gift|present|idea)s?", 8, extra)


def dinners(ask: Ask) -> str:
    items = shuffled(tables()["lists"]["dinner"], ask.seed, ask.low)
    if ask.has(r"\bveg(?:etarian|an|gie)\b"):
        items = [i for i in items if not re.search(r"(?i)chicken|beef|salmon|sausage|fish|shepherd|burger|bolognese|pad thai", i)]
    return _numbered("Dinner ideas", items, _count(ask, "(?:dinner|idea|meal)s?", 7))


# -- dispatch -----------------------------------------------------------------


#: (what is being sold, how its listing opens, what a buyer asks about it)
_GOODS = (
    (r"\bcandles?\b", "Light it at the end of the day and let the room catch up with you. This {thing} is poured in small batches, so no two are quite alike.", "Scent:the notes, in the order you smell them|Burn time:hours|Wax and wick:soy, beeswax or rapeseed, and cotton or wood|Size:weight and jar|First burn:let the wax melt to the edge, about two hours, so it burns evenly after"),
    (r"\b(?:soap|cream|balm|lotion|scrub|shampoo)\b", "Simple, gentle and made in small batches. This {thing} does its one job well and leaves nothing behind but clean, soft skin.", "Scent:or unscented|Ingredients:the full list|Good for:skin type|Size:weight|Keeps for:months once opened"),
    (r"\b(?:necklace|earrings?|bracelet|ring|jewell?ery|brooch)\b", "Small enough for every day, made carefully enough to be noticed. Each {thing} is finished by hand.", "Metal:and any plating|Stone or beads:what they are|Size:length or ring size|Fastening:type|Arrives in:gift box or pouch"),
    (r"\b(?:shirt|jumper|hoodie|dress|scarf|hat|socks|bag|tote|jacket|sweater)\b", "The one you'll reach for without thinking. This {thing} is soft from the first wear and made to last past the season.", "Fabric:what it is made of|Fit:true to size, loose or neat|Sizes:which you have|Colours:which you have|Care:how to wash it"),
    (r"\b(?:cake|cookies?|biscuits?|brownies?|bread|jam|honey|chutney|chocolates?|sauce)\b", "Made by hand in small batches, with ingredients you'd find in your own kitchen. Good on the day it arrives, if it lasts that long.", "Flavour:what it tastes of|Ingredients:the full list|Allergens:say them plainly|Weight:and how many it feeds|Keeps for:days, and where to store it"),
    (r"\b(?:print|painting|poster|card|illustration|artwork)\b", "Something worth looking at twice. This {thing} is made to give a plain wall, or a plain day, a lift.", "Size:and whether a frame is included|Paper or canvas:weight and finish|Made with:ink, paint or print method|Edition:open or numbered|Sent:flat or rolled"),
    (r"\b(?:mug|bowl|vase|plate|pot|ceramic\w*|pottery)\b", "Thrown by hand, so the glaze settles a little differently each time. This {thing} is made to be used, not kept for best.", "Size:height and how much it holds|Clay and glaze:colour and finish|Dishwasher and microwave:safe or not|Made in:where|Sent:how it is wrapped"),
)


_WEAR = re.compile(r"\b(?:scratch\w*|dent\w*|worn|wear|chip\w*|crack\w*|stain\w*|missing|needs?|broken|faded|scuff\w*|marks?)\b", re.I)


def _sort_of_fact(fact: str) -> str:
    if re.search(r"[£$€]\s?\d|\b\d+ ?(?:quid|pounds|ono)\b", fact):
        return "price"
    return "wear" if _WEAR.search(fact) else "size" if len(fact.split()) < 3 else "said"


def _second_hand(ask: Ask) -> str | None:
    """"a kids bike, 16 inch, red, few scratches, £30": the thing, its price and what was said of it, nothing made up."""
    parts = [p.strip() for p in re.split(r"\s*[,;]\s*(?:and |but )?", ask.find(r"\b(?:listing|ad|advert)(?: (?:for|of|to sell))? (?:a |an |my |our |the )?(.+)")) if p.strip()]
    if len(parts) < 3:
        return None
    thing, *facts = parts
    price, size, longer, marks = [[f for f in facts if _sort_of_fact(f) == kind] for kind in ("price", "size", "said", "wear")]
    lines = [f"- {upper_first(proper(f))}" for f in longer] + [f"- Condition: used, {proper(m)}" for m in marks]
    about = ", ".join([upper_first(proper(thing)), *map(proper, size)])
    return "\n\n".join(p for p in (f"## {about}{f': {price[0]}' if price else ''}", "\n".join(lines), "Collection from [your area]. Message me if you'd like to see it or have any questions.") if p)


def product(ask: Ask) -> str:
    """A shop listing: what is known from the ask, and marked gaps for what only the seller knows."""
    if made := _second_hand(ask):
        return made
    what = ask.find(r"\b(?:description|listing|ad|advert)(?: (?:for|of|about))? (?:a |an |my |our |the )?(.+)") or "[product]"
    thing = proper(what)
    if kind := next((k for k in _GOODS if ask.has(k[0])), None):
        _, opening, facts = kind
        return "\n\n".join((f"## {upper_first(thing)}", opening.format(thing=thing), "\n".join(f"- **{f.partition(':')[0]}:** [{f.partition(':')[2]}]" for f in facts.split("|")), "*Tell me the scent, the size or the price, whatever applies, and I'll put it in.*".replace("the scent, the size or the price, whatever applies", "what goes in the brackets")))
    return "\n\n".join((
        f"## {upper_first(thing)}",
        f"A {thing} made to be used every day, from [material] that [what it does well: lasts, wipes clean, ages nicely].",
        "- **Size:** [width, depth, height]\n- **Made from:** [material and finish]\n- **Good for:** [who, and where they would use it]\n- **Care:** [how to look after it]\n- **In the box:** [what arrives, and whether it needs putting together]",
        f"[One line on where it is made, or what makes yours different.] Order by [time] and your {thing} arrives in [days].",
        "*Tell me the material, the size and the price and I'll put them in.*",
    ))


def review(ask: Ask) -> str:
    """A review in the shape that helps a reader; what it was like is theirs to say."""
    what = proper(re.sub(r"\s+(?:that|which|i)\b.*$", "", ask.find(r"\breview (?:for|of|about) (?:a |an |my |our |the )?(.+)"))) or "[the place or thing]"
    bad = ask.has(r"\b(?:bad|terrible|awful|poor|disappoint\w+|horrible|rude|worst|not good|negative)\b")
    eats = ask.has(r"\b(?:restaurant|cafe|pub|bar|takeaway|diner|food)\b")
    if bad:
        return (f"**Disappointing, and I'd hoped for better**\n\nWe tried this {what} on [day]. [What went wrong, in one plain sentence: the wait, the {'food' if eats else 'quality'}, how it was handled.] "
                "I raised it with [who] and [what they said or did].\n\nTo be fair, [one thing that was fine]. I'd come back if [what would need to change].\n\n*Keep to what happened and when: a review with facts in it is believed, and it is fair to them.*")
    return (f"**Really good, and I'll be back**\n\nI can't recommend this {what} enough. [{'The dish you had' if eats else 'The thing you liked most'}] was the standout: [what made it good, in a few words]. "
            f"[{'How the staff and the wait were' if eats else 'How it did what you needed'}.]\n\nGood for [who it suits]. If you go, [one tip: what to order, when to visit].\n\n*Tell me what you had and what stood out and I'll put it in.*")


def dating(ask: Ask) -> str:
    likes = ask.find(r"\b(?:who |i )(?:like|love|enjoy)s? ([\w ,'-]{3,80}?)(?=$|\.)") or "[two things you really do on a weekend]"
    return "\n\n".join((
        f"**Warm**\\\nWeekends are for {likes}. Looking for someone who [what matters to you] and won't mind [a small honest quirk].",
        f"**Playful**\\\nTwo truths and a lie: [truth], [truth], [lie]. Also: {likes}. Guess which and I'll buy the coffee.",
        "**Short**\\\n[Your job, in plain words]. [One thing you love]. Better at [a skill] than [a small failing].",
        "*One real detail beats three adjectives: a place, a dish, a song. Give me yours and I'll write them in.*"))


#: Titles by shape: each reads as one whatever the subject is.
def titles(ask: Ask) -> str:
    """Titles for a piece of writing, built from its subject; two subjects are set against each other."""
    what = ask.find(r"\b(?:about|on|for)\b.*?\b(?:about|on) (.+)") or ask.find(r"\b(?:about|on) (.+)")
    if not what:
        return "Tell me what it is about and I'll suggest some: “a title for my essay about social media and teenagers”."
    one, _, two = proper(what).partition(" and ")
    if two:
        made = [f"Growing up with {one}: what it does to {two}", f"{upper_first(one)} and {two}: who is shaping whom?", f"Beyond the headlines: {one} and {two}", f"{upper_first(two)} in the age of {one}", f"The two sides of {one} for {two}", f"What {one} gives {two}, and what it takes"]
        made = made if re.search(r"(?i)teen|child|young|student|kid|people", two) else made[1:3] + [f"How {one} and {two} shape each other", f"{upper_first(one)} or {two}? Why it isn't a choice", f"Where {one} meets {two}"]
    else:
        made = [f"Rethinking {one}", f"{upper_first(one)}: what we know and what we miss", f"The case for looking again at {one}", f"Why {one} matters now", f"The two sides of {one}", f"{upper_first(one)}, up close"]
    return _numbered("Titles", made, _count(ask, "titles?", 5 if ask.has(r"\btitles\b") else 3)) + "\n\n*Tell me the argument it makes and I'll build one around that.*"


def post(ask: Ask) -> str:
    """A post for a network of work or friends, from the news in the ask."""
    news = ask.find(r"\b(?:saying|announcing|to say|telling (?:people|everyone))(?: that)? (.+)")
    told = proper(re.sub(r"^i'?ve\b|^i\b", "I", news)) if news else ""
    about = ask.find(r"\babout (.+)")
    told = told or (about if re.search(r"\bnew (?:job|role|position)\b", about) else "")
    about = proper(about)
    if job := re.search(r"(?i)\bnew (?:job|role|position)(?: (?P<how>as .+?))?(?: (?P<where>(?:at|with|in) .+))?$", told):
        where = " ".join(p for p in (job["how"], job["where"]) if p)
        return "\n\n".join((f"Some happy news: I've started a new job{' ' + where if where else ''}.", "I'm looking forward to [what you'll be doing], and to learning from the people there.",
                            "Thank you to everyone who helped me get here, especially [name].", "If you're nearby or in the same line of work, say hello.", "*Shorter works too: the first line on its own is a good post.*"))
    lead = f"{upper_first(told)}." if told else f"I've been thinking about {about}." if about else "[Your news, in one line.]"
    return "\n\n".join((lead, "[Why it matters to you, in a sentence or two, with one real detail.]", "[What you learned, or what comes next.]", "[A question for the people reading, so they have something to answer.]", "*Tell me the detail and I'll write it in.*"))


def excuse(ask: Ask) -> str:
    """A way out that harms nobody; the plain one first, since it is the one nobody checks."""
    if ask.has(r"\b(?:late|lateness)\b"):
        return _numbered("Reasons for being late", ["I'm sorry I'm late. I misjudged how long the journey would take, and I've set off earlier for tomorrow.", "I'm running about [how long] behind because of [the train, traffic]. I'll be there by [time].",
                                                    "I overslept, and I'm sorry. I've caught up on [what you missed] and it won't be a habit."], 3) + "\n\nUse the one that is true. Say it once, say when you'll be there, and offer to make up the time."
    out = ask.has(r"\bleave|\bget out|\bgo home")
    made = ("I've got an early start, so I'm heading off. I've had a lovely time.", "I'm worn out, so I'm going to call it a night. Thank you for having me.", "I promised I'd be back by [time], so I need to run.", "I've got a headache coming on, so I'm going to slip away before it gets worse.") if out else (
        "I can't make it this time, but thank you for asking me.", "I've already got something on that day, sorry.", "I've had a long week and need a quiet one. Next time?", "Money's tight this month, so I'll sit this one out.")
    return _numbered("Ways to " + ("leave" if out else "say no"), list(made), 4) + "\n\nShort is best: say it once, thank them, and " + ("go. A long story is the part people question." if out else "stop there. A long story is the part people question.")


def _poem_or_card(ask: Ask) -> str:
    return composer_draft_verse.card(ask) or composer_draft_verse.poem(ask)


def riddle(ask: Ask) -> str | None:
    """A riddle whose answer is the subject: a known one when there is one, else its own dictionary meaning, put as "I am"."""
    from tessellate.ai import composer_reference as reference, composer_small_asks

    word = re.sub(r"^(?:an?|the|my) ", "", _about(ask).lower()) or ask.find(r"whose answer is (?:an? )?(\w+)")
    known = next((r for r in composer_small_asks.riddles() if re.search(rf"\b{re.escape(word)}\b[^?]*$", r, re.I)), "") if word else ""
    if known:
        return re.sub(r"\? ([^?]+)$", r"?\n\n*Answer: \1*", known)
    rows = [r for r in reference.senses(word)[1] if r[0] == "noun"] if word else []
    if not rows:
        return None
    start = re.sub(rf"\b{re.escape(word)}\b", "(I can't say)", f"I am {rows[0][1].split(';')[0]}.", flags=re.I)
    return f"I have {len(word.replace(' ', ''))} letters and begin with {word[0].upper()}.\n{start}\nWhat am I?\n\n*Answer: {word}.*"


_LETTER = (
    r"\be-?mails?\b|\bletter\b|\bmessage\b|\bsms\b|\btext (?:to|my|him|her|"
    r"them|telling|asking|saying|reminding|thanking|inviting|cancel(?:ling)?)\b|\bnote to\b|\b(?:thank[- ]?you|sick) (?:note|card)\b|\bresignation\b"
    r"|\bcomplaint\b|\bapology\b|\binvit(?:ation|e)\b|\bcondolences?\b|"
    r"\bcongratulations\b|\breferee\b|\breference request\b|\bleave request\b|\bsick day\b"
    r"|\b(?:farewell|goodbye|new year|get well) (?:message|note|card|wish)|\bhappy new year\b|\bout[- ]of[- ]office\b|\bspeech\b(?! about)|"
    r"\btoast\b|\beulogy\b|\bappointment\b|\bmeeting (?:request|invite)\b|\bpayment reminder\b|\breminder\b.*\b(?:pay|owe|invoice)|\b(?:birthday|christmas|get "
    r"well|sympathy|wedding) (?:card|wish(?:es)?)\b|\bcard for\b|\bask(?:ing)? (?:my )?(?:boss|manager|landlord|teacher)\b"
    r"|\bnotes? (?:to|for) (?:leave |give |put (?:through|on) )?(?:(?:my|the|our) )?(?:neighbou?rs?|teacher|school|cleaner|postman|babysitter|next door|(?:delivery )?driver|courier|delivery (?:man|person|guy)|carer|house ?sitter|guests?|flatmates?|housemates?|whoever)\b"
    r"|^(?:text|ask|tell(?! me)|thank|congratulate|invite|apologi[sz]e|resign|complain|remind|wish) "
)

#: (what names the form, its writer). The match nearest the start of the ask wins.
_FORMS = (
    (r"\bhaiku\b", composer_draft_verse.haiku),
    (r"\blimerick\b", composer_draft_verse.limerick),
    (r"\bacrostic\b", composer_draft_verse.acrostic),
    (r"(?:\b(?:birthday|christmas|get well|thank[- ]you|wedding|baby) )?(?:\bcard )?\b(?:rhyme|verse)\b", _poem_or_card),
    (r"\bpoe(?:m|try)\b", composer_draft_verse.poem),
    (r"\briddles? (?:about|on|for|whose answer is)\b", riddle),
    (r"\bsong\b|\blyrics\b|\brap\b", composer_draft_verse.song),
    (r"\bstory\b|\bbedtime tale\b|\btale about\b", composer_draft_verse.story),
    (r"\b(?:\w+ )?names?\b(?= (?:ideas|for))|\b(?:baby|girl|boy|girls?'|boys?'|girls|boys|cat|dog|pet|team|band|blog|app|business|company|shop|cafe) names?\b", names),
    (r"\bproduct descriptions?\b|\bdescription (?:for|of) (?:a|an|my|our) product\b|\b(?:sales |shop |ebay |etsy )?listing\b|\b(?:ad|advert) (?:for|to sell)\b", product),
    (r"\btitles?\b(?=.*\b(?:essay|article|story|book|blog|post|paper|report|assignment|project|video|presentation|talk|poem)\b)", titles),
    (r"\b(?:linkedin|facebook|instagram|social media|social) (?:post|update)\b|\bpost (?:for|on) (?:linkedin|facebook|instagram|social media)\b", post),
    (r"\bexcuses?\b", excuse),
    (r"\bcaptions?\b", captions),
    (r"\btweets?\b", tweets),
    (r"\breview (?:for|of|about)\b|\breview$", review),
    (r"\b(?:dating|tinder|hinge|bumble)\b.*\b(?:profile|bio)\b", dating),
    (r"\bbio\b|\bbiography for me\b", bio),
    (r"\bslogans?\b|\btaglines?\b", slogans),
    (r"\bice[- ]?breakers?\b", icebreakers),
    (r"\bconversation (?:starters?|topics?)\b", starters),
    (r"\b(?:gift|present) (?:ideas?|suggestions?)\b|\bideas? for (?:a |an )?(?:[\w']+ ){0,2}(?:gift|present)\b|\b(?:gift|present)s? for\b|\bwhat (?:should|can|could|do|to) (?:i |we )?(?:get|buy|give) .+ for (?:\w+ ){0,2}(?:christmas|birthday|anniversary|graduation|retirement|wedding|(?:mother|father)'?s'? day)\b", gifts),
    (r"\bdinner (?:ideas?|suggestions?)\b|\bideas? for (?:dinner|tea)\b|\bwhat (?:to|should i) (?:cook|make for dinner)\b", dinners),
    (_LETTER, composer_draft_letters.letter),
)


def _refused(low: str) -> bool:
    return any(re.search(pattern, low) for pattern in _NOTEBOOK)


def _written(ask: Ask, today: datetime.date) -> str | None:
    """The form named first in the ask, then any plan, then the general plan."""
    found = []
    for pattern, writer in _FORMS:
        if hit := re.search(pattern, ask.low):
            found.append((hit.start(), len(found), writer, False))
    for pattern, builder in composer_draft_plans.PLANS:
        if hit := re.search(pattern, ask.low):
            found.append((hit.start(), len(found), builder, True))
    if found:
        _, _, writer, dated = min(found, key=lambda f: f[:2])
        return writer(ask, today) if dated else writer(ask)
    if re.search(r"^(?:plan\b|(?:make|write|give|create|i need)\b.{0,20}\bplan\b)", ask.low):
        return composer_draft_plans.general_plan(ask, today)
    return None


def snippet(request: Request) -> str | None:
    """The piece of code a request names its language for, or None."""
    text = _mended(_source(request.raw))
    ask = Ask(text=text, low=text.lower(), seed=request.seed)
    return composer_draft_code.code(ask) if composer_draft_code.language(ask) else None


def spelled_out(request: Request) -> str | None:
    """A formula, command or style whose every part the ask names, whatever verb it opens with."""
    text = _source(request.raw)  # as typed: "refunded" is a cell's own word, not a slip
    ask = Ask(text=text, low=text.lower(), seed=request.seed)
    return composer_code_said.code(ask) or composer_draft_plans.to_see(ask) or None


def draft(request: Request, today: datetime.date) -> str | None:
    """The piece asked for, in Markdown, or None when this is not something to write here."""
    text = _mended(_source(request.raw))
    low = text.lower()
    if not text:
        return None
    ask = Ask(text=text, low=low, seed=request.seed)
    # A script that names its language is code even when it is for "my documents".
    if composer_draft_code.language(ask) and (snippet := composer_draft_code.code(ask)):
        return snippet
    if _refused(low):
        return None
    return composer_draft_code.code(ask) or _written(ask, today)
