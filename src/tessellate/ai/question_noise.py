"""A question typed the way people type: slang, typos, run-together words.

Asked for by the owner (INBOX 741): "does it cover any and ALL typos, maybe
use similarity or meaning, cover all slang like pls, ty, lol, u, r, wym,
etc?". The composer reads a question's kind (when, why, how many, a
comparison) from its words, so a question typed "whenis teh dentist rn pls"
must reach it as "when is the dentist right now please". Three layers, each
tested, each leaving the person's subject words as they typed them:

1. **Slang and text-speak** (`SLANG`, `SOCIAL`): a table, one entry per
   word, spelled out; pleasantries and laughter ("ty", "lol") are small
   talk, answered as such rather than searched for.
2. **Typo repair** (`repair`): a weighted edit distance against the
   composer's own small vocabulary of asking words (`VOCABULARY`), with a
   neighbouring key, a doubled letter and a swap of two letters cheaper
   than any other edit, scaled to the word's length; words run together
   ("whenis") split and words split ("wh en") joined when the result is
   an asking word. A real word near an asking word ("then", "show") is
   never changed. The subject's own typos are put right against the
   notebook's words by the composer (`composer._fit_terms`), for scoring
   only.
3. **Meaning as the fallback** (`guess_kind`): a question no rule read is
   compared with example questions of each kind, by the embedder's cosine
   when one is loaded and by character trigrams when not, and given a kind
   only when one is clearly nearest.

What is still missed is said in `docs/roadmap/archive/agent-remaining/composer-voice-1006.md`
and measured by `tests/_composer_eval.py --noise`.
"""

from __future__ import annotations

import json
import difflib
import functools
import re
import threading
import sys
from pathlib import Path

from tessellate.core import text_memo
from tessellate.core.lazyre import lazy_compile
from tessellate.data import LazyTable
from tessellate.ai.question_meaning import EMBED_FLOOR, EXAMPLES, MARGIN, TRIGRAM_FLOOR, _EMBED_CACHE, _EXAMPLE_GRAMS, _cosine, _example_grams, _trigrams, _vector_cosine, guess_kind  # noqa: F401

from tessellate.ai import act_registry, composer_aboutme, line_reading, noise_asides, own_words, question_need, real_word_slips, repair_turn, spelling, typo_context, variants
from tessellate.ai.spelling import distance  # noqa: F401 - re-exported: the speller owns it, so the two modules do not import each other

# --- 1. slang and text-speak ----------------------------------------------------

#: Every entry a word people type for a longer one. Only words that are never
#: anything else in a question: "4" and "2" (numbers in "4 weeks"), "ill",
#: "sat", "sun", "mar" and "may" are left out on purpose.
def _with_common_misspellings(own: object) -> dict:
    """Wikipedia's 3889 common misspellings first, then this app's own table, so an own entry wins."""
    pairs = json.loads((Path(__file__).parent / "data" / "common_misspellings.json").read_text(encoding="utf-8"))["pairs"]
    return {**pairs, **dict(own)}


#: `noise_slang.json` is this app's own table: the hand-written one, the 2026-10-06
#: expansion (misspellings, dropped letters, text-speak) and the 2026-10-10 Gemini branch
#: additions (a key that is itself a word in `REAL_WORDS` or the shipped word list is left
#: out, since repairing it would "correct" a correctly spelt word, and so is a key with a
#: space, which `repair` never looks up). The same branch's common misspellings are
#: Wikipedia's list, CC BY-SA 4.0, so they live apart in ai/data/common_misspellings.json
#: with their source and licence (L-general-25, docs/THIRD_PARTY.md), read with it.
SLANG: dict[str, str] = LazyTable("noise_slang.json", _with_common_misspellings)

#: Words that are small talk on their own: a message made only of these is
#: answered as small talk (`composer.social`), never searched for. The value
#: is the kind of reply.
SOCIAL: dict[str, str] = LazyTable("noise_social.json")
#: `noise_social.json` also holds the one-word reactions and confusion, thanks in other
#: languages, laughter, greetings, apologies, and the compliments, complaints and feelings
#: added 2026-10-10. A word that is also a slang entry is left out: slang is spelled out first.

#: Words that ride along with small talk without making it a question:
#: "ty for the help", "thanks a lot mate".
_SOCIAL_FILLER = frozenset(
    "for the a lot help helping that this it again man mate bro dude buddy friend all very really much so"
    #: "i'm tired" is tiredness and "you're useless" a complaint, not "ok"
    #: (measured 2026-10-11: both read as an acknowledgement).
    " i i'm im am feel feeling you're youre ur bot was today too tbh".split()
)


#: Laughter typed long ("hahahaha", "lmaooo", "lollll").
_LAUGH = lazy_compile(r"^(?:(?:ha|he|ah){2,}h?|lo+l+(?:o+l+)*|lmf?a+o+|xd+)$", re.I)
#: One range for the supplementary symbols block: a second range inside it
#: (U+1F900 to U+1F9FF) was redundant (CodeQL #551, overly large range).
_EMOJI = lazy_compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U00002300-\U000023FF\U0000FE0F\U0000200D]+"
)
#: Emoticons, read as small talk too.
_EMOTICON = lazy_compile(r"(?:^|\s)(?:[:;=8][-']?[)(DPp/\\|*]+|<3|\^_?\^)(?=\s|$)")


#: Keys hit by accident at a sentence's edge (INBOX 801, the owner: "it
#: doesnt account for accidental extra characters like a backslash"): a stray
#: `\\`, `|`, backtick, `~` or `^` against a word. One beside a colon or a
#: semicolon is an emoticon (":\\", ";|") and stays.
_STRAY_KEYS = "\\|`~^"
_BEFORE_STRAY = "?.!)\"'"
_STRAY_HEAD = lazy_compile(r"^\s*[\\|`~^]+(?=\w)")
_RUN_OF_SPACES = lazy_compile(r"[ \t]{2,}")


_ARCHIVED_WORD = lazy_compile(r"\barchived\b", re.I)


def asks_archived(question: str) -> bool:
    """Whether the question is about archived notes ("archived notes from last
    week"); any other list or count leaves them out."""
    return bool(_ARCHIVED_WORD.search(question or ""))


def _strip_stray_tail(text: str) -> str:
    """The trailing stray keys off a text, by a scan from the end rather than a
    regex: an anchored-at-the-end pattern rescans a long run of backslashes
    from every start (CodeQL, polynomial regex on user input). A run of stray
    keys goes when a word, a space or closing punctuation stands before it; a
    run of slashes only after a sentence's end ("why?/")."""
    body = text.rstrip()
    end = len(body)
    start = end
    while start > 0 and body[start - 1] in _STRAY_KEYS:
        start -= 1
    if start < end and start > 0 and (body[start - 1].isalnum() or body[start - 1] == "_" or body[start - 1].isspace() or body[start - 1] in _BEFORE_STRAY):
        return body[:start]
    start = end
    while start > 0 and body[start - 1] == "/":
        start -= 1
    if start < end and start > 0 and body[start - 1] in "?.!":
        return body[:start]
    return text


