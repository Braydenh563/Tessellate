"""What is the user actually asking for? (chat intent routing)

Every chat message used to take the same path: retrieve five notes, then tell
the model to answer "using ONLY the notes provided". For a real question that
is exactly right. For "hey" it is not: the model dutifully answers a greeting
with a summary of your notebook, which is why saying hello felt like being
handed a filing cabinet.

So messages are sorted first, and only the ones that are actually about the
notebook go through retrieval:

- ``smalltalk``, greetings, thanks, goodbyes. Answer as an assistant would.
- ``about_app``, "what can you do?". Answer from what the app can do.
- ``utility``, "what is 12 * 7", "what time is it": worked out, not searched.
- ``act``, "remind me to call Sam on Friday": done, after a card says what.
- ``notes``, everything else: retrieve, and ground the answer in notes.

The classifier is deliberately a heuristic rather than a model call. It runs on
every message, so it has to be instant and predictable; a local model would add
latency to every turn and could itself misfire. Anything it isn't sure about
falls through to ``notes``, which is the behaviour that was there before, the
worst case is the old behaviour, never something worse.
"""

from __future__ import annotations

import re

from tessellate.ai.spelling import KEY_ROWS
from tessellate.core import clock
from tessellate.ai import composer_remark, sentiment
from tessellate.core.lazyre import kept_rx

SMALLTALK = "smalltalk"
ABOUT_APP = "about_app"
#: Something anyone could teach, that no note answers (`general_ask`). Never `classify`'s answer: only a search that
#: kept nothing can say so, and only where a model runs (`api/chat_general.py`).
GENERAL = "general"

#: "Do reminders repeat", "can a note have two categories": how a kind of thing works, which is the app's help, and not a
#: list of the asker's own ("do my reminders repeat") nor a thing to do ("do a reminder to call mum").
_ASKS_THE_KIND = re.compile(
    r"^\W*(?:(?:and|so|but|ok|okay|hey|also) )*(?:do|does|can|could|will) (?P<whose>my |our |any |an? |the )?"
    r"(?:reminders?|notes?|events?|boards?|whiteboards?|mind ?maps?|documents?|goals?|bookmarks?|files?|tags?|categor(?:y|ies)|spaces?|chats?|recordings?|templates?) "
    r"(?:ever |also |automatically |all |only )?(?:repeat|recur|work|save|sync|expire|have|need|support|link|show|make|ring|notify|send|go|get|keep|open|hold|be|update|back|cost|take|use|stay|disappear)\b", re.I)


def asks_of_a_kind(text: str) -> bool:
    """A question of what such things do, whoever's they are: never a thing to do."""
    return bool(_ASKS_THE_KIND.match(text or ""))


def asks_the_kind(text: str) -> bool:
    found = _ASKS_THE_KIND.match(text or "")
    return bool(found) and (found["whose"] or "").strip().lower() not in ("my", "our", "any", "the")
NOTES = "notes"
#: A sum, a conversion, the time, a count of days, a roll of a die: worked out
#: by the app (`ai/utilities.py`, CHAT_PLAN decision 41), never searched for.
UTILITY = "utility"
#: "delete the boiler note", "remind me to call Sam on Friday", "open
#: settings": something to do (`ai/commands.py`, CHAT_PLAN decision 38).
ACT = "act"

