"""Which tools a request plausibly needs, decided by reading the words.

The same shape as `entry/timewords.py`, and for the same reasons: regular
expressions and arithmetic, no model call, deterministic, and testable line by
line. A model call to decide what to send a model is a round trip that costs
more than it saves, and a rule you can read is a rule you can argue with.

**This advises; it never decides.** Nothing here can stop the model calling a
tool. `tools.CORE_TOOLS` is always offered whatever this returns, a request
this cannot read gets the whole toolbox rather than a guess, and a tool left
out because no cue fired still runs if the model asks for it. What it changes
is only what is *put in front of* the model, which on a small window is the
difference between the notes fitting and not.

Why it replaced plain substring matching
----------------------------------------
The rule used to be ``cue in text`` over the lowercased message. Measured
against ten ordinary questions, seven picked up tools that had nothing to do
with what was asked:

    "what did I write about my vintage camera?"   -> the tag tools
    "what are the advantages of this approach?"   -> the tag tools
    "notes about blinking lights"                 -> the link/graph tools
    "did I file anything under profile settings?" -> the category tools
    "notes about my drafting table"               -> the document tools

``tag`` inside *vintage* and *advantages*, ``link`` inside *blinking*,
``file `` inside *profile *, ``draft`` inside *drafting*. Each one dragged
three to five schemas, one to two thousand characters, into the prompt of a
model that may only have four thousand tokens in total, and worse, put a
delete_tag in front of a model that was asked about a camera.

Matching on word boundaries removes that entire class. The rest of this module
is the two things that became possible once matching was reliable enough to
build on: scoring, so the *best* groups can be kept when not all of them fit,
and separating a question about a capability from a request to use it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

from tessellate.core.lazyre import lazy_compile

#: A cue that is a whole phrase ("mind map", "path between") is worth more than
#: a single word: phrases are almost never accidental, where a lone word can be
#: about anything. This is what lets "whiteboard" outrank a bare "board" when
#: both fire and only one group fits.
PHRASE_WEIGHT = 1.0
WORD_WEIGHT = 0.6

#: One cue is enough. The score **ranks**; it does not gate.
#:
#: This started life at 1.0, a threshold a single word could not clear, and
#: that was a straightforward mistake, caught by running it: "tag all my gym
#: notes as fitness" scored 0.6 and was offered no tag tools at all, and "tidy
#: up my notebook" stopped counting as a broad request. Trading a false
#: positive for a false negative is a bad trade here and always will be: an
#: unnecessary schema costs a few hundred characters, while a missing one
#: costs the user the thing they asked for, and looks like the app is broken.
#:
#: The false positives this module exists to remove are removed by matching on
#: word boundaries, which is a correctness fix. Ranking is what the scores are
#: for: when not every group fits the window, take the ones the sentence
#: argued for hardest rather than the ones that sort first in the table.
SCORE_THRESHOLD = WORD_WEIGHT

#: Markers that turn a sentence into a request no matter what verb follows.
#:
#: Deliberately NOT a list of action verbs. That is what this was first, and it
#: was wrong in a way only running it showed: after stripping the question
#: opener from "how do I tag a note?", what is left is "tag a note", so a verb
#: list marked the sentence an instruction on the strength of the very word
#: naming the capability being asked about, and every question about tagging,
#: linking or deleting was read as a request to do it. The verb after "how do
#: I" is always the capability; it can never be the signal.
#:
#: What genuinely distinguishes "what's the best way to do this, please tag
#: them all" from "how do I tag a note?" is the asking, not the verb.
_INSTRUCTION_MARKER = lazy_compile(
    r"\b(?:please|can you|could you|would you|i want|i'd like|i would like|"
    r"i need you|go ahead|for me|do it|do that)\b",
    re.I,
)

#: "How do I tag a note?", "what does the link tool do?", these name a
#: capability while asking *about* it. Offering the write tools for them is how
#: a small model ends up tagging something in the middle of answering a
#: question about tagging.
_ASKING_ABOUT = lazy_compile(
    r"^\s*(?:how (?:do|does|can|would|should) (?:i|you|it)\b"
    r"|what (?:is|are|does|do)\b"
    r"|what's\b"
    r"|why (?:do|does|is|are|can)\b"
    r"|can (?:i|you) explain\b"
    r"|explain\b"
    r"|tell me (?:about|how|what|why)\b"
    r"|is (?:there|it) (?:a |any )?(?:way|possible)\b)",
    re.I,
)

#: The wh-words a question opens on, for the compound shape below.
_WH = r"(?:what|which|who|whom|whose|when|where|how (?:many|much))"

#: "What tags and what categories am I using?": two wh-clauses joined by a
#: conjunction, one sentence, one question mark at its end. `_ASKING_ABOUT`
#: reads "what is/are/does" and misses it, and then the tag group and the
#: category group cued `tag_note` and `create_category` (H4: a 3B opened with
#: `tag_note`). Anchored on the whole message, so "Which note is about my
#: dentist? Pin it" (a question with a job after it) and "what tags do I use
#: and tag these" (no second wh-clause) do not match.
_COMPOUND_QUESTION = lazy_compile(
    r"^\s*" + _WH + r"\b[^?]*?(?:,|\band\b|\bor\b|\balso\b)\s+" + _WH + r"\b[^?]*\?\s*$",
    re.I,
)


@dataclass(frozen=True)
class Focus:
    """What the words said, and why, the whole result of one reading.

    ``tools`` is the answer callers want. Everything else is the reasoning, so
    a log line can say *why* a tool was offered and a test can assert on the
    cue rather than on the outcome.
    """

    #: The tool names worth offering, or None meaning "everything", a request
    #: too broad to narrow safely.
    tools: list[str] | None
    #: (group index, score), best first. Empty when nothing scored.
    ranked: list[tuple[int, float]] = field(default_factory=list)
    #: The cue strings that actually fired, for the log.
    cues: list[str] = field(default_factory=list)
    #: True when the message was a "do something about my notebook" with no
    #: object: the case that genuinely needs the whole toolbox.
    broad: bool = False
    #: True when the message asks *about* a capability rather than for it.
    #: Callers use this to hold back the write tools, not to drop the group.
    asking_about: bool = False
    #: True when the subject had to be taken from the previous exchange.
    followed_through: bool = False

    def explain(self) -> str:
        """One line for the agent log, so "why was delete_tag offered?" is
        answerable from the log rather than by re-deriving it."""
        if self.broad:
            return "focus: broad request, offering everything"
        if self.tools is None:
            return "focus: unreadable, offering everything"
        bits = [f"{len(self.tools)} tools"]
        if self.cues:
            bits.append("cues=" + ",".join(self.cues[:6]))
        if self.asking_about:
            bits.append("asking-about (writes held back)")
        if self.followed_through:
            bits.append("subject from previous turn")
        return "focus: " + " ".join(bits)


#: Endings a cue may carry and still be the same cue. "documents" is the
#: document group; "tagging", "tagged" and "tags" are all the tag group.
#:
#: This is the half of word-boundary matching that is easy to forget, and it
#: was: the first version anchored both ends, so `\bdocument\b` did not match
#: "documents" and the question "what's in my documents about the lease?" was
#: offered no document tools at all. Substring matching got that one right by
#: accident, which is exactly why a change like this has to be run against real
#: sentences rather than reasoned about.
#:
#: Spelled out rather than `\w{0,4}`: a wildcard tail turns the three-letter
#: cues into prefixes, and "doc" would then match "doctor" and "docker". The
#: consonant-doubled forms (ged/ging, ned/ning, ...) are here because "tag",
#: "pin" and "link" all double before an ending, and those three are among the
#: most-used cues in the table.
_INFLECTION = (
    r"(?:s|es|ed|d|ing|ings|ged|ging|ned|ning|red|ring|ped|ping|ked|king)?"
)


@lru_cache(maxsize=256)
def _compile(cues: tuple[str, ...]) -> tuple[tuple[re.Pattern[str], str, float], ...]:
    """Cue strings into anchored patterns, once per cue table (cached: the
    tables are constants, and rebuilding them cost 13 ms a chat turn, L-world-class-185).

    A cue containing a space is matched as a phrase and weighted higher; a
    single word is matched on both boundaries. `re.escape` throughout, because
    these are literals from a table, not patterns, one of them is "draw.io",
    whose dot would otherwise match "drawnio" and anything else.
    """
    out = []
    for cue in cues:
        cue = cue.strip()
        if not cue:
            continue
        weight = PHRASE_WEIGHT if " " in cue else WORD_WEIGHT
        # \b does not fire next to a non-word character, so a cue that ends in
        # one ("draw.io", "o'clock") gets a lookahead instead of a boundary.
        head = r"\b" if cue[0].isalnum() else r"(?<!\w)"
        if cue[-1].isalpha():
            # A word that can be inflected. The leading \b is what does the
            # real work, it is why "tag" no longer matches "vintage", and the
            # ending only has to let the same word through in another number or
            # tense.
            tail = _INFLECTION + r"\b"
        elif cue[-1].isalnum():
            tail = r"\b"
        else:
            # "draw.io", "o'clock": \b does not fire beside a non-word
            # character, so ask for "not followed by more word" instead.
            tail = r"(?!\w)"
        out.append((re.compile(head + re.escape(cue) + tail, re.I), cue, weight))
    return tuple(out)


def score_groups(
    text: str, groups: list[tuple[tuple[str, ...], tuple[str, ...]]]
) -> tuple[list[tuple[int, float]], list[str]]:
    """(ranked (index, score) pairs above the threshold, the cues that fired).

    Ranked so a caller with room for two groups can take the two that the
    sentence actually argued for, rather than the two that happen to come first
    in the table.
    """
    scored: list[tuple[int, float]] = []
    fired: list[str] = []
    for index, (_names, cues) in enumerate(groups):
        total = 0.0
        for pattern, cue, weight in _compile(cues):
            if pattern.search(text):
                total += weight
                fired.append(cue)
        if total >= SCORE_THRESHOLD:
            scored.append((index, total))
    scored.sort(key=lambda pair: (-pair[1], pair[0]))
    return scored, fired


def looks_like_a_question_about(text: str) -> bool:
    """Is this asking *about* a capability rather than asking for it?

    "How do I tag a note?" names tagging and wants an explanation. "Tag this
    note" names tagging and wants it tagged. The difference matters most on
    small models, which are the quickest to reach for a tool simply because it
    was in front of them.

    An imperative anywhere in the sentence wins: "what's the best way to do
    this: please tag them all" opens as a question and ends as an instruction.
    """
    text = (text or "").strip()
    if not text:
        return False
    if not (_ASKING_ABOUT.match(text) or _COMPOUND_QUESTION.match(text)):
        return False
    # The question opener is only half of it. A sentence that also *asks* for
    # something is a request with a question-shaped preamble. Searched over the
    # whole message rather than what follows the opener: "can you explain how
    # to tag, and tag these for me" carries its marker at the end.
    return not _INSTRUCTION_MARKER.search(text)


#: Asked for the web in so many words, anywhere in the turn: "hey can u pls
#: search the web for ..." was answered from two unrelated notes (owner,
#: 2026-10-12), because a note matched and the web was only the fallback.
_ASKS_WEB = lazy_compile(
    r"\b(?:search|look(?: it)? up|google|check)\b.{0,12}?\b(?:the )?(?:web|internet|online)\b|\bsearch up\b|\bweb search\b|\bon the (?:web|internet)\b"
    # "google" as a verb, never the company a note names: followed by "it" or a question word (L-chat-826).
    r"|\bgoogle (?:it|that|this|for|who|what|when|where|why|how|which|whether|if)\b",
    re.I,
)


#: The rest of the browser tools earn their schema only when the turn is about a page.
_BROWSING = lazy_compile(r"\b(?:browse|browser|web ?page|website|this page|the page|that page|follow (?:the|that|a) [\w' -]{0,40}?link|open page|go back|find .{1,30} on (?:the|that|this) page)\b|https?://", re.I)


def web_tools_for(question: str) -> list[str]:
    """The web tools a turn is handed: search, read and open always, the rest of the browser when it is about a page."""
    more = ["browser_read", "browser_follow", "browser_find", "browser_back"] if _BROWSING.search(question or "") else []
    return ["web_search", "read_url", "browser_open", *more]


def asks_web(question: str) -> bool:
    return bool(_ASKS_WEB.search(question or ""))


#: Plan mode's own sentence (`PLAN_PREFIX`, frontend/js/wiring.js): the request
#: names the tool, so a small model must be handed it (owner, 2026-10-17).
_PLAN_MODE_CUE = lazy_compile(r"\bcall make_plan\b", re.IGNORECASE)


_PLAN_SENTENCE = lazy_compile(r"\s*\bPlan this before you do any of it\.\s+Call make_plan with the goal and the\s+steps, then carry the plan out\.")


def without_plan_sentence(text: str) -> str:
    """The user's own words. Plan mode's sentence is for the model: read as part of the request, it was offered as the
    note's new text (L-chat-876)."""
    cut = _PLAN_SENTENCE.sub("", text)
    return text if cut == text else cut.strip() or text  # an untouched paste keeps its blanks