#: "new notes", "show new notes", "any new notes please", "see new notes about
#: uni": the newest notes, listed (INBOX 1532: "new notes" was answered with the
#: prompt for making one). "New" before a plural noun is the order word
#: "newest", read as the other four are ("latest", "recent" ...); a singular
#: "new note" with words stays the create act.
_NEW_NOTES = lazy_compile(
    r"^(?P<lead>(?:(?:please|pls|can you|could you|would you)\s+)?(?:(?:show|see|list|give|get|display|open|find|view|read)(?:\s+me)?\s+)?"
    r"(?:(?:any|all|my|the|some|of)\s+)*)new\s+(?P<noun>notes|entries)(?P<tail>(?:\s+(?:about|on|for|from|regarding)\s+\S.*?)?(?:\s+(?:please|pls|now|today))?)[?.!\s]*$",
    re.I,
)


def new_notes_as_newest(text: str) -> str:
    """`text` with "new notes" said as "newest notes" when the whole turn asks
    for them; any other text as it came."""
    found = _NEW_NOTES.match(text or "")
    if not found:
        return text
    return f"{found.group('lead')}newest {found.group('noun')}{found.group('tail')}"


def strip_strays(text: str) -> str:
    """Stray keys off a text's edges and runs of spaces made one; nothing
    else changes (a tool's argument, INBOX 808)."""
    text = _STRAY_HEAD.sub("", _strip_stray_tail(str(text or "")))
    return _RUN_OF_SPACES.sub(" ", text).strip()


_RATING_SLASH = lazy_compile(r"(?<![\w/])(\d{1,3}) ?/ ?(5|10|20|100)\b(?! ?/)")
_DATE_CUES = frozenset("on by due before until till from since at for of around near about after during circa week"
                        " starting ending".split())
# A fraction is a rating only beside a rating word; with none ("what did I do around 9/10") it is a date (the owner,
# 2026-11-11: "9/10 could be a date based on context").
_RATING_CUES = lazy_compile(r"\b(?:is|was|are|were|gave|give|given|giving|rate[ds]?|rating|ratings|scored?|scores|stars?|out)\b", re.I)


def _rating_words(text: str) -> str:
    """"is Piranesi 9/10" is a rating ("9 out of 10", which the readers already take), not 9 October; after "on",
    "by", "due" and the like it stays a date (audit 1030 Z17)."""
    def say(m: re.Match) -> str:
        before = text[: m.start()].split()
        if before and before[-1].lower() in ("a", "an"):  # "I reckon it was around a 9/10": "a 9/10" is always a score
            return f"{m.group(1)} out of {m.group(2)}"
        if int(m.group(1)) > int(m.group(2)) or (before and before[-1].lower() in _DATE_CUES) or not _RATING_CUES.search(text):
            return m.group(0)
        return f"{m.group(1)} out of {m.group(2)}"

    return _RATING_SLASH.sub(say, text) if "/" in text else text


_WEDGED_COMMA = lazy_compile(r"\b([A-Za-z]+)[,;]([A-Za-z]+)\b")


def unwedged(text: str) -> str:
    """A comma typed inside a word ("i,mages", owner 2026-12-21) dropped when the
    letters joined are a listed word; "apples,pears" joins to no word and keeps it."""
    def join(m: re.Match) -> str:
        whole = m.group(1) + m.group(2)
        return whole if spelling.is_word(whole.lower(), strict=True) else m.group(0)

    return _WEDGED_COMMA.sub(join, text) if ("," in text or ";" in text) else text


def tidy(text: str) -> str:
    """A question as it was meant before anything reads it (INBOX 801): stray
    keys off its edges, runs of spaces made one (line breaks kept, a pasted
    passage keeps its shape), and a sentence typed all in capitals
    ("NOTEBOOK STATS") put in lower case. One capitalised word ("NASA") is a
    name and stays. A comma wedged inside a word goes (`unwedged`). Words are never changed here: `repair` does that, for
    the readers that want it."""
    text = unwedged(_rating_words(strip_strays(text)))
    words = re.findall(r"[A-Za-z]{2,}", text)
    if len(words) >= 2 and len(text) <= 200 and not re.search(r"[a-z]", text):
        text = text.lower()
    return text


def strip_symbols(text: str) -> str:
    """Emoji and emoticons off, the rest kept."""
    text = _EMOJI.sub(" ", text or "")
    text = _EMOTICON.sub(" ", text)
    return " ".join(text.split())


#: The asking words before a topic ("what is there about", "search my notes
#: for"), taken off to leave the topic a search_notes call is given.
_ASKING_HEAD = lazy_compile(
    r"^(?:(?:can|could|would) you |please )?(?:what(?:'s| is)? (?:there |do i have |have i got |did i write )?(?:about|on)|"
    r"search (?:my |the )?(?:notes? )?(?:for|about)|search|find (?:my )?(?:notes? )?(?:about|on)?|look (?:for|up)|"
    r"(?:show|list) (?:me )?(?:my )?notes? (?:about|on)|notes? (?:about|on)|anything (?:about|on))(?:\s+|$)",
    re.I,
)


def topic_of(text: str) -> str:
    """The topic a request names, cleaned (`tidy`), with its
    asking words and trailing punctuation off: "what is there about dentist\\"
    gives "dentist". "" when nothing is left."""
    #: The agent's user message carries the notes first and the request
    #: last, after "My request: " (`agent.build_agent_messages`).
    text = str(text or "").rsplit("My request: ", 1)[-1]
    words = _ASKING_HEAD.sub("", tidy(text).strip(" ?.!,;:")).strip(" ?.!,;:")
    return re.sub(r"^(?:the|my|our|a|an)\s+", "", words, flags=re.I)


#: Conversational turns of more than one word, read whole (INBOX 741, the
#: owner: "k is also ok", "right ok", "alright. any and all conversational
#: messages"). Longest first, so "wait what" is confusion before "what" is
#: anything at all.
SOCIAL_PHRASES: dict[str, str] = LazyTable("noise_social_phrases.json")



#: A letter typed three times or more ("yooooo", "heyyy", "thxxx").
_STRETCH = lazy_compile(r"([A-Za-z])\1{2,}")
_LETTERS = lazy_compile(r"[A-Za-z]+")


def _unstretched(word: str) -> str:
    """`word` with each run of three or more of a letter cut to one or two,
    whichever reads as a word: a small-talk word first ("heyyy" is "hey"),
    then a dictionary word with the double kept ("goood" is "good", not
    "god"); as typed when neither does or the runs are many."""
    runs = list(_STRETCH.finditer(word))
    if not runs or len(runs) > 3:
        return word
    shapes = [""]
    last = 0
    for run in runs:
        head = word[last:run.start()]
        shapes = [f"{s}{head}{run.group(1) * n}" for s in shapes for n in (1, 2)]
        last = run.end()
    shapes = [f"{s}{word[last:]}" for s in shapes if len(f"{s}{word[last:]}") >= 2]
    social = next((s for s in shapes if s.lower() in SOCIAL or s.lower() in SOCIAL_PHRASES), None)
    if social:
        return social
    return next((s for s in sorted(shapes, key=len, reverse=True) if spelling.is_word(s.lower())), word)