# Bare greetings and pleasantries. Matched whole so "hi" routes here but
# "hidden costs of the new plan" does not.
_SMALLTALK_PATTERNS = (
    r"h(?:i|ey|ello|iya|ello+)",
    r"yo|sup|howdy|greetings|salutations",
    r"good (?:morning|afternoon|evening|day|night)",
    r"how(?:'?s| is| are)(?: it going| things| you|you| ya| your day)?",
    r"what'?s up|what'?s good|whats happening",
    r"thanks?(?: you| a lot| so much| a bunch| a million)?|ty|thx|tysm|ta|cheers|nice one|appreciate it|gracias",
    r"(?:ok(?:ay)?|cool|great|awesome|nice|lol|haha|sure|right|yep|yes|no|nope|alright|sweet|dope|amazing|brilliant)",
    r"(?:good ?)?(?:bye|night)|see (?:ya|you)|later|cya|catch ya|peace|farewell",
    r"you'?re welcome|no worries|np|not at all|anytime|my pleasure",
    r"sorry|my bad|apologies|excuse me|whoops",
    r"who are you|introduce yourself|what(?:'?s| is) your name|tell me about yourself",
    r"are you (?:there|awake|ok|okay|alive|real|human|(?:an )?ai|a (?:robot|bot|person|real person))",
    r"nice to meet you|glad to meet you",
    r"(?:(?:tell|say|give) (?:me )?|(?:(?:i(?:'?d| would| want| wanna)?|can i|let me) )?(?:(?:really )?(?:love|like) )?(?:to )?hear )(?:(?:a|another|some|one of your) (?:good |funny |silly |bad )?jokes?|something funny)(?: (?:about|on|regarding) [a-z][a-z '-]{0,30})?"
    r"|make me laugh|(?:do you )?know any (?:good )?jokes",
    #: Closers and reactions that are whole turns (stress run 2026-10-30:
    #: "That helped, thank you", "bye for now", "Sorry, wrong chat" were
    #: searched for and answered with a note).
    r"that (?:helped|helps|works|worked|did it|was (?:helpful|useful|great|perfect)|is (?:helpful|useful|great|perfect))",
    r"(?:that'?s|thats|that is) (?:all|it|great|perfect|helpful|fine|good|enough|fair)(?: for now| thanks?)?",
    r"(?:you'?re|ur|you are) (?:a |an |the )?(?:lifesaver|life saver|legend|star|gem|hero|best|amazing|awesome|great|brilliant)",
    r"(?:let'?s|lets) (?:leave it|stop|call it a day|wrap up|end)(?: (?:there|here|for now|for today))?",
    r"(?:bye|done|all done|all good|got it|fair enough|makes sense|perfect|lmao|for now|wrong chat|(?:actually,? |oh,? |ah,? )?never ?mind|nvm|forget it|scrap that|ignore that)",
    r"idk|i dunno|dunno|i do not know|i don'?t know|not sure|i'?m not sure|no clue",
    r"(?:can|could) you keep (?:things|it|answers|replies) (?:brief|short)|keep it (?:brief|short)",
    r"(?:please )?use (?:normal |plain )?sentence case",
)

# "What can you do?", questions about the assistant rather than the notebook.
_ABOUT_APP_PATTERNS = (
    r"what (?:else )?can (?:you|this|the app|tessellate|memorymap) (?:do|(?:show|tell|give|offer)(?: me)?)",
    r"what (?:are|do) (?:you|your) (?:capable of|abilities|features|tools|powers|limits|limitations)",
    r"what (?:tools|features|skills|commands|actions) (?:do|can) you (?:have|use|offer|run|execute)",
    r"what are you able to do|how can you help(?: me)?",
    r"how (?:do|does) (?:this|the app|tessellate|memorymap|you) work",
    r"(?:show|list|tell) me (?:your|the|what) (?:tools|features|commands|skills|capabilities)",
    r"what (?:should|can) i (?:ask|tell you|say)(?: you)?",
    r"(?:help me|how to) get started|how do i (?:start|use this|navigate)",
    r"what are you(?: for)?|why do you exist|what is your purpose",
    r"who made you|who created you",
    #: The app itself, asked about (engine probe, 2026-10-10): how to change a
    #: setting, where a control is, what the app is, what changed in it.
    r"how (?:do|can|would) i (?:change|turn (?:on|off)|switch|enable|disable|set(?: up)?|use|find|open|export|import|back ?up|"
    r"reset|sync|install|update|lock|unlock|share|print) .{0,40}\b(?:theme|dark mode|light mode|settings?|export|backup|"
    r"password|shortcuts?|sidebar|font|language|model|the app|tessellate|memorymap|graph(?: view)?|tabs?|buttons?|account|vault|"
    r"recovery key|notifications?|phone|another computer|data)\b",
    r"where (?:is|are|do i find|can i find) (?:the |my )?.{0,40}\b(?:button|setting|settings|menu|tab|panel|option|toggle|switch)\b",
    r"what(?:'s| is) (?:tessellate|memorymap|memory map|this app|atlas)",
    #: "do I need a model" asks the Models help, not the notes that hold the word (L-chat-1653).
    r"do i (?:need|have to (?:have|use|install)) (?:a |an |the )?(?:model|ai|llm|ai model|local model)(?: to (?:use|run|ask|chat)(?: this| the app| tessellate)?)?",
    r"(?:can|could) you help(?: me)?(?: with)?",
    r"what (?:kinds?|sorts?|types?) of (?:stuff|things|questions|tasks|jobs) (?:can|could|do|will) you (?:help(?: me)? with|do|answer|handle)",
    r"help",
    r"what(?:'s| is) new(?: in (?:the app|tessellate|memorymap|this version))?",
    #: A hosted model asked about by name (audit 1028 E32): the Models help,
    #: not a search of the notes for "use ChatGPT".
    r"(?:can|could|do|does|will) (?:i|you|it|this|tessellate|the app) (?:use|connect(?: to)?|work with|run|support|talk to|plug into) "
    r"(?:a |an |my |the )?(?:chatgpt|openai|gpt[\w.-]*|claude|gemini|copilot|(?:hosted|cloud|online|different|other|another|bigger) (?:ai|model|llm))\b.{0,30}",
)