def asks_for_plan(question: str) -> bool:
    return named_move(question) == "make_plan"


def named_tools(question: str) -> set[str]:
    """The tools a forced first round is narrowed to: the web pair for a web ask, else the named move, else none."""
    move = named_move(question)
    if asks_web(question) and not (move or "").startswith("browser_"):  # "look for it on the web page I have open" is that page
        return {"web_search", "read_url"}
    return {move} if move else set()


#: "Ask me which category" asks for the question card itself.
_ASKS_ME = lazy_compile(r"(?:^|[.!?]\s+)(?:please\s+)?ask me\s+(?:which|what|whether|before|if)\b", re.IGNORECASE)
#: A message that lists several jobs: "do three things: ...", "first ..., then tag ...".
_SEVERAL_JOBS = lazy_compile(
    r"\bdo (?:these |the following )?(?:two|three|four|five|six|[2-6]) (?:things|jobs|tasks)\s*:"
    r"|^\s*first(?:ly)?\b(?=[^?]*$)[^?]*\bthen\s+(?:tag|pin|unpin|remind|make|create|add|move|file|link|delete|rename|set|edit|archive)\b",
    re.IGNORECASE,
)


#: "Open note 9999": the number is the call's whole argument.
_NOTE_NUMBER = lazy_compile(r"^\s*(?:please\s+|can you\s+)?(?:open|read|get|fetch|show(?:\s+me)?|look at)\s+(?:my\s+)?note\s+(?:number\s+|no\.?\s*|id\s+)?#?\d+\b", re.IGNORECASE)
#: "If it is not there, ..." and "otherwise, ...": what to do when the note asked for is missing.
_OR_ELSE = lazy_compile(
    r"\bif (?:it|that|that one|there|the note|this)\b(?:(?:\s+(?:is|does|can))?(?:n['’]?t|\s+not?)\b|(?:['’]s|\s+is) (?:not?|gone|missing)\b)[^,.;]{0,30}?(?:,\s*(?:then\s+)?|\s+then\s+|\s+(?=(?:tell|show|find|open|read|get|say|give|look)\b))(?P<rest>.+)"
    r"|[,.;]\s*(?:otherwise|or else|failing that),?\s+(?P<other>.+)",
    re.IGNORECASE | re.DOTALL,
)
#: A web address as it is typed, its trailing stop included.
WEB_ADDRESS = r"(?:https?://|www\.)[^\s<>\"“”]+"
#: "Open https://..." and "on the page you have open, find ...": a 7B said there was no page (L-general-720).
OPENS_ADDRESS = lazy_compile(r"^\s*(?:please\s+|can you\s+|could you\s+)?(?:open(?: up)?|go to|visit|load|pull up|bring up)\s+" + WEB_ADDRESS, re.IGNORECASE)
_ON_OPEN_PAGE = lazy_compile(
    r"\b(?:on|in|within)\s+(?:the|this|that|my)\s+(?:open\s+(?:web ?)?page|(?:web ?)?page\s+(?:(?:that|which)(?:'s| is)\s+|(?:you|i)(?: have|'ve(?: got)?)\s+)?(?:open\b|in the (?:browser|web panel)))",
    re.IGNORECASE,
)
_LOOKS_FOR = lazy_compile(r"\b(?:find|look for|search for|locate|where)\b", re.IGNORECASE)


