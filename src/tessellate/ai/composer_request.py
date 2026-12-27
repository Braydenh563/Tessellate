"""What a request asks for, read once: its act, its object, the form wanted and any text it brings (L-chat-8402).

The composer read a message as a question about the notes unless one of its own readers knew the exact sentence, so
"teach me the quadratic equation", "write an email to my landlord" and "solve x^2-5x+6=0" all fell to the note search.
Here the wrapping comes off ("can you pls", "i want you to", "hey"), a slipped letter in the asking word is mended
("explian"), and what is left is an act and its object. The answerers (`composer_maths`, `composer_teach`,
`composer_draft`, `composer_reword`, `composer_advise`) each take a `Request` and return the answer in Markdown or None.
"""

from __future__ import annotations

import difflib
import functools
import re
from dataclasses import dataclass

#: act -> the words that open it. One opener belongs to one act; the longest match wins.
OPENERS: dict[str, tuple[str, ...]] = {
    "teach": ("teach me about", "teach me how to", "teach me", "explain to me", "explain", "tell me about", "help me understand", "i dont understand", "i don't understand",
              "i dont get", "i don't get", "describe", "give me an overview of", "overview of", "introduction to", "intro to", "lesson on", "basics of", "whats up with",
              "how does", "how do", "how is", "how are", "how did", "why is", "why are", "why do", "why does", "why did", "why was", "why were", "what causes", "what caused", "what happens when", "what happens if"),
    "define": ("define", "definition of", "meaning of", "what does", "what do you call", "whats the meaning of", "what's the meaning of", "what is the meaning of", "whats the definition of",
               "synonym for", "synonyms for", "synonyms of", "synonym of", "another word for", "other words for", "opposite of", "antonym of", "antonym for", "whats the opposite of", "what is the opposite of", "what's the opposite of",
               "how do you spell", "how do i spell", "how to spell", "spell"),
    "what": ("what is", "what are", "what was", "what were", "what's", "whats", "wats", "wat is", "who is", "who was", "who are", "who were", "who's", "whos", "who", "when did", "when was", "when were", "when is",
             "where is", "where are", "where was", "which", "how many", "how much", "how far", "how big", "how long", "how old", "how tall", "how high", "how deep", "how fast", "how heavy", "population of", "capital of", "what", "when", "where"),
    "solve": ("solve", "work out", "calculate", "compute", "evaluate", "simplify", "factorise", "factorize", "factor", "expand", "differentiate", "derivative of", "integrate", "integral of", "find", "convert", "show me the steps to solve", "show me how to solve", "show the steps for"),
    "write": ("email my", "email the", "email our", "email him", "email her", "email them", "text my", "text him", "text her", "text them", "message my", "message him", "message her", "message them", "send an email", "send a message", "send a text", "write up", "write", "draft up", "draft", "draw up", "put together", "compose", "create", "make me", "make", "give me", "generate", "come up with", "suggest", "plan", "design", "i need", "brainstorm", "outline"),
    "rewrite": ("rewrite", "reword", "rephrase", "paraphrase", "summarise", "summarize", "shorten", "sum up", "tldr", "tl;dr", "proofread", "correct", "fix the grammar", "fix the spelling", "fix this", "whats wrong with this", "what's wrong with this", "what is wrong with this", "fix", "make this", "make it", "turn this into",
                "turn this", "translate", "put these", "put this", "sort these", "sort", "alphabetise", "alphabetize", "explain this", "edit this", "improve this", "improve", "simplify this", "expand on this", "is this sentence correct", "is this correct", "how do you say", "how do i say", "how to say"),
    "compare": ("compare", "difference between", "differences between", "whats the difference between", "what's the difference between", "what is the difference between", "what are the differences between",
                "pros and cons of", "advantages and disadvantages of", "whats better", "what's better", "what is better", "which is better", "should i"),
    "advise": ("how can i", "how do i", "how should i", "how to", "how do you", "how do u", "how can you", "what should i", "what can i do about", "any tips on", "any tips for", "tips for", "tips on", "advice on", "advice for", "help me", "i need help with", "whats the best way to", "what's the best way to", "what is the best way to", "best way to"),
}
_ACT_OF = {words: act for act, group in OPENERS.items() for words in group}
_OPENER_WORDS = frozenset(w for words in _ACT_OF for w in words.split())

