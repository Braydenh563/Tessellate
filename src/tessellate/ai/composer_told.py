"""What a person tells around a request (L-chat-8402): the ask found inside a story, and the story as sentences for the piece.

"complaint email to the gym, they charged me twice" had its second half dropped and [the problem] left blank; "need a toast
for my mates 30th, ..." was thanked as a journal entry. `recast` says such a message as one request, `told` gives its facts.
"""

from __future__ import annotations

import re

from tessellate.ai.composer_verb_forms import base_of
from tessellate.ai.proofread import _APOSTROPHE_RE, _APOSTROPHES
from tessellate.core.calendar_words import WEEKDAY_ALT_LOWER

_PIECE = r"(?:listing|ad|advert|text|message|e-?mail|letter|note|reply|speech|toast|caption|post|card|review|invite|invitation|bio|poem|story|apology|complaint)"
_PLEASE = r"(?:please |pls |can you |could you |so |and |now |just )*"
#: "im selling a kids bike, 16 inch, red, £30. write me the listing"
_ASK_LAST = re.compile(rf"^(?P<story>.{{12,}}?)[\s,.;?!-]+{_PLEASE}(?:write|draft|make|do|give|create) (?:me |us )?(?:the|a|an|my|some) (?P<piece>(?:\w+ )?{_PIECE})(?: for (?:it|this|that|me|them|him|her))?$", re.I)
#: "how many days in a row did I write a note": a question about the writing, and no ask to write.
_DID_I = re.compile(r"\b(?:did|do|have|had|can|could|should|would|will|to) (?:i|we|you)?$", re.I)
#: "how do i say sorry to a friend i forgot to ring. draft it"
_SAY_IT = re.compile(rf"^(?:how (?:do|can|should|would) i|help me|i (?:need|want) to|what do i say to) (?P<what>(?:say|tell|ask|apologi[sz]e|thank|word|break)\b.{{6,}}?)[\s,.;?!-]+{_PLEASE}(?:draft|write|word|type) (?:it|this|that|something|one)(?: (?:out|up))?(?: for me)?$", re.I)
#: "something to write in a sympathy card, my colleague lost his dad"
_IN_A = re.compile(rf"^(?:i need |need |give me |looking for )?(?:something|what|words|a few words|a line)(?: nice| short| kind| sweet)?(?: (?:do|can|should|shall|could|would) i)?(?: to)? (?:write|put|say) (?:in|on) (?:a|an|the|my|her|his|their) (?P<piece>(?:[\w-]+ ){{0,3}}?(?:card|{_PIECE[3:-1]}))\b(?P<rest>.*)$", re.I)
_NEED_A = re.compile(rf"^(?:(?:i |we )?(?:need|want|require|could do with|am after|'?m after)|after|looking for|got to (?:write|do)|have to (?:write|do|give)|gotta (?:write|do)) (?P<piece>(?:a|an|some) (?:[\w-]+ ){{0,3}}?{_PIECE})\b(?P<rest> .+)$", re.I)
#: "what do i get a dad who says he doesnt want anything": a present wanted, and "name ideas for a tabby kitten": the verb left out.
_KIN = r"(?:mum|mom|dad|sister|brother|friend|mate|boss|teacher|colleague|husband|wife|partner|girlfriend|boyfriend|nan|gran\w*|grandad|uncle|aunt\w*|son|daughter|nephew|niece|neighbour|man|woman|someone|somebody|teenager|person)"
_FOR_WHOM = re.compile(rf"^what (?:should|can|could|do|to|would) (?:i |we |you )?(?:get|buy|give) (?P<who>(?:(?:my|a|an|our) )?(?:[\w-]+ ){{0,2}}?{_KIN})\b(?P<rest>(?:,| who\b| that\b| with\b).*)$", re.I)
_IDEAS_FIRST = re.compile(r"^(?:some )?(?:\w+ )?names? (?:ideas? )?for (?:a|an|my|our|the) ", re.I)
_LAST_LINE_IDEAS = re.compile(r"^(?P<when>.{8,}?)[\s,.;:-]+(?:any |some |give me |need )?ideas?\b(?: (?:for (?:things|stuff|what) to do|to do))?(?P<how>(?: that| with| which| for| under| without)\b.*)?$", re.I)
#: "a 5 and an 8 year old", "my 6 year old": the people the ideas are for.
_AGES = re.compile(r"\b(?:(?:a|an|my|our|two|three) )?(?:[2-9]|1[0-2])(?:(?:,| and|, and) (?:a |an )?(?:[2-9]|1[0-2]))* ?(?:-| )?(?:year|yr)s?(?:-| )olds?\b", re.I)
_WET = re.compile(rf"\b(?:rainy|wet|grey|miserable|stormy) (?:{WEEKDAY_ALT_LOWER}|weekend|afternoon|morning|day)s?\b", re.I)
_SELLING = re.compile(r"^(?:i'?m |i am |we'?re |were )?(?:selling|getting rid of|giving away) ", re.I)


