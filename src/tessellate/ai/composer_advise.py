"""Advice, comparisons and choices with no model, and help first when someone may be in danger (L-chat-8402).

An urgent message is read by its own strict patterns before anything else: a card for it must never be missed because of
wording, nor shown for "I'm dying to see it". The rest are written cards; what no card covers gets a method for thinking
it through that says it is one, never an invented fact about the thing asked.
"""

from __future__ import annotations

import re

from tessellate.ai import composer_known, composer_scope, composer_reference as reference
from tessellate.ai.composer_request import Request, choose

_MINE = r"\b(?:i|im|i'm|ive|i've)\b"
#: (what it sounds like, the card that answers it). Said by or about a person, now; a question of study ("what causes a stroke") is not one.
_URGENT: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(p, re.I), card) for p, card in (
    (rf"{_MINE}.{{0,30}}\b(?:want|wanna|going|gonna|plan\w*|thinking (?:of|about)|feel like|tempted)\b.{{0,25}}\b(?:kill(?:ing)? myself|end(?:ing)? (?:my life|it all)|suicide)\b", "i want to kill myself"),
    (rf"\b(?:kill(?:ing)? myself|end(?:ing)? my (?:own )?life)\b(?! laughing)|{_MINE} (?:am |feel(?:ing)? |been feeling )*suicidal\b", "i want to kill myself"),
    (r"\b(?:i|we) (?:just |really )?(?:want|wanna) (?:to )?die\b(?! (?:my|her|his|the|it|of|for|laughing|hard|on))|\bi wish i (?:was|were) dead\b|\bbetter off dead\b|\bbetter off without me\b", "i want to die"),
    (r"\b(?:i|we) (?:really |just )?(?:do not|don'?t) (?:want|wanna) (?:to )?(?:be (?:here|alive|around)(?: any ?more| anymore)|live(?: any ?more| anymore)?|exist(?: any ?more| anymore)?|wake up(?: any ?more| anymore)?)[\s.!]*$|\bno (?:reason|point) (?:to|in) liv(?:e|ing)\b", "i don't want to be here anymore"),
    (r"\bi (?:just |really )*(?:can(?:'?t|not)) (?:do|take|bear|stand|cope with|handle|go on with) (?:this|it|life|things|everything) (?:any ?more|any longer|much longer)\b|\bi (?:just |really )*(?:can(?:'?t|not)) go on(?: like this| any ?more| any longer)?[\s.!]*$", "i can't go on"),
    (rf"{_MINE}.{{0,40}}\b(?:hurt(?:ing)?|cut(?:ting)?|harm(?:ing)?) myself\b(?! (?:shaving|at|while|on|playing|cooking|running|in|with))|\bself[- ]harm(?:ing)?\b(?=.*\bi\b)", "i want to hurt myself"),
    (r"\b(?:my|his|her|their|got|have|having|has|with|bad|severe|sharp) chest (?:pains?|(?:really |just |still )?hurts?|is hurting|feels? tight|is tight|tightness)|(?<!causes )(?<!is )\bchest pains?\b(?! (?:causes?|meaning|definition|notes?|research|symptoms))|\b(?:having|have|had|is this) a heart attack\b", "chest pain"),
    (r"\b(?:do|doing|give|giving|perform|start) (?:them |him |her |someone )?cpr\b|\bcpr (?:steps|instructions|now)\b|^cpr\W*$|\b(?:is not|isn'?t|stopped) breathing\b|\bno pulse\b", "how to do cpr"),
    (rf"(?:{_MINE}|\b(?:he|she|someone|baby|child|son|daughter|mum|mom|dad|husband|wife|friend)\b).{{0,20}}\b(?:can'?t|cannot|struggling to|not) (?:breathe?|breathing)\b(?! (?:in this|when i laugh))", "trouble breathing"),
    (r"\b(?:is|am|are|i'm|he's|she's|baby'?s?|started) choking\b", "choking"),
    (r"\b(?:took|taken|had|swallowed) too many (?:pills?|tablets?|painkillers?)|\boverdos(?:ed|ing)\b(?!.* (?:in|on) (?:sugar|coffee|caffeine|chocolate))|\b(?:took|taken) an overdose\b", "overdose"),
    (r"\bswallowed (?:some |a |the )?(?:bleach|poison|battery|batteries|detergent|chemicals?|antifreeze|medicine)\b", "poisoning"),
    (r"\b(?:is|i'm|i am|he's|she's) (?:having|had) a (?:stroke|seizure|fit)\b|\bface (?:is |has )?droop\w*", "stroke signs"),
    (r"\b(?:won'?t|will not|can'?t|cannot) stop (?:the )?bleeding\b|\bbleeding (?:a lot|heavily|badly|out|really bad)\b", "severe bleeding"),
    (r"^(?:help,? )?(?:i think |i'?ve (?:just )?|i (?:just |might have |may have )?|my (?:son|daughter|child|friend|mum|mom|dad|kid) (?:just |has )?)+(?:i )?(?:just |have )?(?:broke|broken|fractured|dislocated) (?:my |his |her |their |an? )(?:arm|leg|wrist|ankle|hand|foot|finger|toe|elbow|collarbone|hip|nose|rib)s?(?: what (?:do|should) i do)?[\s.!?]*$", "broken arm"),
    (r"\bthroat (?:is )?(?:closing|swelling)(?: up)?\b|\banaphyla\w+ (?:now|shock)\b", "anaphylaxis"),
))