def destretch(text: str) -> str:
    """`text` with each stretched word read as its word (INBOX 1459: "yooooo"
    was answered as stray keys). Words with no run of three are untouched."""
    if not text or not _STRETCH.search(text):
        return text
    return _LETTERS.sub(lambda m: _unstretched(m.group(0)), text)


#: Sounds typed while thinking ("errrmmm", "umm", "uhh", "hmm"): read past,
#: never searched for (INBOX 1485). Not "er", "um" inside a word, or "hum".
_FILLER = lazy_compile(r"^(?:u+m+|u+h+m*|e+r+m+|e+r{2,}|h+m+|m{2,}|e+h+m+|a+h+m+)$", re.I)


def is_filler(word: str) -> bool:
    """Whether `word` is a sound typed while thinking ("umm", "errm")."""
    return bool(_FILLER.match(word))


#: Adjectives that colour a request and are not what it is about ("anything
#: interesting", "the cool stuff"): never a subject, so never a search word, a
#: topic or a follow-on (INBOX 1561). One list for all three.
PRAISE_WORDS = frozenset(
    """interesting interested cool fun funny neat nice good great awesome amazing fascinating useful helpful
    impressive special fancy clever handy exciting notable noteworthy""".split()
)

#: Words typed around a note, not naming one ("a random ahh note"): a chip
#: about "random ahh" asks for nothing (INBOX 1496).
_NO_SUBJECT = PRAISE_WORDS | frozenset(
    "random randomly ahh ahhh ahhhh lol lmao ngl tbh bruh idk ig whatever some any one thing things stuff something "
    "anything like just really very kinda sorta old new little bit".split()
)


def filler_subject(text: str) -> bool:
    """Whether every word of `text` is filler, so it names no subject."""
    words = re.findall(r"[a-z']+", (text or "").lower())
    return bool(words) and all(w in _NO_SUBJECT or is_filler(w) for w in words)


#: "What am I reading", "what have I been reading lately": the books the
#: notes keep, not the words "reading" sits in (a question inside an
#: ice-breakers note; audit 1031 C18). "reading" alone names no kind of note.
_READING_NOW = lazy_compile(
    r"(?P<lead>(?:and |so |ok |okay )?what)(?P<mid> am i(?: currently)?) reading"
    r"(?P<tail>(?: (?:right now|at the moment|lately|these days|currently|now|at present|recently|at this time))?[?.!\s]*)",
    re.I,
)


def media_kind(text: str) -> str:
    """"what am I reading" as "what book am I reading": the kind of note the
    verb asks for named, so the notes kept as books are searched. `text`
    itself for any other question."""
    found = _READING_NOW.fullmatch((text or "").strip())
    return f"{found['lead']} book{found['mid']} reading{found['tail']}" if found else text


#: "Did I buy a bike from anyone" asks whether a bike was bought: the notes were searched for "a bike from anyone".
_FROM_ANYONE = re.compile(r"^(?P<ask>(?:did|have) (?:i|we) .{3,80}?) (?:from|off) (?:any|some)(?:one|body|where)(?P<end>[?.! ]*)$", re.I)


def drop_filler(text: str) -> str:
    """`text` without its filler words and the punctuation typed after them
    ("errrmmm. hi test test" is "hi test test"), and without the asides at its
    ends ("erm, recent notes ig"); as typed when nothing else is left ("hmm"
    alone is a turn of its own). `ai/noise_asides` holds both passes; "I need to ..., what ...?" is its question (`question_need`)."""
    kept = question_need.reach_as_number(question_need.ask_after_need(noise_asides.drop_filler(text)))
    return _FROM_ANYONE.sub(r"\g<ask>\g<end>", kept)


#: A courtesy closing a request ("hide the companion, thanks", "gym routine thank you"). Plain words in a
#: fixed order, anchored at the end, so it stays linear (CodeQL).
_COURTESY_TAIL = re.compile(
    r"[\s,;:.!-]+(?:(?:and|ok|okay|cheers)\s+)?(?P<closer>thanks|thank you|thx|ty|cheers|ta|much appreciated)"
    r"(?:\s+(?:a lot|so much|very much|heaps|again|mate|in advance|kindly))?[\s.!]*$",
    re.I,
)
#: Words a request cannot end on, so "thank you" after one of them is part of the sentence ("write a thank you").
_OPEN_END = frozenset("a an the my your our their of for to say said send sent write wrote with and or about from by in on at is are was got get see saw".split())
#: Closers that are also names or words (who is Ty, what is cheers): dropped only after a comma or stop.
_BARE_CLOSERS = frozenset("ty ta cheers".split())  # one string: a quoted name reads as an icon name to scripts/subset_phosphor.py


def drop_courtesy(text: str) -> str:
    """`text` without a "thanks" or "thank you" that closes a request ("hide the companion, thanks" is
    "hide the companion"), so the request is routed and not read as thanks (L-chat-795). A message that is
    only thanks, or only pleasantries ("ok thanks"), stays whole: the closer lane answers it. A closer
    after a question mark is already read as the question's."""
    found = _COURTESY_TAIL.search(text or "")
    if not found:
        return text
    if found.group("closer").lower() in _BARE_CLOSERS and not re.match(r"\s*[,;:.!-]", found.group(0)):
        return text
    rest = text[: found.start()].rstrip(" ,;:.!-")
    last = rest.split()[-1].lower() if rest.split() else ""
    if not rest or not re.search(r"[^\W\d_]{2}", rest) or last in _OPEN_END or social_kind(rest):
        return text
    return re.sub(r"[\s,;:-]+(?:please|pls|plz)$", "", rest, flags=re.I)


#: "r u an ai??", "are you a real person", "am I talking to a bot", "who are
#: you", "what are you": a question about what it is talking to, answered by
#: Atlas about itself, never searched for in the notes or on the web (INBOX
#: 1485). Read at the end of the message, after any lead-in ("whoa, stop
#: right there"). "are u ok" stays a how-are-you.
_WHAT_I_AM = r"(?:an? )?(?:real )?(?:ai|a i|bot|robot|human|person|real|machine|program|computer|chatbot|llm|chatgpt|gpt|human being|actual person)"
_IDENTITY = lazy_compile(
    rf"(?:^| )(?:are|r) (?:you|u|ya) (?:even |actually |really |just )?{_WHAT_I_AM}(?: or (?:not|what|an? \w+|\w+))?(?: (?:lol|haha|though|tho|then|too|right|now|or what))*$"
    rf"|^(?:who|what) (?:are|r) (?:you|u|ya)(?: (?:exactly|even|actually|really|then|again|lol|anyway))*$"
    rf"|(?:^| )am i (?:talking|speaking|chatting|texting) (?:to|with) {_WHAT_I_AM}(?: or \w+(?: \w+)?)?$"
    r"|^(?:please )?(?:introduce|tell me about|describe) yourself(?: (?:please|to me))?$"
    r"|^(?:is this|is it|this is) (?:an? )?(?:ai|bot|robot|chatbot|real person|human|machine)(?: or \w+(?: \w+)?)?$"
)


