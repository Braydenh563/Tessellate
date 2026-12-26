"""The name the person gave, and when to say it (composer audit 2, G7 and "Name use").

One helper for every surface that may use `display_name` with no model:

- `asks` / `answer`: "what's my name", "do you know my name", "what do you
  call me", "who am I".
- `read_set` / `plan` / `run_step`: "call me Sam" is an act like any other, so it
  waits for Confirm or a typed yes (`ai/consent.py`), has Undo, and the model
  reaches it the same way (`propose_act` reads the same sentence).
- `dashboard_append`: the server decides whether a composed greeting takes the
  name, so the page does not add it to every one.
- `greet`: the name on the first hello of a chat, once.

The name is local data written by a local composer, so it is used with the
profile switch off; that switch promises what a model reads (`librarian.py`).
It is never guessed from a note, never in a fact answer, a list, a card or an
error, and cut at `CUT` characters as the dashboard cuts it.
"""

from __future__ import annotations

import re
import sys
from datetime import date
from functools import cache

#: The dashboard cuts a name here (`GREETING_NAME_MAX` in dashboard.js).
CUT = 40

#: What a name is not: the words "call me ..." usually continues with.
_NOT_A_NAME = frozenset(
    "back later tomorrow today tonight now soon again maybe sometime anytime asap please when if at on in after before "
    "about whenever anything something nothing someone it that this them him her us you up out over monday tuesday "
    "wednesday thursday friday saturday sunday morning evening afternoon noon midnight home mum mom dad".split()
)
_WORD = re.compile(r"^[^\W\d_][\w'’.-]{0,29}$")
_SET = re.compile(
    r"^(?:(?:please|hey|ok|okay|so|well)[ ,]+)*(?:you (?:can|may|could) |just |from now on |remember (?:that )?)*"
    r"(?:(?P<call>call me|address me as|refer to me as|name me|i go by|i'm called|i am called|i'm known as)|(?P<is>my name is|my name's|change my name to|set my name to|my name should be))"
    #: The name runs to the end; its trailing stops and spaces are cut in code, not by a lazy group
    #: before `\s*[.!]*$`, which retries every split of a long blank run (CodeQL, polynomial regex).
    r"\s+(?P<name>\S.*)$",
    re.IGNORECASE,
)
_ASK = re.compile(
    r"^(?:(?:hey|hi|ok|okay|so|please|tell me)[ ,]+)*"
    r"(?:what(?:'s| is| was)? my name|what do you call me|what am i called|what'?s? you call me"
    r"|(?:do|can) you (?:know|remember|tell me) (?:my name|what my name is|what i'?m called)"
    r"|do you know who i am|who am i|what should you call me|who do you think i am)"
    r"(?: again| now| then| please)?\s*[?.!]*$",
    re.IGNORECASE,
)


def clean(raw: object) -> str:
    """A name, not markup: the settings route's rule, then the greeting's cut."""
    plain = " ".join(re.sub(r"[<>\x00-\x1f\x7f​-‏‪-‮⁦-⁩]", " ", str(raw or "")).split())
    return plain if len(plain) <= CUT else plain[: CUT - 1].rstrip() + "…"


def name_of(config) -> str:  # noqa: ANN001
    return clean(config.get_preference("display_name", "")) if config is not None else ""


def loaded_name() -> str:
    """The name on the settings the app has loaded, "" when there are none (`config.loaded_user_now`'s way)."""
    deps = sys.modules.get("tessellate.core.deps")
    return name_of(deps.peek_config() if deps else None)


def asks(text: str) -> str | None:
    """"who" for "who am I", "name" for the other name questions, else None."""
    found = _ASK.match(" ".join(str(text or "").split()))
    if not found:
        return None
    return "who" if re.search(r"who (?:am i|do you think)", found.group(0), re.I) else "name"


def answer(name: str) -> str:
    """The reply to a name question; a chip offers Settings when none is saved."""
    if name:
        return f"You're {name}, going by your profile."
    return "I don't know yet. Tell me, or add it in Settings, Profile."