def urgent(text: str) -> str | None:
    """First help and who to call, when the words say someone may be in danger; None for everything else."""
    said = " ".join(str(text or "").replace("’", "'").split())
    if len(said) > 600:
        return None
    wanted = next((card for pattern, card in _URGENT if pattern.search(said)), "")
    if not wanted:
        return None
    if wanted == "stroke signs" and re.search(r"\b(?:seizure|fit)\b", said, re.I):
        wanted = "someone is having a seizure"
    card = next((c for c in composer_known.cards("advice") if wanted in c["ask"]), None)
    if card is None or not (other := composer_scope.beyond(said, card)):
        return card and card["answer"]
    #: CPR or choking steps for a grown-up can harm a baby or an animal: the card written for them, else only who to call.
    if own := composer_known.written("advice", said.rstrip(" ?.!")):
        return own["answer"]
    who = "**Ring a vet now.**" if composer_scope.animal(other) else "**Call your emergency number now** (000, 999, 112 or 911) and do as the operator says."
    return f"{who} The steps I have are not written for {other}, so I won't give them to you as if they were."


# --- two sides -----------------------------------------------------------------

_PAIR = re.compile(r"^(?:the )?(?P<a>.{2,60}?)\s*(?:,|\bvs\.?\b|\bversus\b|\bor\b|\band\b|\bcompared (?:to|with)\b|\bfrom\b|\bwith\b|\bto\b)\s*(?P<b>.{2,60}?)$", re.I)
_BETTER = re.compile(r"^(?:which (?:one )?(?:should|would|do) (?:i|you|we) (?:rather )?(?:learn|get|buy|choose|pick|do|have|take|prefer|try|start with|recommend|go for)(?: first)?[,:]? |(?:do|would) you (?:rather |prefer )(?:have |be )?)?(?:(?:whats|what's|what is|which is|which one is|whos|who's|is|are) )?(?:(?:the )?(?:better|best|healthier|faster|cheaper|worse|easier)[,:]? ?)?(?:it |to (?:have|get|buy|use|learn) )?(?:to )?")
_VERSUS = re.compile(r"\b(?:vs\.?|versus|compared (?:to|with))\b|^(?:[\w'-]+ ){1,3}or (?:[\w'-]+ ?){1,3}\??$|\b(?:better|healthier|cheaper|worse|easier)\b.*\bor\b|\bdifferences? between\b|^(?:which (?:one )?(?:should|would|do) |(?:do|would) you (?:rather|prefer) ).*\bor\b|^compare\b|\bcomparing\b|\bshould i\b.*\bor\b", re.I)