_WRAP = re.compile(
    r"^(?:(?:hey|hi|hello|yo|ok|okay|so|um+|well|now|also|and|then|atlas|please|pls|plz|just|quick question|question)\b[\s,:!.-]*"
    r"|(?:can|could|would|will) (?:you|u|ya) (?:please |pls |plz |just |maybe |kindly |possibly )*(?=\w)"
    r"|(?:i want|i'd like|id like|i would like|i need|i want u|i need u) (?:you |u )?to (?=\w)"
    r"|(?:do you |do u |i )?(?:wanna|want to|would like to) (?:hear|see|know) (?=(?:a|an|some|how|what|why)\b)|(?:do you know|do u know|can i ask|i was wondering|i wonder|tell me|let me know|show me)(?=\s+(?:what|who|when|where|which|why|how)\b)\s+)", re.I)
_TAIL = re.compile(r"(?:[\s,]+(?:please|pls|plz|thanks|thank you|thx|for me|asap)|,\s*atlas|(?:(?<=thanks)|(?<=please)) atlas)+[\s.!?]*$", re.I)
_LEVEL = re.compile(r"[\s,]*\b(?:(?:to me )?(?:like|as if) (?:i'?m|i am|im) (?:a |an )?(?:\d+|five|ten|kid|child|beginner|dummy)(?: years? old| yo)?|(?:to|(?<=explained )for) (?:a |an |my )?(?:\d+|five|six|seven|eight|nine|ten|twelve)[ -]years?[ -]old(?: (?:kid|child|boy|girl))?|to (?:a |my |an? absolute )?(?:kids?|child(?:ren)?|beginners?|toddler|grandma|dummy)|in simple (?:terms|words)|simply|in plain english|for (?:dummies|beginners|kids)|eli5)\b", re.I)
_BRIEF = re.compile(r"[\s,]*\b(?:in (?:one|a|1|2|two|three|3) (?:sentences?|lines?|words?)|briefly|quickly|in short|short version)\b", re.I)
_SHAPE = re.compile(r"\b(?:as|in|into|with) (?:a |an )?(?P<form>table|bullet points|bullets|list|numbered list|steps|paragraph)\b", re.I)


#: "what year did the Titanic sink" asks when.
_YEAR = re.compile(r"^(?:in )?(?:what|which) (?:year|date|day) (?=(?:did|was|were)\b)", re.I)


#: "how do u say", "can u": the letter for the word, never the letter of a sum.
_YOU = re.compile(r"\b((?:how|what|where|when|why) (?:do|would|can|could|should|did) |^(?:do|can|are|if|would|could|did|will) )u(?= [a-z]{2,})", re.I)


@dataclass(frozen=True)
class Request:
    """One request. `text`: the words with the wrapping off, the case kept; `low`: the same in lower case; `object`: what
    follows the act; `given`: text the person pasted to be worked on (after a colon, in quotes, or on the lines below)."""

    raw: str
    text: str
    low: str
    act: str
    opener: str
    object: str
    given: str = ""
    form: str = ""
    simple: bool = False
    brief: bool = False
    seed: str = ""


@functools.lru_cache(maxsize=512)
def _mended(word: str) -> str:
    """The asking word a slip was meant to be: "explian" is "explain", "waht" is "what". A real word is left alone."""
    if len(word) < 4 or word in _OPENER_WORDS or not word.isalpha():
        return word
    from tessellate.ai.variants import is_english

    if is_english(word):
        return word
    return next(iter(difflib.get_close_matches(word, [w for w in _OPENER_WORDS if len(w) > 3], 1, 0.8)), word)


def unwrapped(question: str) -> str:
    """The request without its greeting, its "can you please" and its thanks."""
    #: A long run of blanks is one: the wrapping patterns below try every start inside it (10 s on a paste of 20,000).
    text = re.sub(r"([ \t])[ \t]{7,}", r"\1", str(question or "").replace("’", "'").strip())
    while (cut := _WRAP.sub("", text, count=1)) != text and cut.strip():
        text = cut.strip()
    cut = _TAIL.sub("", text).strip()
    return cut if cut and cut.lower() not in _ACT_OF else text