def _match_set(plain: str):  # noqa: ANN202
    """`_SET` on the text, or on the text with a slip in the verb read as "call" ("cal me Sam")."""
    found = _SET.match(plain)
    if found or not re.search(r"\bme\b", plain, re.I):
        return found
    from tessellate.ai import question_noise

    fixed = question_noise.guided(plain, lambda t: bool(_SET.match(t)), frozenset({"call"}), real_to=None)
    return _SET.match(fixed) if fixed else None


def read_set(text: str) -> dict | None:
    """{"intent": "set_name", "name"} for "call me Sam" / "my name is Sam"; a
    time, a pronoun or a verb after "call me" ("call me later") is not a name."""
    found = _match_set(" ".join(str(text or "").split()))
    if not found:
        return None
    words = found.group("name").rstrip(" .!").strip(" ,").split()
    if not 1 <= len(words) <= 3 or not all(_WORD.match(w) for w in words):
        return None
    if found.group("call") and (len(words) > 2 or any(w.lower().strip(".") in _NOT_A_NAME for w in words)):
        return None
    if found.group("is") and words[0].lower() in {"not", "the", "a", "an", "what", "who", "is", "to"}:
        return None
    name = clean(" ".join(w[:1].upper() + w[1:] if w.islower() else w for w in words))
    return {"intent": "set_name", "name": name} if name else None


def plan(parsed: dict, card, confirm) -> dict:  # noqa: ANN001
    """The line and card that wait for Confirm; nothing is saved before."""
    from tessellate.core import deps

    name = parsed["name"]
    if name == name_of(deps.get_config()):
        return {"line": f"I already call you {name}."}
    label = f"Call you {name} from now on"
    return {"line": confirm(label), "card": card(label, [{"name": "set_display_name", "arguments": {"name": name}}])}


def run_step(config, args: dict) -> dict:  # noqa: ANN001
    """Save the name; the result carries the step that puts the old one back."""
    name = clean(args.get("name"))
    before = name_of(config)
    config.set_preference("display_name", name)
    label = f"Set your name to {name}" if name else "Cleared your name"
    return {"label": label, "undo": {"tool": "set_display_name", "arguments": {"name": before}}}


#: A hello that can take ", Name" before its first full stop.
_HELLO = re.compile(r"^(Good (?:morning|afternoon|evening)|Morning|Evening|Hello|Hi|Hey|Welcome)(?=[.,])")


_GREETS = re.compile(r"\b(?:good (?:morning|afternoon|evening)|morning|evening|hello|hi|hey|welcome)\b", re.I)


def greet(text: str, name: str, history: list[dict] | None, welcome: bool = False) -> str:
    """The name on the first hello of a chat only ("Good morning, Alex."); a
    second hello, any chat that has begun, or a hello that already calls the
    person something ("Good morning, friend.") is left as it is. `welcome`: a
    welcome with no greeting word ("Your notebook is new.", an empty notebook's
    line) opens with one, so the first hello still names you."""
    if not name or any(turn.get("answer") for turn in history or []) or addressed(text.split(". ", 1)[0]):
        return text
    if welcome and text and not _GREETS.search(text.split(". ", 1)[0]):
        return f"Welcome, {name}. {text}"
    return _HELLO.sub(lambda m: f"{m.group(1)}, {name}", text, count=1)


#: Words a hand-written persona line calls you by that no record's `a` part lists.
_MORE_ADDRESS = (
    "captain", "early bird", "hearty", "our hero", "sir or madam", "young apprentice", "traveller", "night owl",
    "dear viewer", "champion", "beautiful", "bestie", "good soul", "dear student", "fellow traveller",
)


@cache
def _address_rx() -> tuple[re.Pattern[str], re.Pattern[str]]:
    """A form of address set off by commas, after the words ("Nice to see you,
    traveller.") and before them ("Friend, welcome back."). Built from every
    persona's own address words."""
    from tessellate.ai import persona_voices as pv
    from tessellate.ai import vocative

    words = {*_MORE_ADDRESS, *vocative.ADDRESS}
    for voice in pv.NAMES:
        words |= {a.strip().lower() for a in pv._record(voice).get("a", "").split("|") if a.strip()}
    alt = "|".join(sorted(map(re.escape, words), key=len, reverse=True))
    return re.compile(rf",\s+(?:{alt})(?=\s*(?:[.,;:?]|$))", re.IGNORECASE), re.compile(rf"^(?:{alt}),\s+(?=\S)", re.IGNORECASE)