def _browser_move(text: str) -> str | None:
    if OPENS_ADDRESS.search(text):
        return "browser_open"
    return "browser_find" if _ON_OPEN_PAGE.search(text) and _LOOKS_FOR.search(text) else None


def or_else(question: str) -> str:
    """What a request for a note by its number wants when that note is missing: "open note 9999. If it is not there, tell
    me what the plumber note says" gives its second half; "" when it has none."""
    text = (question or "").strip()
    found = _OR_ELSE.search(text) if _NOTE_NUMBER.search(text) else None
    return (found["rest"] or found["other"]).strip(" .!?") if found else ""


def named_move(question: str) -> str | None:
    """The one tool a request calls for in so many words, or None: `ask_user` ("ask me which"), `make_plan` (several
    jobs listed), `get_note` (a note by its number, which a 1.5B said it would open and did not) or `calculate` (a sum, conversion or date count the
    app can work out). A 7B was offered all three and reached for none (L-chat-1904), so the small-model turn offers the
    named one and requires it on its first round."""
    text = (question or "").strip()
    if not text:
        return None
    if _PLAN_MODE_CUE.search(text):
        return "make_plan"
    if _ASKS_ME.search(text):
        return "ask_user"
    if _SEVERAL_JOBS.search(text):
        return "make_plan"
    if _NOTE_NUMBER.search(text):
        return "get_note"
    if browser := _browser_move(text):
        return browser
    from tessellate.ai import utilities
    from tessellate.core import deps
    from tessellate.core.config import user_now

    parts = utilities.answer(text[:300], user_now(deps.peek_config()))
    return "calculate" if parts and any(kind == "computed" for kind, _ in parts) else None