def asks_identity(message: str) -> bool:
    """Whether `message` asks what Atlas is (`_IDENTITY`)."""
    text = " ".join(re.split(r"[^\w']+", strip_symbols(drop_filler(message or "")).lower())).strip()
    return len(text) <= 80 and bool(_IDENTITY.search(text))


#: Said to the assistant about itself or about the person, with no note to
#: look in (audit 1031 C21): "do you like me", "what do you think", "how do
#: you feel". Whole message only: "what do you think about Lisbon"
#: names a subject and is a question about the notes.
_OPINION_ASK = lazy_compile(
    r"^(?:(?:do|did|would|will|can|could|does) (?:you|u|ya) (?:even |actually |really |still |ever )?"
    r"(?:like|love|hate|know|trust|miss|want|care about|care|believe|think|feel|reckon|enjoy|mind|get|understand|see|hear|have feelings)"
    r"(?: (?:me|us|so|i am|im|i'm|that|this|it|anything|a thing))?"
    r"|what (?:do|did|would|are) (?:you|u|ya) (?:think|feel|reckon|believe|say)(?: (?:of|about) (?:me|us|yourself|that|this|it))?"
    r"|how (?:do|did|would) (?:you|u|ya) (?:feel|like it|find it|see it)(?: (?:about|towards?) (?:me|us|it|this|that))?"
    r"|(?:are|r) (?:you|u|ya) (?:(?:even |actually |really |just |so )*(?:smart|clever|dumb|stupid|happy|sad|alive|conscious|sentient|lonely|bored|tired|mad|angry|funny|nice|friendly)))"
    r"(?: (?:lol|haha|though|tho|then|too|right|now|or not|at all|honestly|really|even))*$"
)
def addressed_kind(message: str) -> str | None:
    """"who" for a question put to the assistant about itself or the person
    ("do you like me"), else None."""
    text = " ".join(re.split(r"[^\w']+", strip_symbols(drop_filler(message or "")).lower())).strip()
    if len(text) > 80:
        return None
    return "who" if _OPINION_ASK.search(text) else None


_PHRASE_TABLE: list = []


def _phrase_table() -> list:
    """(phrase, kind, pattern) for every social phrase, longest first, built
    once. Sorting and compiling the 380-odd patterns on every call, past the
    `re` cache's 512 entries, was 17 of the dialogue eval's 42 s (CI time
    1102). Rebuilt if the table grew since."""
    if len(_PHRASE_TABLE) != len(SOCIAL_PHRASES):
        _PHRASE_TABLE[:] = [
            (phrase, SOCIAL_PHRASES[phrase], re.compile(rf"(?:^|\s){re.escape(phrase)}(?=\s|$)"))
            for phrase in sorted(SOCIAL_PHRASES, key=len, reverse=True)
        ]
    return _PHRASE_TABLE


def _social_phrases(text: str) -> tuple[list[str], str]:
    """The kinds of the social phrases in `text`, longest first, and the text without them."""
    kinds: list[str] = []
    for phrase, kind, pattern in _phrase_table():
        if phrase in text and pattern.search(text):  # the substring test skips nearly every pattern
            kinds.append(kind)
            text = pattern.sub(" ", text)
    return kinds, text


def asks_how(message: str) -> bool:
    """Whether a message asks how the app is or what it is doing ("hey! whatcha
    doing??"), whatever else it says: a greeting leads the kind, this is the rest."""
    text = " ".join(re.split(r"[^\w']+", strip_symbols(destretch(drop_filler((message or "").strip()))).lower())).strip()
    return "how" in _social_phrases(text)[0]


_SOCIAL_RANK = ("repair", "confused", "thanks", "sorry", "bye", "morning", "greeting", "how", "who", "emotion", "frustrated", "reaction", "laugh", "compliment", "insult", "glad")


def _word_kinds(words: list[str]) -> list[str] | None:
    """The kind each word says; None when one is not a social word."""
    kinds = []
    for word in words:
        kind = "laugh" if _LAUGH.match(word) else SOCIAL.get(word)
        if kind is None:
            return None
        kinds.append(kind)
    return kinds


def _spoken_to_kind(message: str) -> str | None:
    """"who" for a question about what it is talking to, "repair" for "not
    what I asked" (INBOX 1668 b), whatever else the message could be."""
    if asks_identity(message):
        return "who"
    if repair_turn.is_repair(message):
        return "repair"
    return addressed_kind(message) or composer_aboutme.kind(message)


def social_kind(message: str) -> str | None:
    """The kind of conversational turn a message is when every part of it is
    one ("ty", "lol", "ok thx", "right ok", "wait what", "how r u", an emoji
    alone), else None: a turn with a question in it is a question. A question
    about what it is talking to is "who", whatever leads into it."""
    if kind := _spoken_to_kind(message):
        return kind
    raw = destretch(drop_filler((message or "").strip()))
    if raw and not strip_symbols(raw):
        return "reaction" if re.search(r"[\U0001F600-\U0001F64F]", raw) else "ack"
    text = strip_symbols(raw).lower()
    if re.fullmatch(r"[?\s]+", text):
        return "confused"
    text = noise_asides.undoubled(" ".join(re.split(r"[^\w']+", text)).strip())
    kinds, text = _social_phrases(text)
    words = [w for w in text.split() if w and w not in _SOCIAL_FILLER]
    if not words and not kinds:
        return None
    spoken = _word_kinds(words)
    if spoken is None:
        return None
    #: "ok thanks" is thanks; "lol ok" is laughter: the most telling part.
    return next((k for k in _SOCIAL_RANK if k in kinds + spoken), "ack")


# --- 2. typo repair ------------------------------------------------------------

#: The words whose spelling decides how a question is read: the asking words,
#: the small words around them, and the words that name a kind of question.
VOCABULARY = frozenset(
    """what when where who whom whose why how which many much often long
    is are was were do does did can could should would will has have had am
    the a an my me i you your about for of on in to with and or
    compare versus between difference latest status progress update explain
    summarise summarize overview anything everything recently recent newest
    remind tell list show give name say said know think mean
    there this that these those it its
    week month year today tomorrow yesterday morning tonight
    time date day""".split()
)