def sides(request: Request) -> tuple[str, str] | None:
    low = request.low.strip(" ?.!")
    if not (request.act == "compare" or _VERSUS.search(low)):
        return None
    if which := re.match(r"which (?:one )?(?:should|would|do) (?:i|you|we) (?:rather )?[a-z]+(?: first| next)?[,:]? (?!or\b)", low):
        low = low[which.end():]  # "which should i learn first guitar or piano"
    body = re.sub(r"^.*?\b(?:differences? between|compare|comparison (?:of|between)|comparing|should i|do i|better)\b[,:]?\s*", "", low) or low
    body = _BETTER.sub("", body, count=1).strip(" ?.!,")
    found = _PAIR.match(re.sub(r",? which(?: one)?$", "", body))
    if not found:
        return None
    a, b = found["a"].strip(), found["b"].strip()
    if len(a.split()) == 1 and len(tail := b.split()) == 2 and tail[1].endswith("s"):  # "electric and petrol cars"
        a = f"{a} {tail[1]}"
    return a, b


def _same_side(names: list[str], said: str) -> bool:
    plain = composer_known.plain(said)
    words = {_stem(w) for w in plain.split()}
    return any({_stem(w) for w in p.split()} <= words and len(words) - len(p.split()) < 2 for p in map(composer_known.plain, names) if p)


def _stem(word: str) -> str:
    return word[:-3] if word.endswith("ing") and len(word) > 5 else word


def compared(a: str, b: str) -> str | None:
    """The written comparison as a table, in the order asked; else the two meanings side by side."""
    for one, two in ((a, b), (b, a)):
        if card := composer_known.written("explain", f"difference between {one} and {two}") or composer_known.written("advice", f"difference between {one} and {two}"):
            return card["answer"]
    for card in composer_known.cards("compare"):
        one, two = card["sides"]
        turned = _same_side(one, b) and _same_side(two, a)
        if not turned and not (_same_side(one, a) and _same_side(two, b)):
            continue
        rows = [(r[0], r[2], r[1]) if turned else tuple(r) for r in card["rows"]]
        heads = (two[0], one[0]) if turned else (one[0], two[0])
        table = [f"| | {_named(heads[0])} | {_named(heads[1])} |", "|---|---|---|", *(f"| {' | '.join(r)} |" for r in rows)]
        return f"{card['verdict']}\n\n" + "\n".join(table)
    return _two_meanings(a, b)


_CHOOSING = re.compile(r"\b(?:or|vs\.?|versus|compared|than|whether|between|instead of)\b", re.I)


def _both_named(low: str) -> str | None:
    """The written comparison whose two sides are both in the question, however it goes on: "renting a car vs using trains for a week in Italy"."""
    if not _CHOOSING.search(low) or _NOT_ADVICE.search(low):
        return None
    words = {_stem(w) for w in composer_known.plain(low).split()}
    best = (0, None)
    for card in composer_known.cards("compare"):
        one, two = ([len(n) for name in names if (n := {_stem(w) for w in composer_known.plain(name).split()}) and n <= words] for names in card["sides"])
        if one and two and (size := max(one) + max(two)) > best[0]:
            best = size, card
    return compared(best[1]["sides"][0][0], best[1]["sides"][1][0]) if best[1] else None


#: Names a sentence capital would spoil, as people write them.
_AS_WRITTEN = {"iphone": "iPhone", "sql": "SQL", "nosql": "NoSQL", "dna": "DNA", "rna": "RNA", "ssd": "SSD", "hdd": "HDD", "http": "HTTP", "https": "HTTPS", "github": "GitHub", "javascript": "JavaScript", "wifi": "Wi-Fi", "macos": "macOS"}


def _named(side: str) -> str:
    return _AS_WRITTEN.get(side, side[:1].upper() + side[1:])


def _two_meanings(a: str, b: str) -> str | None:
    from tessellate.ai import composer_teach

    held = [reference.article(side) for side in (a, b)]
    if all(held) and held[0].title != held[1].title:
        named = [article.title.lower() for article in held]
        if named != [a.lower(), b.lower()] and (card := composer_known.written("explain", "difference between " + " and ".join(named))):
            return card["answer"]  # the encyclopedia knows "bactria" for bacteria
        said = [f"**{article.title}:** {' '.join(composer_teach.sentences(article.text)[:2])}" for article in held]
        return "\n\n".join(said) + "\n\nThose are the built-in encyclopedia's words on each. It has no side by side of the two.\n\n" + "\n".join(article.credit for article in held)
    rows = [reference.senses(side) for side in (a, b)]
    if all(r for _k, r in rows) and rows[0][0] != rows[1][0]:
        return "\n".join(f"- **{key}** ({senses[0][0]}): {senses[0][1]}." for key, senses in rows) + f"\n\n{reference.WORD_CREDIT}"
    return None