def spelled(text: str) -> str:
    """Contractions typed bare get their apostrophe: they are written into something that is sent."""
    out = _APOSTROPHE_RE.sub(lambda m: _APOSTROPHES[m[1].lower()], text)
    out = re.sub(r"\b(while|when|if|because|cos|since|that) were (?=away|out|off|on|in|at|going|not|having|moving|all|both|busy)", r"\1 we're ", out, flags=re.I)
    out = re.sub(r"\b(it|he|she)s (?=(?:been|a|an|the|not|so|very|really|always|just|still|too|for|going|brilliant|great)\b)", r"\1's ", out, flags=re.I)
    return re.sub(r"(?<= )([a-z]{4,})s (?=(?:moved|been moved|been cancelled|cancelled|off|on|starting|now) (?:to|at|this|next|on|for|until)\b)", r"\1's ", out)


def _ideas(said: str) -> str:
    """Ideas asked for with the day they are for told first, or last."""
    if (found := _LAST_LINE_IDEAS.match(said)) and not re.match(r"(?:what|which|how|who|where|when|why|do|does|did|is|are|any|have|has|show|find|list|give|write|make|i (?:have|had|wrote)|my notes?)\b", said, re.I):
        when = _WET.sub("rainy day", _AGES.sub("kids", re.sub(r"^(?:a|an|the) ", "", found["when"], flags=re.I)))
        return f"ideas for a {when}{found['how'] or ''}"
    return f"give me {said}" if _IDEAS_FIRST.match(said) else ""


def recast(question: str) -> str:
    """`question` as one request that opens with what is asked for; as it stands when it is not told that way."""
    said = " ".join(str(question or "").replace("’", "'").split()).strip(" .!?")
    if ":" in said or len(said) > 600:
        return question
    if found := _SAY_IT.match(said):
        what = re.sub(r"^say ", "saying ", found["what"], flags=re.I)
        what = re.sub(r"^(tell|ask|thank|apologi[sz]e|word|break)\b", lambda m: "to " + m[1].lower(), what, flags=re.I)
        return f"write a message {what}"
    if (found := _ASK_LAST.match(said)) and not _DID_I.search(found["story"]):
        story = re.sub(r"^(?:a|an|my|our|the) ", "", _SELLING.sub("", found["story"]), flags=re.I) if _SELLING.match(said) else found["story"]
        return f"write a {found['piece']}{' for a ' + story if _SELLING.match(said) else ', ' + story}"
    if found := _IN_A.match(said):
        return f"write a {found['piece']}{'' if found['piece'].lower().endswith(('message', 'letter', 'note')) else ' message'}{found['rest']}"
    if found := _NEED_A.match(said):
        return f"write {found['piece']}{found['rest']}"
    if found := _FOR_WHOM.match(said):
        return f"give me gift ideas for {found['who']}{found['rest']}"
    return _ideas(said) or question


#: How it should come across, how long it should be, or what is not to be said: for the writer, never written into the piece.
_FOR_THE_WRITER = re.compile(
    r"^(?:(?:and |but )?(?:please )?(?:keep|make|dont|don't|do not|try|nothing|not|no more than|under|less than|about|max|friendly|polite|formal|informal|casual|funny|short|brief|warm|kind|gentle|firm|simple|nice|professional|something)\b(?! (?:forget|be late|bring|come|leave|worry|park|let)\b)"
    r"|(?:and |but )?(?:i|we) (?:don't|dont|do not|can't|cant) (?:want|need|know (?:what|how)|think)\b|(?:it's|its|this is|thats|that's) (?:for|just|only)\b)", re.I)