#: Asking words: the ones a typo is repaired towards first, and the only
#: ones a run-together word is split into ("whenis" is "when is").
ASKING = frozenset(
    """what when where who whose why how which many much often long
    is are was were do does did can could should would will has have had
    compare versus between difference latest status progress update explain
    summarise summarize overview remind tell list""".split()
)

#: The long words that name a kind of question, repaired wherever they are.
KIND_WORDS = frozenset(
    """compare versus between difference latest status progress update explain
    summarise summarize overview anything everything recently newest
    written writing thought mentioned""".split()
)

#: Real words one edit from an asking word, never "corrected": "then" is not
#: "when", "show" is not "how", "hat" is not "what". Also the words a
#: question's subject is often made of that sit near one.
REAL_WORDS = frozenset(
    """then than them they there here hat that wet wit shy now new few hen
    ten men hoe hot who how why any man main may mean many much lunch bunch
    such song along last lost late lest list lust state stat plain explains
    goes dues does dose lift gift wish wash with tell tall till fell sell
    well bell when what where which while whole whose those these hare care
    dare were wore wire mire ware wear year near dear bear fear gear hear
    rear tear the then toe tie tea ate eat oat cat car bar far jar tar war
    sing long lung hung rung sung wing king ring thing ling ding pong song
    has his hit hut had hid him her hen ham hay hey hi ho he hm mom mum dad
    one won own now how cow row low bow sow tow vow wow know knew knee
    box fox ox oil all ill well wall will mill fill hill kill pill till
    loan load lord lard list lost dentist""".split()
)

def is_real_word(low: str) -> bool:
    """A word the repair must not "correct": one of the hand-kept real words
    or any word of the shipped English list (VC8), so "lunch" is never read as
    "launch" and a rare real word is not bent into a vocabulary one."""
    return low in REAL_WORDS or variants.is_english(low)


def allowance(word: str) -> float:
    """How far a word may be from the one it is read as, by its length: a
    three-letter word one slip, a long word two edits."""
    n = len(word)
    if n <= 2:
        return 0.0
    if n == 3:
        return 0.6
    if n <= 5:
        return 1.0
    if n <= 8:
        return 1.5
    return 2.0


_HOW_NEXT = frozenset("many much often long do does did to come can should far old big".split())


def _kept(low: str, vocabulary, english: bool) -> bool:  # noqa: ANN001
    """A word left as typed: already known, a real word, or not letters."""
    real = is_real_word(low) if english else low in REAL_WORDS
    return low in vocabulary or low in VOCABULARY or real or not low.isalpha()


def nearest(word: str, vocabulary, after: str = "", *, english: bool = True) -> str | None:  # noqa: ANN001
    """The one vocabulary word `word` is a typo of, or None: within its
    allowance, and nearer than any other by a clear margin (a tie is a
    guess, and no guess is made, except "how" against "who", which the next
    word settles). `english=False` for names: the English list holds names
    too ("hanna"), so only the hand-kept real words block a name's respelling."""
    low = word.lower()
    limit = 0 if _kept(low, vocabulary, english) else allowance(low)
    if not limit:
        return None
    scored = sorted((distance(low, v), v) for v in vocabulary if abs(len(v) - len(low)) <= 2)
    if not scored or scored[0][0] > limit:
        return None
    best = [v for d, v in scored if d <= scored[0][0] + 0.1]
    if set(best) == {"how", "who"}:
        how = after.lower() in _HOW_NEXT
        return "how" if how else "who"
    return best[0] if len(best) == 1 else None


#: How near a second reading must come to the chosen one, or how far the
#: chosen one may sit within its allowance, before the reading is unsure and
#: a "Did you mean ...?" offers the other (INBOX 741, the owner: "composer
#: could have clean fallback with did you mean to substitute??").
UNSURE_GAP = 0.35


def alternative(word: str, chosen: str, vocabulary) -> str | None:  # noqa: ANN001
    """The other word `word` could have meant when the reading as `chosen`
    is unsure, else None."""
    low = word.lower()
    limit = allowance(low)
    if not limit:
        return None
    mine = distance(low, chosen)
    others = sorted((distance(low, v), v) for v in vocabulary if v != chosen and abs(len(v) - len(low)) <= 2)
    near = [v for d, v in others if d <= limit and d - mine <= UNSURE_GAP]
    if near:
        return near[0]
    return None


def _split(word: str) -> str | None:
    """"whenis" is "when is": an asking word run into a vocabulary word, never
    a word of the English list ("wherein", "canon": VC8)."""
    low = word.lower()
    if len(low) < 5 or low in VOCABULARY or is_real_word(low) or spelling.is_word(low, strict=True):
        return None
    #: The head is an asking word, so only cuts up to the longest one are tried (each cut copies the word).
    for cut in range(2, min(len(low) - 1, max(map(len, ASKING)) + 1)):
        head, tail = low[:cut], low[cut:]
        if head in ASKING and tail in VOCABULARY:
            return f"{head} {tail}"
    return None


#: A comma with no space after it ("mindmap,a nd"): the space typed late.
_COMMA_RUN = lazy_compile(r"(?<=[A-Za-z]),(?=[A-Za-z])")


_SMALL_TALK: dict = {}


def _small_talk_words() -> frozenset:
    """SLANG and SOCIAL's words, built once, not as a new set per question."""
    size = len(SLANG) + len(SOCIAL)
    if _SMALL_TALK.get("size") != size:
        _SMALL_TALK.update(size=size, words=frozenset(SLANG.keys() | SOCIAL.keys()))
    return _SMALL_TALK["words"]


def slips_only(text: str, known=frozenset()) -> str:  # noqa: ANN001
    """`repair`, keeping only the slips: a word changed to one that looks like it ("abuot" to "about", "tokio" to
    "Tokyo") is taken, a word spelled out ("Dr" to "doctor", "uni" to "university") stays as typed, so the search
    still finds the notes that say it as the person did (round 3, R3-17). The question as typed when the repair
    added or dropped a word."""
    typed = " ".join((text or "").split())
    fixed = repair(tidy(typed), known=known) or typed
    old, new = typed.split(" "), fixed.split(" ")
    if len(old) != len(new):
        return typed
    #: An unchanged word skips the matcher: most words are, and the matcher on each was most of a long question's cost.
    return " ".join(b if a == b or difflib.SequenceMatcher(None, a.lower().strip("?.,!"), b.lower().strip("?.,!")).ratio() >= 0.6 else a for a, b in zip(old, new, strict=True))


def put_right(text: str, known=frozenset(), fixed: list | None = None) -> str:  # noqa: ANN001
    """`repair` of the slips alone, run-together words split: a word spelled out ("uni", "tmrw") stays as typed, and so
    does a hello drawn out ("heyy"), which is answered as warmly."""
    spoken = {w for w in (t.lower().strip("?.,!") for t in text.split()) if w in SLANG and (" " in SLANG[w] or distance(w, SLANG[w]) > 1.0)}
    spoken |= {w for w in (t.lower().strip("?.,!") for t in text.split()) if w[-2:-1] == w[-1:] and SOCIAL.get(w[:-1]) == SOCIAL["hey"]}
    return repair(tidy(text), known=frozenset(known) | spoken, fixed=fixed)