# Words that mean the message really is about the notebook, even when it is
# short or opens with a greeting. These win over the smalltalk patterns.
_NOTE_WORDS = re.compile(
    r"\b(note|notes|entry|entries|wrote|written|saved|capture[ds]?|remember(?:ed)?|"
    r"remind(?:er|ers)?|tag|tags|categor(?:y|ies)|notebook|search|find|summar(?:y|ise|ize)|"
    r"digest|todo|task|list|graph|journal|log|brainstorm|idea|ideas|knowledge|docs|"
    r"project|projects|plan|plans|schedule|events|meeting|meetings|draft|drafts|writing|"
    r"document|documents|thoughts|think|thinking|insight|insights)\b",
    re.IGNORECASE,
)


#: Four or more keys in a row of the keyboard, the whole message one word
#: ("asdfgh", "qwerty", "jkl;"): no real word holds a run of four neighbours.
#: Two linear tests, not one `\w*(...)\w*` (quadratic on "000...", CodeQL).
_ONE_WORD = re.compile(r"\w+")
_MASH = re.compile(r"asdf|sdfg|dfgh|fghj|ghjk|hjkl|qwer|wert|erty|rtyu|tyui|yuio|uiop|zxcv|xcvb|cvbn|vbnm|fdsa|lkjh|poiu|rewq")