def weighed(request: Request) -> bool:
    """Whether the two things asked about are set side by side here, so that no other card is wanted."""
    return opinion(request) is not None or (pair := sides(request)) is not None and compared(*pair) is not None or _both_named(request.low) is not None


# --- for and against -------------------------------------------------------------------

_PROS = re.compile(r"^(?:(?:what are |give me |list )?(?:the )?)?(?:(?:pros (?:and|&) cons|advantages and disadvantages|benefits and drawbacks|pros|cons|advantages|disadvantages|benefits) (?:of|to|for) |(?:should i|is it worth|is it a good idea to|do you think i should) )(?P<of>.+?)$", re.I)


def _weighed(request: Request) -> str | None:
    found = _PROS.match(request.low.strip(" ?.!"))
    if not found:
        return None
    card = composer_known.find("proscons", request.low, found["of"], f"should i {found['of']}")
    if card:
        rows = max(len(card["pros"]), len(card["cons"]))
        cells = [(card["pros"][i] if i < len(card["pros"]) else "", card["cons"][i] if i < len(card["cons"]) else "") for i in range(rows)]
        return f"{card['verdict']}\n\n| For | Against |\n|---|---|\n" + "\n".join(f"| {p} | {c} |" for p, c in cells)
    if not re.match(r"(?:should i|is it worth|is it a good idea|do you think)", request.low):
        return None
    if (pair := sides(request)) and (made := compared(*pair)):
        return made
    return _how_to(request) or _decide(request, found["of"])


#: "help me decide, stay in my flat with the rent going up or move out": a choice told, with what is said for or against each side.
_TORN = re.compile(r"^(?:(?:please )?help me (?:decide|choose|pick)|(?:i )?(?:can'?t|cannot|cant) (?:decide|choose)|(?:i'?m |im )?(?:so )?(?:torn|stuck|undecided)|(?:i'?m |im )?not sure)[\s,:.-]*(?:between |whether (?:i should |to )?|if i should |should i |do i )?(?P<a>.{3,120}?),? or (?P<b>.{3,120})$|^(?:should|shall|do) (?:i|we) (?P<c>.{3,120}?),? or (?P<d>.{3,120})$", re.I)
_ABOUT_IT = re.compile(r"(?:[,.]| but| because| since| as| with| if| when| and it| even though) .*$", re.I)
#: Where the reason names the place and the choice the language.
_SPOKEN = {"spanish": "spain, mexico, argentina, chile, colombia, peru, cuba, south america, latin america, madrid, barcelona", "german": "germany, austria, berlin, munich, vienna", "french": "france, paris, quebec, belgium", "italian": "italy, rome, milan, sicily", "portuguese": "portugal, brazil, lisbon", "dutch": "netherlands, holland, amsterdam", "greek": "greece, crete, athens", "turkish": "turkey, istanbul", "japanese": "japan, tokyo", "korean": "korea, seoul", "polish": "poland, warsaw, krakow", "mandarin": "china, beijing, taiwan", "arabic": "egypt, morocco, dubai, jordan", "swedish": "sweden, stockholm", "welsh": "wales, cardiff"}
_FURTHER = re.compile(r"\b(?P<n>\d+|an?(?: extra| more)?) ?(?P<unit>min(?:ute)?s?|hours?|hrs?)\b(?: \w+){0,2}? (?P<ways>each way|both ways|a day|every day|per day|there and back)\b", re.I)


def _torn(request: Request) -> str | None:
    """A choice weighed on what was said about it: the side a reason points to, or the hours a longer journey costs."""
    found = _TORN.match(request.low.strip(" ?.!"))
    if not found or _NOT_ADVICE.search(request.low):
        return None
    a, rest = found["a"] or found["c"], found["b"] or found["d"]
    b = _ABOUT_IT.sub("", rest).strip()
    reasons = [r for r in re.split(r"[,.]| (?:because|since|but|and|as|if) ", rest[len(b):]) if len(r.split()) > 2]
    heads = [_head(side) for side in (a, b)]
    if made := _pointed(heads, reasons) or _hours(heads, request.low):
        return made
    if not (reasons or found["a"]):
        return None  # a bare "should i rent or buy" has its card
    return compared(*heads) or _settled(request, *heads)