#: The words that name a doing ("made", "edited", "binned", "done") and an edit-history ask live here, in a leaf,
#: so the part splitter (`composer_long`) and the records reader (`composer_query`) read them with no import cycle.
#: The doing verbs, by what they ask for. "work on" and "do" are every kind of
#: change; "write", "save" and "jot" stay with the notes recall, which reads
#: what the notes say.
_VERBS = (
    ("made", r"make|made|create[ds]?|created|add(?:ed)?|start(?:ed)?|set up|build|built"),
    ("edited", r"edit(?:ed)?|change[ds]?|changed|update[ds]?|updated|touch(?:ed)?|tweak(?:ed)?|revise[ds]?|revised"),
    ("binned", r"delete[ds]?|deleted|remove[ds]?|removed|bin(?:ned)?|trash(?:ed)?|thr(?:e|o)w (?:away|out)|thrown (?:away|out)|get rid of|got rid of"),
    ("done", r"finish(?:ed)?|complete[ds]?|completed|get done|got done"),
    ("all", r"do|did|done|doing|get up to|got up to|been up to|up to|work(?:ed)? on|working on|been working on|been doing|activity|history|happen(?:ed)?|use[ds]?|used"),
)
_VERB = lazy_compile(r"\b(?:" + "|".join(f"(?P<{k}>{v})" for k, v in _VERBS) + r")\b", re.I)