#: 'me and him has went' in single quotes: never the apostrophe of a word, so both marks stand at a word's edge.
_IN_SINGLES = re.compile(r"(?<!\w)'(?=[^\s'])([^\n]{10,}?)'(?!\w)")


def _unquoted(text: str) -> str:
    return text[1:-1].strip() if len(text) > 2 and text[0] == text[-1] == "'" else text.strip('"“”')


def _given(text: str) -> tuple[str, str]:
    """(the asking part, the text it brought). A clock time's colon and a web address are no such colon."""
    lines = text.split("\n", 1)
    if len(lines) == 2 and len(lines[1].strip()) > 2:
        return lines[0].strip().rstrip(":"), lines[1].strip()
    found = re.search(r":(?=\s)\s*(?=\S)|:(?=[A-Za-z\"“'])(?!//)", text)
    if found and found.start() < 160 and re.search(r"[A-Za-z]", text[:found.start()]):
        return text[:found.start()].strip(), _unquoted(text[found.end():].strip())
    quoted = re.search(r"[\"“]([^\"”]{3,})[\"”]", text)
    quoted = quoted or _IN_SINGLES.search(text)
    if quoted:
        return (text[:quoted.start()] + text[quoted.end():]).rstrip(" ,-").strip(), quoted[1].strip()
    return text, ""


def read(question: str, seed: str = "") -> Request:
    text = unwrapped(question)
    head, given = _given(text)
    head = _YOU.sub(r"\1you", head)
    if given and (whole := _given(str(question).replace("’", "'").strip())[1]).startswith(given):
        given = whole  # the thanks and the "asap" of the text itself are not the asker's
    words = _YEAR.sub("when ", head).split()
    mended = [_mended(w.lower()) if i < 3 else w for i, w in enumerate(words)]
    head = " ".join(w if w.lower() == m else m for w, m in zip(words, mended))
    simple, brief, form = bool(_LEVEL.search(head)), bool(_BRIEF.search(head)), _SHAPE.search(head)
    bare = _BRIEF.sub("", _LEVEL.sub("", head)).strip(" ,.!?") or head
    low = " ".join(bare.lower().split())
    opener = next((o for o in sorted(_ACT_OF, key=len, reverse=True) if low == o or low.startswith(o + " ")), "")
    return Request(raw=question, text=bare, low=low, act=_ACT_OF.get(opener, ""), opener=opener, object=" ".join(bare.split())[len(opener):].strip(), given=given,
                   form=(form["form"].lower() if form else ""), simple=simple, brief=brief, seed=seed)


#: Typed short: the whole words, for a second reading only, so a sum's letter or a pasted text is never touched.
_SHORT = {"whats": "what is", "wats": "what is", "what's": "what is", "whens": "when is", "when's": "when is", "hows": "how is", "how's": "how is", "wheres": "where is", "where's": "where is", "whos": "who is", "who's": "who is", "whys": "why is", "why's": "why is",
          "n": "and", "w": "with", "w/": "with", "u": "you", "ur": "your", "r": "are", "diff": "difference", "cuz": "because", "bc": "because", "abt": "about", "btwn": "between", "wont": "won't", "cant": "can't", "dont": "don't", "doesnt": "doesn't", "isnt": "isn't", "arent": "aren't",
          "didnt": "didn't", "hasnt": "hasn't", "havent": "haven't", "thats": "that's", "im": "i'm", "ive": "i've", "vs.": "vs", "pic": "photo", "insta": "instagram"}