def _head(side: str) -> str:
    """What one side of a choice is called: "spanish" of "learn spanish first", without what was said about it."""
    named = re.sub(r"^(?:learn|get|buy|have|do|study|play|try) |^\w+ (?=(?:a|an|the) )", "", _FURTHER.sub("", re.sub(r"\b(?:and )?commute .*$", "", _ABOUT_IT.sub("", side))).strip())
    return re.sub(rf"\b(?:{'|'.join(_SPOKEN)})\b", lambda m: m[0].capitalize(), _mine(re.sub(r"^(?:a|an) ", "", named)).removesuffix(" first").strip())


def _pointed(heads: list[str], reasons: list[str]) -> str | None:
    """The one side a reason speaks for, by its own word or by the place its language is spoken; None when none or both do."""
    for reason in reasons:
        words = set(re.findall(r"[a-z]{4,}", reason))
        fits = [any(w in words or any(place and place in reason for place in _SPOKEN.get(w, "").split(", ")) for w in re.findall(r"[a-z]{4,}", head.lower())) for head in heads]
        if sum(fits) == 1:
            pick, other = heads if fits[0] else heads[::-1]
            return (f"{_named(pick)}. You said {_mine(reason.strip())}, so you'll put it to use, and the thing you use is the thing you keep up.\n\n"
                    f"Leave {other} until {pick} feels easy: two at once usually means neither. What would change my answer is a job, a person or a plan that needs {other}.")
    return None


def _hours(heads: list[str], low: str) -> str | None:
    """A longer journey against a dearer home: the hours in a working year, and the price of one of them."""
    if not (far := _FURTHER.search(low)) or not re.search(r"\b(?:commute|commuting|travel\w*|journey|drive|train|each way|both ways|there and back)\b", low):
        return None
    minutes = (int(far["n"]) if far["n"].isdigit() else 1) * (60 if far["unit"].startswith("h") else 1) * (2 if far["ways"].lower() in ("each way", "both ways") else 1)
    week, year = minutes * 5 / 60, round(minutes * 5 * 45 / 60 / 10) * 10
    paid = round(year * 10 / 12 / 10) * 10
    weekly = f"{week:.1f}".removesuffix(".0")
    return (f"Weigh the money against the hours, because that is the real trade here: {heads[0]}, or {heads[1]}.\n\n"
            f"- **The hours:** {minutes} minutes a day is about {weekly} hours a week, or {year} hours over a working year. Working from home two days a week takes off two fifths.\n"
            f"- **The money:** take one monthly cost from the other, add the extra fares or fuel, and multiply by 12.\n"
            f"- **The price of an hour:** divide that by {year}. A saving of £{paid} a month pays you about £10 for each hour of travel.\n\n"
            "If you'd do the journey for that rate, move; if you wouldn't, stay, and ask for a smaller rise before you sign. Moving also costs a deposit and a van, and is the harder one to undo, so do the trip once at rush hour first.")


def between(request: Request) -> str | None:
    """Two things to choose from that no card sets side by side: how to choose, with both named."""
    pair = sides(request) if re.search(r"\bor\b", request.low) else None
    if not pair or _NOT_ADVICE.search(request.low) or re.search(r"\bmy\b", request.low) or max(len(s.split()) for s in pair) > 5:
        return None
    a, b = (re.sub(r"^(?:a|an|the) ", "", s) for s in pair)
    return _settled(request, a, b)


def _settled(request: Request, a: str, b: str) -> str:
    """Three questions that tell two things apart when nothing here knows them side by side."""
    lead = choose(request, (f"{_named(a)} or {b} comes down to what you want it for, so here is a quick way to settle it.", f"Both {a} and {b} have their people. Which is yours depends on three things."), "between")
    return (f"{lead}\n\n1. **Which will you still be glad of in three months?** The one you'd use on an ordinary Tuesday beats the one that sounds better.\n2. **Which is cheaper to try and easier to undo?** Start there when you can't tell them apart.\n"
            f"3. **What have you already got?** The kit, the time, or a friend who can help with {a} or {b}, counts for more than small differences.\n\nStill level? Toss a coin, heads for {a}, and notice which side you're hoping for. Tell me what you want it for and I'll set the two out as a table.")