def repair(text: str, report: list | None = None, known=frozenset(), fixed: list | None = None) -> str:  # noqa: ANN001
    """Slang spelled out, asking words put right, run-together words split and split words joined, then every other
    misspelt word read as the word it is near (`spelling`, Brief 90). `known` are words that are the person's own (their
    notes' words), never changed; so are names, capitals and anything with a digit. An unsure repair is added to `report`
    as {"typed", "chosen", "alternative"}; every misspelling put right (not slang spelled out) is added to `fixed` as
    (typed, chosen), which is what lets an answer say how it read the question."""
    #: What is dictated after "make a note:" is the note: "floa valce" was saved as "flow value" (L-chat-3400).
    if dictated := re.match(r"^([^:\n]{0,20}\bnote) ?:(.*)$", text, re.I | re.S):
        return f"{repair(dictated[1], report, known, fixed)}:{dictated[2]}"
    minded = typo_context.CTX.get()
    known = frozenset(known) | (minded.kept if minded else frozenset()) | typo_context.GIVEN.get()
    put, unsure, slips = _repaired(text, _Same((known, minded, own_words.current(), spelling._topic_source)))
    if report is not None:
        report.extend(dict(u) for u in unsure)
    if fixed is not None:
        fixed.extend(slips)
    return put


class _Standing:
    """What a repair is made against outside a turn: nobody's line being read, no words given with it. `at` is its number."""

    parts: tuple = ()
    at = 0
    lock = threading.Lock()


def standing() -> int | None:
    """A number that is the same while a line would be repaired the same way, for a reader that keeps many of them;
    None in a turn, whose own words are read with the line."""
    if typo_context.CTX.get() or typo_context.GIVEN.get():
        return None
    with _Standing.lock:
        parts = (own_words.current(), spelling._topic_source)
        if len(_Standing.parts) != 2 or parts[1] is not _Standing.parts[1] or parts[0] != _Standing.parts[0]:
            _Standing.at += 1
        _Standing.parts = parts
        return _Standing.at


class _Same:
    """What a repair is made against, as a key: the same things, or the same words."""

    __slots__ = ("parts",)

    def __init__(self, parts: tuple) -> None:
        self.parts = parts

    def __hash__(self) -> int:
        return len(self.parts[0])

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _Same) and all(a is b or (isinstance(a, frozenset) and a == b) for a, b in zip(self.parts, other.parts, strict=True))


@text_memo.lru(64)
def _repaired(text: str, against: _Same) -> tuple[str, list, list]:
    """`repair`, worked out once: a turn's readers ask it of one line some thirty times over."""
    known = against.parts[0] | (line_reading.names_in(text) - SLANG.keys() - spelling.CONTRACTION_STEMS.keys())
    report: list = []
    fixed: list = []
    #: A small-talk word is a word: "hi test" was glued into "hitest" (INBOX 1485).
    tokens = spelling.rejoin(_COMMA_RUN.sub(", ", strip_symbols(text)).split(" "), known, _small_talk_words(), fixed)
    tokens = _whole_line([spelling.drop_stray(t, known, fixed) for t in tokens], report, known, fixed)
    out: list[str] = []
    i = 0
    #: Asked once: of every word, a long line cost its length squared (test_redos_r3_1107).
    shouted = text.isupper()
    while i < len(tokens):
        i += _repair_token(tokens, i, out, text, shouted, report, known, fixed)
    return " ".join(w for w in real_word_slips.read(out, fixed, report) if w), report, fixed


def _whole_line(tokens: list[str], report: list | None, known, fixed: list | None) -> list[str]:  # noqa: ANN001
    """`tokens` with what the line as a whole says was a slip put right (`line_reading`, L-chat-3247); the rest is
    left to the word-by-word reading after it."""
    out = list(tokens)
    #: "umm" is a sound, not "mum".
    sounds = frozenset(w for w in (t.lower().strip("?.,!") for t in tokens) if is_filler(w))
    for at, typed, read, other in line_reading.read(tokens, frozenset(known) | sounds, SLANG):
        out[at] = read + tokens[at][len(typed):]
        if fixed is not None:
            fixed.append((typed, read))
        if report is not None and other:
            report.append({"typed": typed, "chosen": read, "alternative": other})
    return [piece for token in out for piece in token.split(" ")] if tokens != out else tokens


def _join_asking(low: str, nxt: str, out: list[str]) -> bool:
    """Two pieces of one asking word ("wh en", "ho w"): joined onto `out`."""
    joined = (low + nxt.rstrip("?!.,:;").lower()) if nxt else ""
    if joined in ASKING and low not in VOCABULARY and len(low) <= 3:
        out.append(joined + nxt[len(nxt.rstrip("?!.,:;")):])
        return True
    return False


def _repair_token(tokens: list[str], i: int, out: list[str], text: str, shouted: bool, report, known, fixed) -> int:  # noqa: ANN001
    """Puts the repaired reading of `tokens[i]` on `out`; returns how many
    tokens it used (two when the pieces of one asking word were joined)."""
    token = tokens[i]
    #: str.rstrip, not `(.*?)([?!.,:;]*)$`: that was quadratic on "!!!!" (CodeQL).
    word = token.rstrip("?!.,:;")
    tail = token[len(word):]
    low = word.lower()
    nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
    if _join_asking(low, nxt, out):
        return 2
    if _repair_late_space(low, tail, nxt, tokens, i, out, known):
        pass
    elif low in spelling.CONTRACTION_STEMS and word.islower() and nxt and low not in known:
        out.append(spelling.CONTRACTION_STEMS[low] + tail)
    #: A word of the person's own (a category "Uni", a tag) is never spelled out (audit 1028 E9).
    elif low in SLANG and low not in known and not (low in ("r", "y") and not _at_asking_place(out)):
        _repair_slang(low, word, tail, out, fixed)
    elif _split(low):
        out.append(_split(low) + tail)
        if fixed is not None:
            fixed.append((word, _split(low)))
    else:
        _repair_misspelt(token, word, tail, nxt, text, shouted, out, report, known, fixed)
    return 1


def _repair_late_space(low: str, tail: str, nxt: str, tokens: list[str], i: int, out: list[str], known) -> bool:  # noqa: ANN001
    """"as ther 17th": a date follows, so it is "the" (a "there" never is);
    "ther eis" is "there is", the space typed a letter late. True when it
    put a reading on `out`."""
    nxt_core = nxt.rstrip("?!.,:;").lower()
    if low in ("ther", "thr") and nxt_core[:1].isdigit() and low not in known:
        out.append("the" + tail)
        return True
    if not (low in SLANG and len(nxt_core) >= 3 and nxt_core.isalpha() and low not in known):
        return False
    if spelling.is_word(nxt_core, known):
        return False
    cut = spelling._resegment(low, nxt_core, known)
    if not cut:
        return False
    out.append(cut[0])
    tokens[i + 1] = cut[1] + nxt[len(nxt.rstrip("?!.,:;")):]
    return True