#: Said around a question by people, not about its subject.
_PADDING = re.compile(r"\b(?:do (?:you|u) (?:think|reckon)|in your opinion|really|actually|again|lately|basically|honestly|literally|properly|at all|as far as (?:you|u) (?:know|are aware)|for some reason|kind of|sort of|kinda|sorta|quite|absolutely|just|even|always|ever|right|correctly|these days|at the moment|right now)\b ?(?!\d)", re.I)
#: What follows the question and only says why it was asked, or how much of an answer is wanted.
_AFTER = re.compile(
    r"[\s,.;?!-]+(?:(?:because |since |but |and |as |cos )?(?:i|we) (?:keep|always|never|don'?t|can'?t|cannot|think|just|get|got|need|want|have|had|am|was|might|forgot|tried|heard|read|saw)\b[^?]*"
    r"|(?:and |also |plus )?(?:please )?(?:give|show|list|include|with|using|plus) (?:me )?(?:an? |some |a few |the )?(?:examples?|answers?|steps|reasons|details|working)(?: (?:of|for) (?:each|both|it|them))?"
    r"|(?:and |or )?(?:is|are) (?:it|they|that) (?:worth it|any good|good|ok|okay|safe|true|normal|better|bad)|(?:and |but )?(?:i )?(?:don'?t|dont) know why|and why(?: not)?|again|or not|or what|(?:that (?:is|'s|sounds)|thats|that's) (?:(?:a )?(?:bit|little) |slightly )?(?:(?:more|less|not (?:so|too|as)) )?\w+|or is (?:it|that) (?:a )?(?:myth|not|wrong)|if (?:possible|that helps|so)|what (?:is|does) that(?: even)?(?: mean)?|help(?: me)?"
    r"|how (?:can|do|would) (?:you|i) tell(?: them apart| which is which)?|(?:so )?what am i doing wrong|any (?:tips|ideas|advice|suggestions)|(?:so )?(?:how do i|how can i|help me) stop|pros (?:and|&|n) cons|roughly|(?:so )?which (?:one )?(?:is|would be) (?:better|best|cheaper|faster|healthier)\b.*"
    r"|(?:it'?s|its|this is) for (?:my|a|our) [\w' ]{2,30}|(?:then|and|and then) (?:use|put) it in a sentence|with an example|(?:so )?what (?:can|should|do|could) i do(?: about (?:it|this|that))?)[\s?!.]*$", re.I)
_BEFORE = re.compile(r"^(?:(?:roughly|i can'?t decide (?:whether to|between|if i should)|i'?m torn between|torn between|walk me through|talk me through|help me (?:to )?(?:understand|learn|with)|i (?:keep forgetting|can'?t remember|never know|don'?t (?:know|understand|get)|need to know|want to know|have to know)|remind me|any idea|what about|got a question about|question about|(?:please )?recommend me|recommend)\b[ ,:]*|(?:my (?:teacher|mum|mom|dad|friend|boss|partner|wife|husband|kid|son|daughter) (?:says|said|thinks|wants to know|asked)(?: that| me)? ))", re.I)
#: "python how do i reverse a string": the subject first, then the question about it.
_SUBJECT_FIRST = re.compile(r"^(?P<on>(?:in |on |for )?(?:python|javascript|js|sql|bash|excel|google sheets|css|html|git|word|iphone|android|mac|windows|spanish|french|german))[\s,:-]+(?P<ask>(?:how|what|why|when|where|which) .+)$", re.I)
_TROUBLE = re.compile(r"^(?:the |a |an |there'?s a |there is a |our )?(?P<what>[a-z][a-z' -]{2,60}?)[\s,]*\b(?P<state>is|are|keeps?|won'?t|makes?|has|can'?t|doesn'?t|isn'?t|aren'?t|stopped|smells?|looks?|feels?|takes?)\b (?P<how>[^?]{3,80}?)(?:[\s,.;:!-]+(?:and |so |but )?(?:how (?:do|can|should) i (?:fix|stop|solve|sort) (?:it|this|that|them)|what (?:do|should|can) i do|any ideas?|help))?[\s?!.]*$", re.I)


def _spelled(text: str) -> str:
    return " ".join(_SHORT.get(w.lower(), w) for w in text.split())


#: "resignation letter, two weeks notice": the thing to write, named without the asking.
_A_FORM = re.compile(r"^(?:a |an |some |short |quick |funny |formal |polite |nice |little |two[- ]minute )*(?:(?:insta(?:gram)?|resignation|cover|thank you|birthday|wedding|complaint|apology|sympathy|farewell|leaving|out of office|sick|love) )*"
                     r"(?:letter|email|text|message|note|caption|captions|toast|speech|introduction|intro|conclusion|thesis|paragraph|agenda|outline|poem|haiku|limerick|story|bio|card|invite|invitation|eulogy|tweet|post|reply|essay|joke|slogan|song|rap|sonnet|script|scene|review)\b(?! (?:about )?(?:is|was|are|were|on my|in my|i (?:wrote|made|saved)))", re.I)