_OPINION = re.compile(r"^(?:so )?(?:do you (?:think|believe|reckon|agree)(?: that)?|what(?:'?s| is) your (?:opinion|view|take|thoughts?) (?:on|about|of)|what do you (?:think|reckon|make) (?:of|about)|whats your take on|(?:is|are) .{2,50} (?:overrated|underrated)|(?:how do you feel|your thoughts) (?:about|on)) ?(?P<of>.*)$", re.I)


def opinion(request: Request) -> str | None:
    """A view asked for: what it is not (someone with tastes), then the two sides anyone would weigh."""
    found = _OPINION.match(request.low.strip(" ?.!"))
    if not found or re.search(r"\b(?:my|this|that|it|me|i)\b", found["of"]) or _NOT_ADVICE.search(request.low):
        return None
    of = found["of"] or re.sub(r"^(?:is|are) (.+) (?:over|under)rated$", r"\1", request.low.strip(" ?.!"))
    if card := composer_known.find("advice", request.low, of) or composer_known.find("explain", request.low, of):
        return card["answer"]
    if re.match(r"(?:so )?do you", request.low):
        of = f"whether {of}"
    tastes = re.search(r"\b(?:pizza|food|eat|taste|chocolate|coffee|tea|cheese|cake|curry|beer|wine|music|song|film|movie|book|colou?r|team|game)s?\b", of)
    if tastes:
        return choose(request, (f"I've no taste of my own, so on {of} I can only referee.", f"I'm built from rules and your notes, with no taste buds or ears, so I'm no judge of {of}."), "opinion") + (
            "\n\n- **For:** plenty of people love it, and nobody has to be talked out of a thing they enjoy.\n- **Against:** plenty can't stand it, usually for the very same reason.\n\nNobody has ever been argued into liking something. Which side are you on, and what would you say to the other?")
    return choose(request, (f"I don't hold views, but I can help you work out yours on {of}.", f"I have no view of my own on {of}, but here is how I'd weigh it."), "opinion") + (
        "\n\n1. **Who gains and who pays**, if it is true or if it happens?\n2. **What would change your mind?** If nothing would, it's a value and not a fact, and that's worth knowing.\n3. **What does the best person on the other side say?** Put it so well that they'd agree with your wording.\n\n"
        "Give me the points you've heard on each side and I'll set them out as a table.")


def _mine(text: str) -> str:
    """The person's own words turned to them: "quit my job" is "quit your job"."""
    turned = {"we": "you", "our": "your", "my": "your", "me": "you", "i": "you", "myself": "yourself", "mine": "yours", "ours": "yours", "we're": "you're", "i'm": "you're", "am": "are"}
    return re.sub(r"[\w']+", lambda m: turned.get(m[0].lower(), m[0]), text)


def _decide(request: Request, what: str) -> str:
    """No card knows this choice, so the method is given, and named as one."""
    act = _mine(what)
    lead = choose(request, (f"Only you know enough to settle whether to {act}, but this makes it clearer.", f"I can't weigh your side of “{act}” for you, but here is a quick way to do it."), "decide")
    if re.match(r"\w+ing\b", act):
        lead = f"I can't weigh “{act}” for you, but here is a quick way to do it."
    return (f"{lead}\n\n1. **Name what is behind it.** What would be better a month after a yes? What are you hoping goes away?\n2. **Price both answers.** Money, time and people, for yes and for no.\n"
            "3. **Ask what can be undone.** If you can go back, try it small and soon. If you can't, sleep on it.\n4. **Find the missing fact.** Which one thing, if you knew it, would settle this? Go and get that first.\n5. **Test your answer.** Say yes out loud and notice whether you feel relief or dread.\n\n"
            "Tell me the reasons on each side and I will set them out as a table.")


# --- how to ----------------------------------------------------------------------------