#: The question asks about edits, not about what a thing says.
_ASKED = lazy_compile(
    r"\b(?:how many times|how often|edit history|version history|history of|"
    r"(?:last|first) (?:edit|chang|modif|updat|touch)\w*|"
    r"what(?:'s| has| have)? (?:i )?changed? in|what did i change in|"
    r"when (?:did|was|were|have|has)\b.*\b(?:edit|chang|modif|updat|touch)\w*|"
    r"(?:every|each|all the|which|what) (?:dates?|days?|times?) (?:(?:did|have) )?i (?:edit|chang|modif|updat|touch)\w*)",
    re.I,
)
_EDIT = lazy_compile(r"\b(?:edit|chang|modif|updat|touch|histor|version)\w*", re.I)


def doing(text: str) -> str | None:
    """The doing a question's verb names ("made", "edited", "binned", "done", "all"), or None: "which boards did I
    edit in November" reads the edited date, not the made one (`composer_query`)."""
    said = [next(k for k, v in m.groupdict().items() if v) for m in _VERB.finditer(text or "")]
    #: "did I edit": the auxiliary "did" is every doing, the verb after it the one asked.
    return next((k for k in said if k != "all"), said[0] if said else None)


#: "How often should I change my oil" asks what is due, not how often a note called Oil change was edited.
_TO_BE_DONE = lazy_compile(r"\b(?:should|must|ought|need to|have to|supposed to|has to)\b", re.I)