def _repair_slang(low: str, word: str, tail: str, out: list[str], fixed) -> None:  # noqa: ANN001
    out.append(SLANG[low] + tail)
    #: The table holds misspellings ("wehn") beside slang ("pls"): a
    #: word one slip from its reading is a typo, and is said.
    if fixed is not None and len(low) >= 3 and " " not in SLANG[low] and distance(low, SLANG[low]) <= 1.0:
        fixed.append((word, SLANG[low]))


def _report_alternative(low: str, word: str, chosen: str, pool, after: str, report: list) -> None:  # noqa: ANN001
    other = alternative(low, chosen, pool)
    #: "hwo many" is how and "hwo asked" is who: the next word
    #: settles it, and nothing is offered.
    if {chosen, other} == {"how", "who"} and (after.lower() in _HOW_NEXT or after.lower().endswith("ed")):
        other = None
    if other:
        report.append({"typed": word, "chosen": chosen, "alternative": other})


def _word_core(token: str) -> str:
    """A token without the punctuation after it."""
    while token and not (token[-1].isalnum() or token[-1] == "_"):
        token = token[:-1]
    return token


def _speller_may_read(word: str, out: list[str]) -> bool:
    """A lower-case word, or a capitalised one opening the question, may be a
    typo; shouting and names may not."""
    return word.isalpha() and not word.isupper() and (word.islower() or not out)


def _is_spelt(low: str, word: str, shouted: bool, known) -> bool:  # noqa: ANN001
    """Already a word or an acronym, so not a typo: the speller knows "weird"
    (it is not "were"), "wax" is not "was", and "API" in a sentence is not shouting."""
    return (len(low) >= 4 and spelling.is_word(low, known, strict=True)) or (len(low) == 3 and line_reading.written(low)) or (len(word) > 1 and word.isupper() and not shouted)


def _named_inside(word: str, shouted: bool, out: list[str]) -> bool:
    """A capital inside the line is a name: "ring Jace" is not "ring have"."""
    return bool(out) and word[:1].isupper() and not shouted


def _repair_misspelt(token: str, word: str, tail: str, nxt: str, text: str, shouted: bool, out: list[str], report, known, fixed) -> None:  # noqa: ANN001
    low = word.lower()
    after = _word_core(nxt)
    spelt = _is_spelt(low, word, shouted, known) or _named_inside(word, shouted, out)
    chosen = nearest(low, ASKING, after) if _at_asking_place(out) and not spelt else None
    pool = ASKING
    if not chosen and _speller_may_read(word, out) and _repair_by_speller(word, tail, after, out, report, known, fixed, text):
        return
    #: Past the opening words only the long words that name a kind
    #: of question are repaired ("lastest"): a subject word near a
    #: small word ("slow", "show") is the subject.
    if not chosen and len(low) >= 6 and not spelt:
        chosen, pool = nearest(low, KIND_WORDS, after), KIND_WORDS
    if not chosen:
        out.append(token)
        return
    if report is not None:
        _report_alternative(low, word, chosen, pool, after, report)
    if fixed is not None and chosen.lower() != low:
        fixed.append((word, chosen))
    out.append(chosen + tail)


_SMALL_LEADS = frozenset("or an of to in on at by if so do is it as".split())


def _run_on_reading(word: str, known) -> tuple[str, str] | None:  # noqa: ANN001
    """A lower-case word that is two words run together, one of them small
    ("thenthe"), tried only when no list word is near."""
    if not word.islower():
        return None
    run_on = spelling.split_run_on(word, known)
    #: A small word run into a slang word ("orsmth" is "or smth"): the slang
    #: is not a list word, so `split_run_on` cannot see it; it is read as its
    #: own reading so the text is stable under a second repair.
    return run_on or next(
        ((word[:cut], SLANG[word[cut:]]) for cut in (2, 3) if word[:cut] in _SMALL_LEADS and len(word) > cut + 3 and word[cut:] in SLANG),
        None,
    )


def _speller_reading(word: str, after: str, out: list[str], known, text: str) -> tuple[str, str | None] | None:  # noqa: ANN001
    """The speller's (reading, alternative) for a misspelt word, the sentence choosing between two (INBOX 1745)."""
    low = word.lower()
    read = spelling.fix(
        low, after=after.lower(), before=out[-1].strip("?!.,:;") if out else "", known=known, distance=distance,
    )
    #: A capitalised word read as a name the lists hold is a name of the
    #: person's own, spelled their way: "Cristopher called" is not
    #: "Kristopher called" (Brief 90's list, O3).
    if read and word[:1].isupper() and read[0] not in spelling._common():
        read = None
    return _between(read, low, (out[-1] if out else "", after, text), known) if read and read[1] else read


def _between(read: tuple, low: str, around: tuple, known) -> tuple:  # noqa: ANN001
    """Of two readings: the notebook's own word wins over the dictionary's ("clowd" is "cloud" in a notebook
    tagged cloud, L-chat-497); else the sentence, the notebook and the last turn choose (INBOX 1745)."""
    own = [w for w in read[:2] if w in known]
    if len(own) == 1:
        return own[0], read[0] if own[0] == read[1] else read[1]
    if len(noted := [w for w in read[:2] if typo_context.noted(w)]) == 1:
        return noted[0], read[0] if noted[0] == read[1] else read[1]
    before, after, text = around
    return typo_context.lean(low, [read[0], read[1]], before, after, text.split(), False) if typo_context.speaks_for(read) else read


def _repair_by_speller(word: str, tail: str, after: str, out: list[str], report, known, fixed, text: str = "") -> bool:  # noqa: ANN001
    """Reads a misspelt word as the word it is near (`spelling.fix`), or as two
    words run together, one of them small ("thenthe"), tried only when no list
    word is near; True when it did and `out` has the reading."""
    read = _speller_reading(word, after, out, known, text)
    #: Two slips in five letters are a guess, not a reading: "hygge" is not "huge".
    if read and (len(word) != 5 or " " in read[0] or line_reading.one_slip(word.lower(), read[0].lower())):
        chosen = read[0].capitalize() if word[0].isupper() else read[0]
        if report is not None and read[1]:
            report.append({"typed": word, "chosen": chosen, "alternative": read[1]})
        out.append(chosen + tail)
        if fixed is not None:
            fixed.append((word, chosen))
        return True
    run_on = None if spelling.is_word(word.lower(), known, strict=True) else _run_on_reading(word, known)
    if not run_on:
        return False
    out.append(" ".join(run_on) + tail)
    if fixed is not None:
        fixed.append((word, " ".join(run_on)))
    return True