_CLAUSE = re.compile(r"\s*[.;]\s+|\s*,\s*(?:and |but |also |plus )?|\s+-\s+", re.I)
#: A clause states something when a subject meets a verb in it, or it tells the reader to do something.
_STATES = re.compile(r"^(?:and |but )?(?:i|we|they|he|she|it|you|there|nobody|no one|someone|everyone|the|my|our|your|her|his|their|that|this|these|those|\w+)(?:'\w+)? .*?\b(?:\w+(?:ed|es|s|en)|am|is|are|was|were|has|have|had|can|can't|could|will|won't|would|should|must|do|don't|did|didn't|got|went|lost|broke|left|took|said|came|kept|keep|made|paid|need|want|know|get|go)\b", re.I)
_CONTRACTED = re.compile(r"^(?:i|we|they|he|she|it|you|there|that)'(?:m|ve|re|s|ll|d)\b", re.I)


#: A clause that opens on who did it states something, whatever its verb: "she once drove a van into a pond".
_WHO_DID = re.compile(r"^(?:and |but )?(?:i|we|they|he|she) (?!(?:who|and|or)\b)[a-z']+", re.I)
_KNOWN = re.compile(r"^(?:been )?(?:known|met) (?=(?:him|her|them)\b)", re.I)
_LIKE_THIS = re.compile(r"^(?:(?:a |an )?(?:really |so |always |absolutely |total |proper |very |such )*(?:terrible|awful|brilliant|great|good|bad|useless|hopeless|obsessed|mad|crazy|never|always|legend|rubbish|amazing|kind|generous|funny|loyal))\b", re.I)


def _whole(clause: str, text: str) -> str:
    """A clause with the subject it left out: "known him since school", "terrible at football"."""
    who = re.search(r"\b(?:he|him|his|she|her)\b", text, re.I)
    if _KNOWN.match(clause):
        return "I've " + clause[:1].lower() + clause[1:]
    if who and _LIKE_THIS.match(clause):
        return f"{'He' if who[0].lower().startswith('h') and who[0].lower() != 'her' else 'She'}{' ' if re.match(r'(?:never|always)', clause, re.I) else chr(39) + 's '}{clause}"
    return clause


def told(text: str) -> list[str]:
    """The facts told after the ask, one clause each and in the order told; [] when nothing more than the ask was said."""
    head, *rest = _CLAUSE.split(spelled(text))
    del head
    kept = [_whole(clause.strip(" .!?"), text) for clause in rest if clause and not _FOR_THE_WRITER.match(clause.strip())]
    return [c for c in kept if _CONTRACTED.match(c) or _WHO_DID.match(c) or _STATES.match(c)]


def as_sentences(clauses: list[str]) -> str:
    """The clauses as sentences, the first letter of each raised: two short ones are joined by "and" or their own "but"."""
    out: list[str] = []
    for clause in clauses:
        clause = re.sub(r"^(?:and|but) ", "", clause, flags=re.I)
        out.append(clause[:1].upper() + clause[1:] + ".")
    return " ".join(out)


#: How a verb about them is said to them: "she loves" is "you love".
_SAID_TO = {"was": "were", "has": "have", "is": "are", "does": "do", "hasn't": "haven't", "isn't": "aren't", "wasn't": "weren't", "doesn't": "don't"}


def to_them(text: str) -> str:
    """Words about a firm or a person turned to speak to them: "they charged me" is "you charged me", "she loves tea" is "you love tea"."""

    def verb(found: re.Match) -> str:
        word = found[2]
        plain = _SAID_TO.get(word.lower()) or (base_of(word) if word.lower().endswith("s") and not word.lower().endswith("ss") else "") or word
        return f"you {found[1] or ''}{plain}"

    text = re.sub(r"\b(they|he|she)'(ve|re|s|ll|d)\b", lambda m: "you've" if m[2] == "ve" or m[2] == "s" and re.match(r" (?:been|got|had|done)\b", text[m.end():]) else "you're" if m[2] in ("re", "s") else f"you'{m[2]}", text, flags=re.I)
    text = re.sub(r"\b(?:they|he|she) ((?:always|never|really|still|just|also|once) )?([a-z']+)", verb, text, flags=re.I)
    text = re.sub(r"\b(?:their|his)\b", "your", text, flags=re.I)
    return re.sub(r"\b(?:they|them|him)\b", "you", text, flags=re.I)


def about_them(text: str) -> str:
    """What was told of the one it is for, said to them; "" when it is of somebody else."""
    facts = [f for f in told(text) if re.match(r"(?:he|she|they)\b", f, re.I)]
    return to_them(". ".join(facts)) if facts else ""