def asks(text: str) -> bool:
    """The words ask for an edit history ("how many times and when did I edit X", "... and what did I add"): one
    ask the history reader answers whole, never parts (`composer_long.asked_parts`)."""
    return len(text) <= 160 and bool(_ASKED.search(text)) and bool(_EDIT.search(text)) and not _TO_BE_DONE.search(text)


#: A message that asks for something to be changed, in any mood: "archive my old notes", "can you rename it",
#: "I want that moved". A question that only reads ("what are my plain notes about") has none of these, so a
#: write card for it is the model's own idea and says so (L-chat-818).
_CHANGE = lazy_compile(
    r"\b(?:add|make|create|new|edit|chang\w*|updat\w*|renam\w*|mov\w*|delet\w*|remov\w*|archiv\w*|pin|unpin|tag|untag|"
    r"fil(?:e|ed|ing)|merg\w*|tidy|sav\w*|writ\w*|set|remind\w*|schedul\w*|clean\w*|organi[sz]\w*|sort|fix|"
    r"put|turn|link|split|join|trash|bin|restore|reword\w*|rewrit\w*|appen\w*|insert\w*|replac\w*|mark|cop(?:y|ied)|"
    r"star|colou?r|do it|go ahead)\b",
    re.I,
)


def asks_change(text: str) -> bool:
    """Whether the person's own words ask for something to be changed."""
    return bool(_CHANGE.search(text or ""))


def attached_ask(question: str, notes: list[dict]) -> tuple[str, set[str]]:
    """The note attached by hand is the one asked about: a 1.5B summarised the last 7 days, or restated the note whole (L-world-class-993)."""
    if not (any(n.get("attached") for n in notes) and re.search(r"\b(?:this|these|that|the attached) notes?\b", question, re.I)):
        return "", set()
    return ("\n\n(Shorter than the note: two or three sentences.)" if re.search(r"\bsummar", question, re.I) else ""), {"summarize_notes"}


#: "What's in my paint costs note": the note shown, not a price in it nor the note a reminder of that name is on.
ASKS_WHAT_IS_IN = lazy_compile(r"^\s*(?:(?:and|so|ok|okay) )*what(?:'s|\u2019s|s| is| does it say) (?:in|on|inside) (?:my|the|our|that) (?:[\w'&-]+ ){1,6}note[\s?.]*$", re.I)
