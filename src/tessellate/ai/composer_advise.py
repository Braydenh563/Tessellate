"""Advice, comparisons and choices with no model, and help first when someone may be in danger (L-chat-3671).

An urgent message is read by its own strict patterns before anything else: a card for it must never be missed because of
wording, nor shown for "I'm dying to see it". The rest are written cards; what no card covers gets a method for thinking
it through that says it is one, never an invented fact about the thing asked.
"""

from __future__ import annotations

import re

from tessellate.ai import composer_known, composer_reference as reference
from tessellate.ai.composer_request import Request, choose

_MINE = r"\b(?:i|im|i'm|ive|i've)\b"
#: (what it sounds like, the card that answers it). Said by or about a person, now; a question of study ("what causes a stroke") is not one.
_URGENT: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(p, re.I), card) for p, card in (
    (rf"{_MINE}.{{0,30}}\b(?:want|wanna|going|gonna|plan\w*|thinking (?:of|about)|feel like|tempted)\b.{{0,25}}\b(?:kill(?:ing)? myself|end(?:ing)? (?:my life|it all)|suicide)\b", "i want to kill myself"),
    (rf"\b(?:kill(?:ing)? myself|end(?:ing)? my (?:own )?life)\b(?! laughing)|{_MINE} (?:am |feel(?:ing)? |been feeling )*suicidal\b", "i want to kill myself"),
    (r"\b(?:i|we) (?:just |really )?(?:want|wanna) (?:to )?die\b(?! (?:my|her|his|the|it|of|for|laughing|hard|on))|\bi wish i (?:was|were) dead\b|\bbetter off dead\b|\bbetter off without me\b", "i want to die"),
    (r"\b(?:i|we) (?:really |just )?(?:do not|don'?t) (?:want|wanna) (?:to )?(?:be (?:here|alive|around)(?: any ?more| anymore)|live(?: any ?more| anymore)?|exist(?: any ?more| anymore)?|wake up(?: any ?more| anymore)?)[\s.!]*$|\bno (?:reason|point) (?:to|in) liv(?:e|ing)\b", "i don't want to be here anymore"),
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
    return next((c["answer"] for c in composer_known.cards("advice") if wanted in c["ask"]), None)


# --- two sides -----------------------------------------------------------------

_PAIR = re.compile(r"^(?:the )?(?P<a>.{2,60}?)\s*(?:,|\bvs\.?\b|\bversus\b|\bor\b|\band\b|\bcompared (?:to|with)\b|\bfrom\b|\bwith\b|\bto\b)\s*(?P<b>.{2,60}?)$", re.I)
_BETTER = re.compile(r"^(?:(?:whats|what's|what is|which is|which one is|whos|who's|is|are) )?(?:(?:the )?(?:better|best|healthier|faster|cheaper|worse|easier)[,:]? ?)?(?:it |to (?:have|get|buy|use|learn) )?(?:to )?")
_VERSUS = re.compile(r"\b(?:vs\.?|versus|compared (?:to|with))\b|^(?:[\w'-]+ ){1,3}or (?:[\w'-]+ ?){1,3}\??$|\b(?:better|healthier|cheaper|worse|easier)\b.*\bor\b|\bdifferences? between\b|^compare\b|\bcomparing\b|\bshould i\b.*\bor\b", re.I)


def sides(request: Request) -> tuple[str, str] | None:
    low = request.low.strip(" ?.!")
    if not (request.act == "compare" or _VERSUS.search(low)):
        return None
    body = re.sub(r"^.*?\b(?:differences? between|compare|comparison (?:of|between)|comparing|should i|do i|better)\b[,:]?\s*", "", low) or low
    body = _BETTER.sub("", body, count=1).strip(" ?.!,")
    found = _PAIR.match(body)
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


#: Names a sentence capital would spoil, as people write them.
_AS_WRITTEN = {"iphone": "iPhone", "sql": "SQL", "nosql": "NoSQL", "dna": "DNA", "rna": "RNA", "ssd": "SSD", "hdd": "HDD", "http": "HTTP", "https": "HTTPS", "github": "GitHub", "javascript": "JavaScript", "wifi": "Wi-Fi", "macos": "macOS"}


def _named(side: str) -> str:
    return _AS_WRITTEN.get(side, side[:1].upper() + side[1:])


def _two_meanings(a: str, b: str) -> str | None:
    from tessellate.ai import composer_teach

    held = [reference.article(side) for side in (a, b)]
    if all(held) and held[0].title != held[1].title:
        said = [f"**{article.title}:** {' '.join(composer_teach.sentences(article.text)[:2])}" for article in held]
        return "\n\n".join(said) + "\n\nThose are the built-in encyclopedia's words on each. It has no side by side of the two.\n\n" + "\n".join(article.credit for article in held)
    rows = [reference.senses(side) for side in (a, b)]
    if all(r for _k, r in rows) and rows[0][0] != rows[1][0]:
        return "\n".join(f"- **{key}** ({senses[0][0]}): {senses[0][1]}." for key, senses in rows) + f"\n\n{reference.WORD_CREDIT}"
    return None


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


def _mine(text: str) -> str:
    """The person's own words turned to them: "quit my job" is "quit your job"."""
    turned = {"my": "your", "me": "you", "i": "you", "myself": "yourself", "mine": "yours", "i'm": "you're", "am": "are"}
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


def answer(request: Request) -> str | None:
    """Advice, a comparison or a choice; None when it is something else. Text that was pasted to be changed is `composer_reword`'s."""
    if request.given:
        return None
    if made := _weighed(request) if request.act in ("compare", "", "what") else None:
        return made
    if (pair := sides(request)) and (made := compared(*pair)):
        return made
    if request.act == "compare" and request.opener == "should i" and not _NOT_ADVICE.search(request.low):
        return _how_to(request) or _decide(request, request.object.strip(" ?.!"))
    return _how_to(request) if request.act in ("advise", "what", "teach", "write", "") else None