def _at_asking_place(before: list[str]) -> bool:
    """The opening words of a question, or the word after "how" or a
    question word: where an asking word goes."""
    last = before[-1].lower().strip("?!.,:;") if before else ""
    #: Not the word after an article: "a ghose cursor" is not "a whose cursor".
    if len(before) <= 1:
        return last not in ("a", "an", "the")
    return last in ("how", "what", "when", "where", "who", "why", "which")


# --- 2b. repair guided by a router ------------------------------------------------
# O3 (BACKLOG "Type tolerance everywhere": "every registered command phrase
# with one keyboard-neighbour slip, one swap, one dropped and one doubled
# letter must route as the clean phrase does"). Measured 2026-10-17: 283 of
# 339 such slips routed as the clean phrase. The speller reads a slip as the
# nearest everyday word ("tmie" as "the", "remive" as "remind", "fid" as
# "did") or leaves a real word alone ("form", "concert"), because it cannot
# know which word a router needs. Here the router decides: a word one slip
# from a word the router reads is read as that word only when the router
# then takes the sentence and did not take it as typed.

#: Words a command reads besides the act registry's own: what a note is
#: called and joined by. A real word ("form", "nore") is read as one of these
#: only, never as a content word, so "a form about taxes" is never a command.
_COMMAND_GLUE = frozenset("note notes from about into to with the my called named".split())


def router_words() -> frozenset[str]:
    """Every word the act registry says a command with: verbs, labels,
    examples and the palette's stems, and the glue between them."""
    if _ROUTER_WORDS:
        return _ROUTER_WORDS[0]
    words = set(_COMMAND_GLUE)
    for act in act_registry.ACTS.values():
        for text in (act.verb, act.intent, act.label, act.example, act.stem):
            words.update(w for w in re.findall(r"[a-z]+", text.lower()) if len(w) >= 2)
    _ROUTER_WORDS.append(frozenset(words))
    return _ROUTER_WORDS[0]


_ROUTER_WORDS: list[frozenset[str]] = []


#: How many: "all notes" was read as "call notes" and a tag came off the wrong one (a1 1222).
_HOW_MANY = frozenset("all any both each every everything none some".split())


#: How far into a text a command's own slipped word is looked for. Each word tried reads the whole text again, so a
#: pasted page cost some 1,200 readings a pass (11 of the 17 s its answer took, 2026-12-24).
_GUIDED_WORDS = 40


def guided(text: str, accepts, vocabulary=None, *, real_to=_COMMAND_GLUE, known=frozenset()) -> str | None:  # noqa: ANN001
    """`text` with one word read as the `vocabulary` word it is one slip from
    (`router_words` by default), when `accepts` takes that reading; None when
    no such reading exists. A real word is read only as a word of `real_to`
    (None: any), and a word of the person's own (`known`) never."""
    vocabulary = router_words() if vocabulary is None else vocabulary
    tokens = text.split()
    for i, token in enumerate(tokens[:_GUIDED_WORDS]):
        core = token.rstrip("?!.,:;")
        low = core.lower()
        if low in vocabulary or low in known or not _may_be_a_command(core, i):
            continue
        pool = vocabulary if real_to is None or not spelling.is_word(low) else _shared(vocabulary, frozenset(real_to))
        for word in one_slip_from(low, pool):
            #: A word that is a title, tag or name of the notebook's own is not the command word (INBOX 1745).
            if typo_context.prefers(low, word):
                continue
            reading = " ".join([*tokens[:i], word + token[len(core):], *tokens[i + 1:]])
            if accepts(reading):
                return reading
    return None


def _may_be_a_command(core: str, at: int) -> bool:
    """Whether a slip of a command's word is looked for in the word at `at`. Two letters are near many words, so only
    the first of a line is read, when nobody writes it ("ad bread to my list", not "no need to")."""
    return core.isalpha() and len(core) >= (3 if at or line_reading.written(core.lower()) else 2) and core.lower() not in _HOW_MANY and not (at and core[0].isupper())


@functools.lru_cache(maxsize=16)
def _shared(vocabulary: frozenset[str], real_to: frozenset[str]) -> frozenset[str]:
    """One object for one pair: `_one_slip` keeps its pool, and a new set each question was a copy of it each."""
    return vocabulary & real_to


def one_slip_from(low: str, pool) -> list[str]:  # noqa: ANN001
    """The words of `pool` one slip from `low`, nearest first. One slip
    changes at most two letters of the set, so the weighted distance is
    measured only for words that pass that (13 ms a question without it,
    measured on five ordinary questions)."""
    return list(_one_slip(low, pool if isinstance(pool, frozenset) else frozenset(pool)))


@text_memo.lru(2048)
def _one_slip(low: str, pool: frozenset[str]) -> tuple[str, ...]:
    letters = set(low)
    near = [v for v in pool if abs(len(v) - len(low)) <= 1 and len(letters ^ set(v)) <= 2]
    return tuple(word for gap, word in sorted((distance(low, v), v) for v in near) if gap <= 1.0)


#: The Guide reads a question through this (`act_registry.repair`).
act_registry.repair = repair


#: A catch-up asked with no window ("hey what's been happening?", "what have I
#: been up to", "catch me up", "what did I miss"): the past week's recap. Whole
#: question only, so "catch me up on Harbor" stays a recall and "whats
#: happening" alone (small talk, `intent`) and "what's coming up" (the agenda)
#: are not it; "been" or "lately" is what makes "happening" past.
CATCH_LEAD = lazy_compile(r"^(?:(?:hey|hi|hello|hiya|yo|so|ok|okay|well|um)\b[ ,!]*)+", re.I)
_CATCH_UP = lazy_compile(
    r"^(?:(?:what|whats)(?: has| have)? been (?:happening|going on)(?: (?:lately|recently|so far|these days))?"
    r"|(?:what|whats)(?: is| has)? (?:happening|going on|happened) (?:lately|recently|these days)"
    r"|(?:what|whats)(?: have| has| did)? (?:i|we) (?:been (?:up to|doing)|miss(?:ed)?)"
    r"|(?:catch me up|bring me up to speed|fill me in|catch us up))(?: please)?$"
)


def catching_up(question: str) -> bool:
    """Whether the whole question is a catch-up with no window and no subject."""
    text = CATCH_LEAD.sub("", (question or "").strip().lower().replace("\u2019", "'"))
    text = " ".join(re.sub(r"[^a-z' ]", " ", text).replace("'s", "s").replace("'", "").split())
    return bool(text) and len(text) <= 60 and bool(_CATCH_UP.match(text))


#: Names other modules and tests read through this one (a re-export is not an unused import).
__all__ = ['EMBED_FLOOR', 'EXAMPLES', 'MARGIN', 'TRIGRAM_FLOOR', '_EMBED_CACHE', '_EXAMPLE_GRAMS', '_cosine', '_example_grams', '_trigrams', '_vector_cosine', 'guess_kind', 'distance']


noise_asides.bind(sys.modules[__name__])