_ASKS_OR_TELLS = re.compile(r"^(?:what|who|when|where|why|how|which|is|are|do|does|did|can|could|should|would|will|write|make|draft|tell|remind|note|save|add|create|give|show|find|open|another|other|hi\w*|hey|hello|yo|good|i|i'?m|we|my name|this|that|it|there|you)\b|\b(?:iphone or|or android)\b", re.I)


def _what_is_wrong(found: re.Match) -> list[str]:
    """"tap in my kitchen is dripping": why it does it, and how it is put right."""
    thing, state, how = re.sub(r"^(?:my|our|the) ", "", found["what"], flags=re.I).strip(), found["state"], found["how"].strip(" ,.")
    return [f"why {state} my {thing} {how}" if state in ("is", "are") else f"why does my {thing} {state.rstrip('s')} {how}", f"how to fix {thing} {how}"]


#: "ram vs storage whats the difference", and the ask that comes last: "3 exams in 10 days, make me a revision plan".
_TWO_THINGS = re.compile(r"^(?P<a>[\w .'-]{2,30}?) (?:vs\.?|versus|and|or) (?P<b>[\w .'-]{2,30}?),? (?:what(?:'s| is|s)? )?(?:the )?difference$", re.I)
_THEN_MAKE = re.compile(r"^(?P<of>.{8,}?)[,.]? (?:can you |could you |please )?(?P<ask>(?:make|write|give|draft|create|build|plan) (?:me )?(?:a|an|some) [\w ]{3,30})$", re.I)

#: "I have 3 exams in 10 days, how should I split revision", "4 exams next week, how do I divide my time": the timetable that says it.
_HOW_TO_SHARE = re.compile(r"\bhow (?:do|should|can|would) (?:i|we) (?:best )?(?:split|divide|share|spread|space|plan|organi[sz]e|schedule|balance|fit)\b", re.I)
_TO_REVISE_FOR = re.compile(r"\b(?:revis\w+|exams?|finals)\b", re.I)
_BY_WHEN = re.compile(r"\b(?:\w+|\d+) (?:days?|weeks?)\b|\bnext week\b", re.I)


def plainer(question: str) -> list[str]:
    """Other ways to say one question with the talk around it taken off, the least changed first: "whats the diff between
    mitosis n meiosis i keep mixing them" is "what is the difference between mitosis and meiosis". For a second reading, when
    the words as typed find nothing."""
    request = read(question)
    if request.given or len(request.text) > 240:
        return []
    if _HOW_TO_SHARE.search(text := request.low) and _TO_REVISE_FOR.search(text) and _BY_WHEN.search(text):
        return [f"make a study timetable for {_HOW_TO_SHARE.sub('for', text)}"]
    said = [_spelled(unwrapped(question))]
    for change in (lambda t: _BEFORE.sub("", t), lambda t: " ".join(_PADDING.sub("", t).split()), lambda t: _AFTER.sub("", t), lambda t: _AFTER.sub("", t),
                   lambda t: re.sub(r"^(.{12,}?\?) .+$", r"\1", t), lambda t: re.sub(r"^((?:what|who|when|where|why|how|which|is|are|do|does|did|can)\b.{8,}?),? (?:and|but) (?:why|how|what|when|where|who|is|are|does|did|do|can|should|lakes?|not)\b.*$", r"\1", t, flags=re.I)):
        made = change(said[-1]).strip(" ,.;")
        if len(made.split()) > 1 and made != said[-1]:
            said.append(made)
    last = said[-1]
    for longer in (*said, last):
        said += _asked_at_length(longer)
    said += _turned(said[-1] if said[-1].startswith("how to ") else last)
    if " or " in last and (bare := re.sub(r" for my [\w ]{2,40}$", "", last)) != last:
        said.append(bare)
    return [s for s in dict.fromkeys(said) if s.lower() != str(question).strip().lower()]