def addressed(text: str) -> bool:
    """Whether the line already calls the person something (one form of
    address at most, the owner 2026-12-13: "Nice to see you, traveller, Brayden.")."""
    return any(rx.search(text or "") for rx in _address_rx())


def unaddressed(text: str) -> str:
    """The line with its form of address taken out, so a name can stand in its
    place. One after the words goes first: in "Dude, buddy" the first word is
    an interjection."""
    tail, head = _address_rx()
    out = tail.sub("", text or "") if tail.search(text or "") else head.sub("", text or "")
    return out[:1].upper() + out[1:]


def one_address(phrase: str, name: str, append: bool) -> tuple[str, bool]:
    """(phrase, append_name) calling the person one way at most: a phrase that
    names them loses any other address; one the server names (`dashboard_append`,
    the first of the day and about one in three) has its own address swapped for
    the name, and the rest keep the persona's word ("Nice to see you, traveller."
    or "Nice to see you, Brayden.", the owner 2026-12-13: "it can naturally change
    it up between one of them or my name")."""
    named = re.compile(rf",?\s*\b{re.escape(name)}\b,?", re.IGNORECASE) if name else None
    if named and named.search(phrase):
        bare = named.sub("", phrase)
        return (unaddressed(phrase), False) if addressed(bare) else (phrase, append)
    if not addressed(phrase):
        return phrase, append
    if append and name:
        return unaddressed(phrase), True
    return phrase, False


def one_comma_fits(phrase: str) -> bool:
    """Whether ", Name" can end the phrase with one comma in the line: "Fine, come in, Brayden." has two (L-chat-766)."""
    return "," not in (unaddressed(phrase) if addressed(phrase) else phrase)


#: The last composed dashboard greeting that took the name: its day and whether it did.
_LAST: dict = {"day": None, "named": False}


#: Short greetings that take ", Name" ("Good morning, Alex."): an opener, then nothing that is a clause.
_OPENER = re.compile(
    r"^(?:good (?:morning|afternoon|evening|day|to see you)|nice to see you|morning|afternoon|evening|hello(?: again| there)?|hi|hey|"
    r"welcome(?: back| aboard| home| in)?|greetings|ahoy|salutations|well met)\b(?P<rest>.*)$",
    re.I,
)
_CLAUSE = re.compile(r"\b(?:i|i'm|we|let's|you|you're|your|is|are|am|was|will|and|but|so|because|if|for|that|to|the)\b", re.I)


def reads_with_name(phrase: str) -> bool:
    """Whether ", Name" can follow `phrase` and read as a greeting: a short opener
    ("Good morning", "Welcome back", "Good to see you this morning") with no clause
    after it. A sentence that ends in a clause ("I am so glad you came") would have
    the name bolted on, so the banner leaves the name off it."""
    found = _OPENER.match(phrase.strip().rstrip(".?"))
    if not found or "," in phrase:
        return False
    rest = found.group("rest").strip()
    return len(phrase.split()) <= 6 and not _CLAUSE.search(rest.removeprefix("to see you").strip())


def name_fits(phrase: str) -> bool:
    """Whether a composed sentence can take the person's name: a short greeting that
    reads with ", Name", or a line that already calls them something (one address
    replaces another). A `{name}` prompt asks for the name, never for a bolted-on one
    (L-chat-1102)."""
    return reads_with_name(phrase) or addressed(phrase)


def dashboard_append(name: str, mark: str, today: date, slot: str, phrase: str = "", persona: bool = False) -> bool:
    """Whether a composed greeting takes the name: always for the first of the
    day, then about one in three, never on a question (it reads as a challenge:
    "Work on your mind lately, Alex?") and never twice running. A persona's whole
    sentence takes it only where it reads naturally (`reads_with_name`)."""
    if not name:
        return True  # nothing to append: the page adds no name it does not have
    if mark == "?" or (phrase and not one_comma_fits(phrase)) or (persona and phrase and not (reads_with_name(phrase) or addressed(phrase))):
        return False
    first = _LAST["day"] != today
    named = first or (not _LAST["named"] and sum(map(ord, f"{today}|{slot}")) % 3 == 0)
    _LAST.update(day=today, named=named)
    return named