def _normalise(text: str) -> str:
    """Lowercase, strip punctuation and filler, collapse whitespace."""
    from tessellate.ai import question_noise

    #: "yooooo" is "yo" before anything is matched (INBOX 1459).
    cleaned = question_noise.destretch((text or "").strip()).lower()
    cleaned = re.sub(r"[^\w\s']", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    # Leading filler ("so hey", "um hi") shouldn't stop a greeting matching.
    return re.sub(r"^(?:so|um+|uh+|well|hmm+|ah+|oh)\s+", "", cleaned)


def _matches_any(text: str, patterns: tuple[str, ...]) -> bool:
    """True if the whole message is one of these phrases, allowing a
    trailing name or address ("hey there", "hi mate")."""
    tail = r"(?:\s+(?:there|mate|buddy|friend|again|assistant|tessellate|memorymap|bot))*"
    return any(kept_rx(rf"{pattern}{tail}").fullmatch(text) for pattern in patterns)


def _social_run(text: str) -> bool:
    """True when the whole message is two or three pleasantries in a row
    ("that helped thank you", "sweet that's all", "sorry wrong chat")."""
    words = text.split()
    if len(words) > 8:
        return False
    one = "(?:" + "|".join(_SMALLTALK_PATTERNS) + ")"
    return bool(re.fullmatch(rf"{one}(?:\s+(?:and\s+)?{one}){{1,2}}(?:\s+(?:mate|lol|haha))?", text))


#: How to use the app, asked with a note word in it ("how do i export my
#: notes", "why is the chat so slow", "how do i tag a note", "how do i make a
#: mind map"): the Guide's, never a notes search (the Chromium after-run,
#: 2026-10-11; the bug sweep, 2026-10-12).
#: A request for the app in any frame: "how do I ...", "can I ...", "I want to
#: ...", "help me ..." (INBOX 1649: "I want to edit a note" was searched for).
_REQUEST_FRAME = (
    r"(?:how (?:do|can|could|would|should) i|how to|(?:can|could|may) i|i (?:want|need|have|wanna|would like|'d like|'ld like) to"
    r"|i wanna|i'd like to|i would like to|help me(?: to)?|is it possible to|is there a way to|let me|show me how to"
    r"|tell me how to|what(?:'s| is) the way to)"
)
#: What an app verb takes: a generic thing, never one named note ("my pasta
#: note", "the note about pasta" stay notes questions and acts).
_GENERIC_THING = (
    r"(?:(?:on|in|to|with|into)\s+)?(?:(?:a|an|some|two|another|new|the|my|this)\s+){0,2}(?:new\s+)?(?:notes?|documents?|docs?|tags?|mind ?maps?|white ?boards?"
    r"|reminders?|categor(?:y|ies)|folders?)\b"
)
#: The request must end on the generic thing (optionally "to/in a note"), so a
#: relative clause, a purpose or a named target ("I wrote on Rome", "to plan a
#: trip", "to the pasta note", "to Rome") keeps it a notes question.
_NOT_NAMED = (
    r"(?:\s+(?:to|on|in|into|with)\s+(?:(?:a|an|this|the|my|another|new)\s+){1,2}"
    r"(?:notes?|documents?|docs?|mind ?maps?|white ?boards?|folders?)\b)?(?:\s+(?:for me|please|now))?\s*[.?!]*$"
)
_APP_VERBS = (
    "add|set|make|create|use|remove|delete|edit|rename|merge|draw|start|open|change|write|move|share|export|copy|duplicate|format"
    "|lock|unlock|hide|unhide|archive|unarchive|sort|undo|restore|pin|unpin|link|unlink|star|unstar|colou?r|tag|untag|split|print"
    "|favou?rite|bookmark|attach|rewrite|update|clear|reorder|organi[sz]e|file|save|trash|turn off|turn on|enable|disable"
)
_APP_FIRST = re.compile(
    rf"^{_REQUEST_FRAME} (?:export|import|back ?up|sync|install|print|restore|encrypt)\b(?!\s+(?:the |my |a )?\w+ note\b)"
    rf"|^{_REQUEST_FRAME} (?:un)?tag\b(?!\s+(?:the|my) \w+ note)"
    rf"|^{_REQUEST_FRAME} (?:{_APP_VERBS}) {_GENERIC_THING}{_NOT_NAMED}"
    r"|^why (?:is|does) (?:the )?(?:app|chat|search|graph|atlas|tessellate|this|it) (?:so |really |very )?(?:slow|laggy|sluggish|lag)\b"
)
_FRAME_RE = re.compile(rf"^{_REQUEST_FRAME}\s+", re.IGNORECASE)


def request_core(message: str) -> str:
    """"I want to edit a note" as "how do I edit a note": the request frame
    swapped for the one the Guide's lookup reads, so every frame finds the same
    topic and sentence (INBOX 1649)."""
    text = message.strip()
    if _FRAME_RE.match(text) and not re.match(r"how ", text, re.IGNORECASE):
        return _FRAME_RE.sub("how do I ", text, count=1)
    return message


def _about_app_first(message: str, text: str) -> bool:
    from tessellate.ai import capability

    return bool(_APP_FIRST.search(text)) or capability.asks(message)


def classify(message: str) -> str:
    """Route one chat message. Falls back to ``notes`` whenever unsure.

    A message that falls through to ``notes`` is read once more as the typo
    repair reads it, and a question about the app or small talk in that
    reading wins (C15, the owner: "Wat cna u do??" was understood as "what can
    you do" and then answered with note citations). Only those two routes are
    taken from the repaired text, so a misspelt name never leaves the notes.
    """
    from tessellate.ai import question_noise

    #: "errrmmm. hi" is "hi": filler is read past, never searched (INBOX 1485).
    message = question_noise.drop_filler(message)
    routed = _classify(message)
    if routed != NOTES:
        return routed
    fixed = question_noise.repair(question_noise.tidy(message))
    if fixed != message:
        again = _classify(fixed)
        if again in (ABOUT_APP, SMALLTALK):
            return again
    return routed


def _is_act(message: str) -> bool:

    from tessellate.ai import act_registry, two_acts

    #: "... and pin it" after a first act: the sentence is read by its first act, the second is named back.
    two = two_acts.split(message)
    if two and two_acts.points_back(two[1]):
        message = two[0]
    # `commands` registers the typed reader when it loads, and the chat route
    # loads it (through the agent) before any question is classified. Naming it
    # here would make intent, agent and commands one import cycle.
    act = act_registry.typed_reader(message, clock.wall())
    #: "summarise note 12" names its note, so it stays an act that reads that note (L-chat-29);
    #: "summarise my gym notes" is a look-up, which Ask and the composer answer.
    return bool((act and (act["intent"] != "summarise" or act.get("note_id") is not None)) or act_registry.app_verb(message))


#: Words that may follow a question about the app without making it about
#: something else ("how does this work exactly").
_APP_TAIL = r"(?:\s+(?:there|mate|buddy|friend|again|assistant|tessellate|memorymap|bot|exactly|then|please|now|here|for me|today))*"


def _reads_as_app_question(text: str) -> bool:
    """The whole message, or its end after a greeting ("hey, what can you
    do"). Never a phrase inside a notes question: "how can I help Jake move"
    and "did Sam help with the garden" are about Jake and Sam (2026-10-30
    sweep), and "what should I ask the dentist" about the dentist."""
    return _matches_any(text, _ABOUT_APP_PATTERNS) or any(
        kept_rx(rf"\b(?:{pattern}){_APP_TAIL}$").search(text) for pattern in _ABOUT_APP_PATTERNS
    )


_WHAT_DO_YOU_DO = re.compile(r"^(?:so )?what (?:do|does) (?:you|u|atlas) (?:actually |really )?do$")


def _social_intent(text: str) -> str:
    #: "what do you do??" reads as a social line too; it asks what the app can do (L-chat-683), so it gets the tour.
    return ABOUT_APP if _WHAT_DO_YOU_DO.match(text) else SMALLTALK


def _is_social(message: str) -> bool:
    """Small talk, unless it holds a request: "translate thank you to japanese" is one (L-chat-948)."""
    from tessellate.ai import question_noise, utilities

    return bool(question_noise.social_kind(message)) and utilities.kind_of(message) not in ("translate", "generate")


def _classify(message: str) -> str:
    text = _normalise(message)
    if not text:
        return SMALLTALK

    # "ty", "lol", "ok thx", "hahaha", an emoji alone: small talk typed the
    # way people type it (INBOX 741), answered as such, never searched for.

    if _is_social(message):
        return _social_intent(text)

    #: "can you search the web?" asks about Atlas (CHAT_PLAN decision 65):
    #: before the acts and the note words, which read "search" as a search.
    if _about_app_first(message, text):
        return ABOUT_APP

    from tessellate.ai import utilities

    kind = utilities.kind_of(message)
    if kind and kind != "until_note":
        return UTILITY

    if _is_act(message):
        return ACT

    #: A key-mash ("asdfgh"): asked what was meant, never searched for.
    if is_mash(message) or is_test(message):
        return SMALLTALK

    #: "Its been really hot today", "ugh work": a remark to talk back to,
    #: never a search (INBOX 1749).
    if composer_remark.is_remark(message):
        return SMALLTALK

    # "hey, what did I write about pasta" is a question wearing a greeting.
    if _NOTE_WORDS.search(text):
        return NOTES

    if _reads_as_app_question(text):
        return ABOUT_APP

    if _matches_any(text, _SMALLTALK_PATTERNS) or _social_run(text):
        return SMALLTALK

    return SMALLTALK if _feeling(message, text) else NOTES


#: A message with a request word anywhere is searched however it feels ("what
#: was my worst day", "Lisbon or Atlas, which is better"), and so is one that
#: points at a subject ("that thing about sleeping better").
_ASKS = frozenset("what which who when where why how show find list summarise summarize tell give open notes about".split())


def _feeling(message: str, text: str) -> bool:
    """A short remark that is clearly glad or upset and asks for nothing: talked
    back to, not searched (VADER, L-chat-394). Only a sentence shaped like a
    remark is read (`sentiment.remark_band`, L-world-class-930)."""
    words = text.split()
    if "?" in message or len(words) > 8 or not _ASKS.isdisjoint(words):
        return False
    return sentiment.remark_band(message) != "neu"


_ROW_RUNS = frozenset(
    run for row in KEY_ROWS for i in range(len(row) - 2) for run in (row[i : i + 3], row[i : i + 3][::-1])
)
_REPEAT = re.compile(r"(.)\1{3,}|(.{1,3})\2{2,}")


def _laughs(word: str) -> bool:
    """"hahaha", "lolol", "kekeke", "xd": laughter, not keys pressed at random.
    String operations only: a pattern with nested repeats is polynomial on a
    long run of one letter (CodeQL)."""
    left = word
    for unit in ("ha", "he", "ho", "hi", "ah", "eh", "oh", "lo", "ke", "ya", "ye"):
        left = left.replace(unit, "")
    if not left:
        return True
    letters = set(word)
    return (
        (letters <= {"l", "o"} and word[0] == word[-1] == "l")
        or (letters <= {"k", "e"} and word[0] == word[-1] == "k")
        or (letters <= {"x", "d"} and word[0] == "x")
    )


def _mash_word(word: str) -> bool:
    """One token that is keys pressed at random, not a word and not a name:
    a run of neighbouring keys in a word with few vowels, a letter or a short
    unit repeated, or no vowel at all. A word the dictionary holds ("rhythms")
    is never one (`spelling.is_word`)."""
    from tessellate.ai import spelling

    if len(word) < 4 or not word.isalpha() or spelling.is_word(word) or _laughs(word):
        return False
    #: The tests below read Latin letters ("no vowel at all"): a word in kana,
    #: Han, Hangul, Cyrillic or Greek has none of a, e, i, o, u and is not a mash
    #: (audit 1031 N43: "ゴルフについて何を書いた" was answered "I couldn't make that out").
    if any(ord(c) > 0x24F for c in word):
        return False
    vowels = sum(c in "aeiou" for c in word) / len(word)
    if _REPEAT.search(word[:40]):
        return True
    if any(word[i : i + 3] in _ROW_RUNS for i in range(len(word) - 2)) and vowels <= 0.34:
        return True
    return vowels == 0 and "y" not in word


def is_mash(message: str) -> bool:
    """Keys pressed at random ("asdfgh", "asdkjhfgs", "jkjkjkjk", "kjhgf lkjh"):
    small talk to `classify`, nothing at all to a reading, and never a name the
    person is calling the assistant (`vocative`)."""
    text = _normalise(message)
    if _ONE_WORD.fullmatch(text) and _MASH.search(text):
        return True
    words = text.split()
    return 0 < len(words) <= 4 and all(_mash_word(w) for w in words)


#: "test", "testing 123", "is this thing on", "hello world": a message sent to
#: see whether the app answers. Not "test" inside a question about notes.
_TEST = re.compile(
    r"(?:test(?:ing|s|ed)?(?: (?:test(?:ing)?|message|note|only|please|one|two|three|\d+))*"
    r"|(?:is )?(?:this|it) (?:thing |mic |app )?(?:on|working|live)"
    r"|hello world|can you hear me|anyone (?:there|home)|1 2 3|one two three|check(?:ing)?(?: (?:1 2|one two))?)",
)


#: What may come before a ping without making it a question: "hi test
#: test", "hey, is this working", "ok just testing" (INBOX 1485), "second test", "this is a test".
_PING_LEAD = re.compile(r"^(?:(?:hi|hey|hello|hiya|yo|sup|ok|okay|so|just|only|again|another|quick|a|this is|it is|it's|its|one more|little|small|second|third|fourth|fifth|\d(?:nd|rd|th)) )+")


def is_test(message: str) -> bool:
    """A message sent to see whether the app answers (`_TEST`), after any
    filler ("errrmmm") and greeting ("hi test test"): a ping, never a
    search for "test" (INBOX 1485)."""
    from tessellate.ai import question_noise

    text = _normalise(question_noise.drop_filler(message or ""))
    if not text or len(text) > 40:
        return False
    return bool(_TEST.fullmatch(text) or _TEST.fullmatch(_PING_LEAD.sub("", text)))


def needs_retrieval(intent: str) -> bool:
    """Only note questions are worth searching the notebook for."""
    return intent == NOTES
