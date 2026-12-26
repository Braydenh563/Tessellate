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
    "write": ("email my", "email the", "email our", "email him", "email her", "email them", "text my", "text him", "text her", "text them", "message my", "message him", "message her", "message them", "send an email", "send a message", "send a text", "write", "draft", "compose", "create", "make me", "make", "give me", "generate", "come up with", "suggest", "plan", "design", "i need", "brainstorm", "outline"),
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
_TAIL = re.compile(r"(?:[\s,]+(?:please|pls|plz|thanks|thank you|thx|for me|asap|atlas))+[\s.!?]*$", re.I)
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
    text = str(question or "").replace("’", "'").strip()
    while (cut := _WRAP.sub("", text, count=1)) != text and cut.strip():
        text = cut.strip()
    cut = _TAIL.sub("", text).strip()
    return cut if cut and cut.lower() not in _ACT_OF else text


def _given(text: str) -> tuple[str, str]:
    """(the asking part, the text it brought). A clock time's colon and a web address are no such colon."""
    lines = text.split("\n", 1)
    if len(lines) == 2 and len(lines[1].strip()) > 2:
        return lines[0].strip().rstrip(":"), lines[1].strip()
    found = re.search(r":(?=\s)\s*(?=\S)|:(?=[A-Za-z\"“'])(?!//)", text)
    if found and found.start() < 160 and re.search(r"[A-Za-z]", text[:found.start()]):
        return text[:found.start()].strip(), text[found.end():].strip().strip('"“”')
    quoted = re.search(r"[\"“]([^\"”]{3,})[\"”]", text)
    if quoted:
        return (text[:quoted.start()] + text[quoted.end():]).strip(), quoted[1].strip()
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


def choose(request: Request, options: tuple | list, key: str = ""):  # noqa: ANN201
    """One of `options`, steady for the same words and chat, different between chats: a set reply is never the only one."""
    import zlib

    return options[zlib.crc32(f"{request.seed}|{request.low}|{key}".encode()) % len(options)]