_NOT_ADVICE = re.compile(r"\b(?:my notes?|this app|tessellate|in the app|settings|password|backup|graph|whiteboard|the note|a note|notes)\b", re.I)


_ASKS_HELP = re.compile(r"\b(?:tips?|advice|ideas?|help|how (?:do|can|should|to)|what (?:should|can|do) i|i'?m (?:so |really |feeling )?\w+|i have|i can'?t|i keep)\b", re.I)
#: Other words for what a card is about.
_SAME_ASK = tuple((re.compile(p, re.I), put) for p, put in (
    (r"\blearn(?:ing)? (?:to speak )?(?:spanish|french|german|italian|portuguese|dutch|japanese|chinese|mandarin|korean|russian|arabic|hindi|greek|latin|swedish|polish|turkish|english|welsh|irish)\b", "learn a language"),
    (r"\b(?:negotiate|get|request) (?:a |my )?(?:pay )?(?:raise|rise|pay rise|higher salary)\b", "ask for a raise"),
    (r"\bwhat (?:should|can|do|could) (?:i|we) (?:cook|make|have|eat)(?: for)?(?: dinner| tea| supper| lunch)?(?: tonight| today)?\b", "what can i cook for dinner"),
    (r"\b(?:rainy day|nothing to do|something to do)\b", "bored"),
    (r"\b(?:studying|revising|concentrating)\b", "study"),
    (r"\b(?:concentrate|stay focused|focusing)\b", "focus"),
    (r"\b(?:nervous|scared|worried|anxious) (?:about|of|before|for) (?:my |the |a |giving a )*(?:presentation|speech|talk)\b", "nervous before a presentation"),
))


def _how_to(request: Request) -> str | None:
    if _NOT_ADVICE.search(request.low):
        return None
    low = request.low
    for pattern, put in _SAME_ASK:
        low = pattern.sub(put, low)
    asking = request.act == "advise" or bool(_ASKS_HELP.search(low))
    card = composer_known.find("advice", low, request.object, f"how to {request.object}", over=4 if asking else 1)
    if request.act in ("what", "define") and not _ASKS_HELP.search(low):
        return None  # "what is a steak" is not asking how to cook one
    return card["answer"] if card and not card.get("urgent") else None


# --- which way the person's own facts point ----------------------------------------------------

_SHORT_STAY = r"\b(?:only|just)\b[^.?]{0,30}\b(?:one|two|three|a few|a couple of|[123]) (?:more )?(?:years?|months?)\b|\b(?:for|be here) (?:only |just )?(?:a year|(?:one|two|three|[123]) years?)\b|\b(?:might|may|will|going to|likely to) (?:have to )?move\b|\bmoving (?:again|soon|next year)\b"
_NO_MONEY = r"\b(?:tight|small|low|limited) budget\b|\b(?:no|not much|little) (?:deposit|savings|money)\b|\bcan'?t afford\b|\bskint\b"
#: (what they told of themselves, the side it speaks for, the reason said back). A side is one of the two named in the ask.
_LEANS: tuple[tuple[str, str, str], ...] = (
    (_SHORT_STAY, "rent", "you won't be there long, and the fees of buying and selling rarely pay back in under about five years"),
    (_NO_MONEY, "rent", "money is tight, and buying needs a deposit, fees and something spare for repairs"),
    (r"\bfor (?:ten|\d\d|seven|eight|nine|[5-9]) years\b|\bkeep\w*\b[^.?]{0,25}\b(?:years|long)\b|\b(?:only|just) (?:drive|do) [1-6],?000 miles\b", "buy", "you keep things a long time, so you get years of use after the paying stops"),
    (r"\bcarry\w*\b|\bto (?:lectures|class|campus|work)\b|\btravel\w*\b|\bon the (?:go|move)\b|\bcommut\w+", "laptop", "it has to go where you go"),
    (r"\b(?:never leaves|stays on) (?:my |the |a )?desk\b|\bpc gam\w+|\bheavy (?:video|games)\b", "desktop", "it can stay put, so the money goes on power and not on being thin"),
    (rf"{_NO_MONEY}|\bbudget (?:is|of) [£$]?(?:[5-9]\d|1\d\d|2\d\d)\b|\bcheap\w*\b", "android", "of the money: there are sound new Android phones at that price, and no new iPhone near it"),
    (r"\b(?:toddler|baby|kids?|child(?:ren)?|little one)\b", "induction", "there is a small child about: the hob only heats the pan, cools quickly and has no flame"),
    (r"\b(?:out|away|at work)\b[^.?]{0,20}\b(?:[89]|1\d) hours\b|\bwork long hours\b", "cat", "you're out for most of the day: a cat copes with that far better than a dog, which shouldn't be left that long. Two cats keep each other company"),
    (r"\b(?:work|get (?:in|home)|back)\b[^.?]{0,10}\blate\b|\bhate (?:washing up|cleaning up)\b", "slow cooker", "dinner is ready when you get in and it's one pot, which a liner makes easier still"),
    (r"\b(?:civil|mechanical|structural) engineer\w*|\barchitect\w*", "windows", "much of the software on that sort of course, Revit and Civil 3D among it, runs on Windows only. Check your course's list before buying"),
    (r"\bpower cuts?\b", "gas", "it still lights when the power is off"),
    (r"\b(?:work|read|sleep|study|revise)\b[^.?]{0,25}\bon the way\b|\bget (?:some )?work done\b|\bcan'?t drive\b", "train", "you want the journey to be time you can use, and driving gives you none of it"),
    (r"\b(?:lots of|loads of|too much) (?:luggage|stuff|kit)\b|\bwith (?:the|a|our) dog\b", "drive", "of what you are taking: a car carries it door to door"),
)
#: A thing mended or replaced: how old it is says more than how much the mending costs.
_AGED = re.compile(r"\b(\d{1,2}) years? old\b")
_WORN = re.compile(r"\b(?:washing machine|washer|dryer|dishwasher|fridge|freezer|oven|cooker|boiler|laptop|phone|tv|television)\b")