#: Asked at length: what is wanted is in the middle, and the rest says how much of a beginner is asking or how far they are.
_AT_LENGTH: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(a, re.I), b) for a, b in (
    (r"^what(?: is|'s) (?:a|an|the) (?:(?:simple|good|easy|easiest|quick|quickest|best|sensible) )*way (?:to|of) (.+?)(?: (?:if|when|as|for someone)\b.*)?$", r"how to \1"),
    (r"^(?:i )?(?:need|want|have|got) to (.+?)[\s,;.]+(?:(?:and|but|so) )?(?:i (?:don'?t|do not) know )?where (?:do|should|to|can) (?:i )?(?:even )?(?:start|begin)$", r"how to \1"),
    (r"^(?:brainstorm|suggest|think of|give me|list|any) (?:me )?(?:some )?(?:ways|ideas) (?:to|for how to|of) (.+?)(?: (?:at|on) (?:the )?weekends?)?$", r"how to \1"),
    (r"^(.{8,}?)[.,?] what (?:can|should|could) i (?:try|do|check) (?:first )?before .+$", r"\1"),
))


def _asked_at_length(last: str) -> list[str]:
    return [made for said, other in _AT_LENGTH if (made := " ".join(said.sub(other, last.strip(" ?.!")).split())) != last.strip(" ?.!") and said.match(last.strip(" ?.!"))]


#: "text rhys asking if he can come", "reply to mum saying I'll ring": who it goes to, before what it says.
_TO_THEM = re.compile(r"^(?P<form>(?:text|sms|whatsapp|message|reply to|respond to|write back to)|(?:an? )?(?:quick |short |little )?(?P<named>note|letter|email|text|message|card) (?:to|for)) (?P<who>(?!self\b|myself\b|me\b)(?:(?:mr|mrs|ms|miss|dr|prof)\.? )?(?:(?:my|our|the) )?[a-z][\w'-]+) (?P<say>(?:asking|saying|telling|to say|to ask|to tell)\b.+)$", re.I)


def to_somebody(question: str) -> bool:
    """A message to a person, with what it says: the app writes it, whatever notes name them."""
    return bool(_TO_THEM.match(unwrapped(question).strip(" ?.!")))


def _written_to(found: re.Match) -> str:
    form = (found["named"] or ("message" if found["form"].lower() == "message" else "text")).lower()
    return f"write {'an' if form == 'email' else 'a'} {form} to {found['who']} {found['say']}"


def _turned(last: str) -> list[str]:
    """A question whose shape hides what it asks ("mitosis vs meiosis whats the difference"), said the plain way round."""
    if found := _SUBJECT_FIRST.match(last):
        joined = "" if re.match("(?:in|on|for) ", found["on"], re.I) else "on " if found["on"].lower() in ("iphone", "android", "mac", "windows") else "in "
        return [f"{found['ask'].strip(' ?.!')} {joined}{found['on']}"]
    if found := re.match(r"(?i)^(?:my |an? |the )?(?:essay |report )?(?P<part>intro(?:duction)?|conclusion|opening) (?:on|about|for|to|arguing|saying) (?P<of>.+)$", last):
        return [f"write an {found['part']} about {found['of']}".replace("an conclusion", "a conclusion")]
    if found := _TO_THEM.match(last):
        return [_written_to(found)]
    if found := _TWO_THINGS.match(last):
        return [f"difference between {found['a']} and {found['b']}"]
    if found := _THEN_MAKE.match(last):
        return [f"{found['ask']} for {re.sub(r'(?i)^(?:i have|i have got|i got|there are|we have) ', '', found['of'])}"]
    if _A_FORM.match(last) and len(last.split()) > 3:
        return [f"write {'' if re.match('(?:a|an|some|the) ', last, re.I) else 'a '}{last}"]
    if not _ASKS_OR_TELLS.match(last) and (found := _TROUBLE.match(last)):
        return _what_is_wrong(found)
    return []


def choose(request: Request, options: tuple | list, key: str = ""):  # noqa: ANN201
    """One of `options`, steady for the same words and chat, different between chats: a set reply is never the only one."""
    import zlib

    return options[zlib.crc32(f"{request.seed}|{request.low}|{key}".encode()) % len(options)]