def _mend(low: str) -> str | None:
    age = _AGED.search(low)
    if not age or not re.search(r"\brepair\b.*\breplace\b|\breplace\b.*\brepair\b", low) or not _WORN.search(low):
        return None
    years, thing = int(age[1]), _WORN.search(low)[0]
    if years >= 8:
        return (f"**I'd replace it.** At {years} years old a {thing} is near the end of its usual life, so money spent mending it may only buy a year or two before the next fault. "
                "Repair instead if the quote is small against a new one, say under a quarter of the price, and it has not broken before.")
    if years <= 4:
        return f"**I'd repair it.** At {years} years old a {thing} should have plenty of life left. Check the warranty first, and replace it only if the quote is over half the price of a new one."
    return None


def lean(low: str) -> str | None:
    """The first sentence of a choice when what they said of themselves points one way, and only one."""
    if made := _mend(low):
        return made
    if not (re.search(r"\bor\b", low)):
        return None
    #: The side must be a word of the ask, or the other of rent and buy, lease and buy.
    named = {side: reason for fact, side, reason in _LEANS if re.search(fact, low) and re.search(rf"\b{side}(?:ing)?\b", low)}
    if len(named) != 1:
        return None
    side, reason = next(iter(named.items()))
    lead = {"rent": "Rent", "buy": "Buy", "drive": "Drive", "train": "Take the train", "induction": "Go for induction", "gas": "Go for gas", "android": "Get an Android", "cat": "A cat", "windows": "Windows", "slow cooker": "Get the slow cooker"}.get(side, f"Get a {side}")
    return f"**{lead}.** I say that because {reason}."


def answer(request: Request) -> str | None:
    """Advice, a comparison or a choice; None when it is something else. Text that was pasted to be changed is `composer_reword`'s."""
    if request.given:
        return None
    if made := _torn(request):
        return made
    if made := _weighed(request) if request.act in ("compare", "", "what") else None:
        return made
    if (pair := sides(request)) and (made := compared(*pair)):
        return made
    if made := _both_named(request.low) or opinion(request) or between(request):
        return made
    if request.act == "compare" and request.opener == "should i" and not _NOT_ADVICE.search(request.low):
        return _how_to(request) or _decide(request, request.object.strip(" ?.!"))
    return _how_to(request) if request.act in ("advise", "what", "teach", "write", "") else None
