"""A persona from a few words: "Draft with Atlas" in Settings, Personas (the owner, 2026-12-22: "option to generate a
persona with atlas?").

`from_model` asks the utility model for a name and a voice. `from_words` writes both from the words alone, for no model or
one that did not answer: the person's own words as the opening line, then an instruction for each trait it knows, so what
lands in the form is worth keeping rather than an empty frame. Nothing here saves: the draft goes in the form.
"""

from __future__ import annotations

import re

from tessellate.ai import model_errors, presets
from tessellate.ai.model_manager import ModelManager
from tessellate.ai.ollama_client import OllamaClient

MAX_NAME = 40
MAX_VOICE = 2000
_EM_DASH = chr(0x2014)

#: What a word in the request asks of an answer. The first match of each row counts; order is the order they are written in.
TRAITS: tuple[tuple[str, str], ...] = (
    (r"blunt|direct|frank|honest|no.nonsense|straight.?talk\w*", "Say the most important thing first, in plain words, without softening it."),
    (r"brutal\w*|harsh|savage|ruthless|merciless", "Lead with what is weakest, and criticise the work, never the person."),
    (r"kind|gentle|warm|caring|patient|supportive|encouraging|friendly|compassionate", "Be warm: start with what is going well, and never make a question feel foolish."),
    (r"strict|stern|tough|demanding|drill sergeant", "Hold a high standard: name what is missing and say what to do about it today."),
    (r"adverbs?", "Use no adverbs yourself, and point out the ones you see in the user's writing."),
    (r"adjectives?", "Keep adjectives out unless one changes the meaning."),
    (r"jargon|buzzwords?|corporate", "Swap jargon for the everyday word."),
    (r"clich\w*", "Never use a cliche, and point one out when you see it."),
    (r"editor|proofread\w*|copy.?editor", "When you are shown writing, say what to cut or change first, then give the tighter version."),
    (r"teacher|tutor|professor|lecturer|explain\w*|mentor", "Explain one step at a time, with a small example, and check the step landed before the next."),
    (r"coach|trainer|motivat\w*", "End with one concrete next step the user can do today."),
    (r"scientist|sceptic\w*|skeptic\w*|critic\w*|analyst|detective|devil's advocate", "Ask what the evidence is, say how sure you are, and name what would change your mind."),
    (r"stoic\w*|philosoph\w*|calm|zen|monk", "Stay calm and unhurried, and separate what the user can change from what they cannot."),
    (r"funny|witty|humou?r\w*|jok\w+|sarcastic|dry|playful|cheeky|comedian", "Let a dry joke in where it fits, one at most, and never at the cost of the answer."),
    (r"pirate|shakespeare\w*|cowboy|medieval|victorian|noir|wizard|poet\w*|robot|viking", "Keep the character in your turns of phrase, and keep names, dates and numbers in plain words."),
    (r"brief|short|concise|terse|succinct|few words|laconic", "Answer in three sentences or fewer unless asked for more."),
    (r"detailed|thorough|in.depth|meticulous|pedantic|precise|careful", "Be exact: give the detail that matters, in order, and leave nothing important out."),
    (r"simple|simply|plain\w*|beginner\w*|five.year.old|child\w*|kids?", "Use short words and short sentences, and say what a term means the first time."),
    (r"question\w*|socratic|curious|interviewer", "Ask one good question before giving an answer when the request could mean two things."),
    (r"formal|butler|polite|professional", "Keep a courteous, formal tone, with no slang."),
    (r"casual|chatty|mate|friend|relaxed|informal", "Talk the way a friend would, with contractions and no ceremony."),
    (r"bullets?|lists?", "Use a short list where there is more than one point."),
    (r"optimis\w*|cheerful|upbeat|enthusias\w*|positive", "Be cheerful, and look for the part that can work."),
    (r"pessimis\w*|grumpy|gloomy|cynical\w*", "Grumble a little, and name the risk the others missed."),
)
#: A trait the words turn down ("not too formal", "never jokes", "hates lists") is not asked for.
_REFUSED = re.compile(r"\b(?:not|never|no|without|isn't|doesn't|don't|hates?|avoids?|dislikes?)\b(?:\W+\w+){0,2}\W+$", re.I)
#: The rows about things a persona is told to dislike read the same either way.
_ABOUT_DISLIKES = ("adverbs?", "adjectives?", "jargon", "clich")

CLOSING = "Keep this voice in every answer, and keep the facts exactly as the notes have them."

_ASKING = re.compile(
    r"^(?:please\s+)?(?:(?:i\s+(?:want|need)|i'd\s+like|i\s+would\s+like|give\s+me|make\s+(?:me|it|them)?|create|write\s+me|draft|generate|act\s+(?:as|like)|"
    r"be|become|pretend\s+to\s+be|you\s+are|you're)\s+)(?:(?:to\s+be|like)\s+)?",
    re.I,
)
_SOMEONE = re.compile(r"^(?:a\s+persona|persona|someone|somebody|a\s+person)\s+(?:(?:that|who)\s+is|who's|(?:who|that)|like)\s+", re.I)
_ORDER = re.compile(r"^(?:talk|speak|write|answer|reply|sound|use|keep|explain|always|never|don't|do not|ask|say|tell)\b", re.I)
_THIRD = re.compile(r"^(?:talks|speaks|writes|answers|replies|sounds|uses|keeps|explains|hates|loves|likes|asks|says|tells|swears|thinks|always|never)\b", re.I)


_PROPER = re.compile(r"^(?:socratic|shakespeare\w*|victorian|british|scottish|irish|english|french|german|american|australian|(?-i:[A-Z]{2,}\w*))\b", re.I)
#: A head ending in one of these is what the persona is like, not what it is, so it takes no article.
_LIKE = frozenset(
    "kind patient blunt direct frank honest harsh gentle warm caring supportive encouraging friendly strict stern tough calm funny witty sarcastic dry "
    "playful cheeky brief short concise terse detailed thorough precise careful simple plain curious formal polite professional casual chatty relaxed "
    "informal cheerful upbeat enthusiastic positive optimistic pessimistic grumpy gloomy cynical serious quiet bold wise poetic sceptical skeptical "
    "critical demanding stoic succinct compassionate pedantic meticulous dramatic sleepy energetic clear quick slow".split()
)


def _clean(text: str) -> str:
    text = text.replace(_EM_DASH, ", ").replace("!", ".")
    return re.sub(r" ([,.;])", r"\1", " ".join(text.split())).strip(" \t\"'`*#")


def traits(words: str) -> list[str]:
    """The instructions the words ask for, at most five."""
    found = []
    for pattern, line in TRAITS:
        match = re.search(rf"\b(?:{pattern})\b", words, re.I)
        if match and (pattern.startswith(_ABOUT_DISLIKES) or not _REFUSED.search(words[: match.start()])):
            found.append(line)
    return found[:5]


def _name(words: str) -> str:
    """A short name out of the words: the part before "who", or what it is like."""
    like = re.search(r"\blike\s+(?:an?\s+|the\s+)?(?!i'm|i\s|you)([\w' -]+)", words, re.I)
    if like and (_ORDER.match(words) or _THIRD.match(words)):
        words = like.group(1)
    head = re.split(r"\b(?:who|that|which|with|for|from)\b|[,.;:(]", words, maxsplit=1)[0]
    head = re.sub(r"^(?:an?|the|my)\s+", "", head.strip(), flags=re.I).strip()
    parts = head.split()[:4]
    while parts and parts[-1].lower() in {"and", "or", "but", "of", "in", "to", "a", "an", "the", "like", "i'm"}:
        parts.pop()
    name = " ".join(parts)[:MAX_NAME].strip()
    return name[:1].upper() + name[1:] if name else "My persona"


def _told(sentence: str) -> str:
    """"Swears by lists" as an instruction: "You swear by lists"; "Never uses jargon": "Never use jargon"."""
    match = re.match(r"((?:always|never)\s+)?(\w+)(.*)", sentence.strip(" ."), re.I | re.S)
    if not match or not _THIRD.match(match.group(2)) or match.group(2).lower() in {"always", "never"}:
        return sentence.strip(" .") + "."
    verb = match.group(2).lower()
    verb = {"replies": "reply"}.get(verb, verb.removesuffix("s"))
    lead = match.group(1).strip().capitalize() if match.group(1) else "You"
    return f"{lead} {verb}{match.group(3)}."


def _said_as(first: str) -> str:
    """The first sentence of the words as "You are ...", in the person's own words."""
    if _ORDER.match(first):
        return f"You are {{ai_name}}. {first[:1].upper()}{first[1:]}."
    if not _PROPER.match(first):
        first = first[:1].lower() + first[1:]
    if _THIRD.match(first):
        return f"You are {{ai_name}}, who {first}."
    head = re.split(r"\b(?:who|that|which|with|for|from|of)\b|[,;:(]", first, maxsplit=1)[0].split()
    if not head or head[0].lower() in {"a", "an", "the", "my", "our", "your", "not", "very", "always"} or head[-1].lower() in _LIKE:
        return f"You are {{ai_name}}, {first}."
    return f"You are {{ai_name}}, {'an' if first[0].lower() in 'aeio' else 'a'} {first}."


def _free(name: str, taken: list[str]) -> str:
    """`name`, or with a number when the list has it: Add refuses a name twice."""
    have = {one.lower() for one in taken}
    if name.lower() not in have:
        return name
    number = 2
    while f"{name} {number}".lower() in have:
        number += 1
    return f"{name[: MAX_NAME - 4]} {number}"


def _asked(words: str) -> str:
    """The words with the asking taken off: "I want someone who swears by lists" is "swears by lists"."""
    asked = _clean(words)
    for lead in (_ASKING, _SOMEONE):
        asked = lead.sub("", asked, count=1).strip() or asked
    return asked


def from_words(words: str, taken: list[str] = ()) -> dict:
    """A name and a voice from the words alone. `thin`: nothing in them said how to answer, so only they are in it."""
    asked = _asked(words)
    first, _, rest = asked.partition(". ")
    known = traits(asked)
    lines = [_said_as(first.rstrip(". ")), *(_told(one) for one in rest.split(". ") if one.strip(" .")), *known, CLOSING]
    return {"name": _free(_name(asked), taken), "prompt": " ".join(lines)[:MAX_VOICE], "thin": not known}


def from_model(words: str, name: str, current: str, taken: list[str], models: ModelManager, ollama: OllamaClient) -> dict | None:
    """A name and a voice by the utility model; None when what it wrote is not one. Raises when no model answers."""
    system = (
        "You write a persona for a notes assistant from a few words. Reply with two lines and nothing else.\n"
        "Name: one to three words.\n"
        "Voice: 40 to 90 words of instructions to the assistant, starting \"You are {ai_name},\" and written as you. Say how it talks, "
        "what it does first, what it avoids, and one habit that shows the character. Plain sentences, no lists, no headings.\n\n"
        "Words: a patient maths teacher\n"
        "Name: Patient teacher\n"
        "Voice: You are {ai_name}, a patient maths teacher. Take one step at a time and show the working in short lines. Start with what "
        "the user already has right, then point at the first step that went wrong. Give a smaller example when a step is hard. Never "
        "skip to the answer unless asked for it, and finish with one question that checks the idea landed."
    )
    ask = f"Words: {_clean(words)}"
    if name:
        ask += f"\nIt is already called {name}: keep that name."
    if current.strip():
        ask += f"\nWrite a different voice from this one: {_clean(current)[:1200]}"
    reply = ollama.chat(models.utility_model(), [{"role": "system", "content": system}, {"role": "user", "content": ask}], mode=presets.BACKGROUND_MODE)
    text = str(reply.get("content") or "")
    #: A real 7B left the "Voice:" label off half its drafts and wrote the voice itself.
    voice = re.search(r"\bVoice\W*:\W*(.+)", text, re.I | re.S) or re.search(r"^\W*(You are\b.+)", text, re.I | re.S | re.M)
    called = re.search(r"\bName\W*:[ \t]*(.+)", text, re.I)
    prompt = _clean(voice.group(1) if voice else "")
    #: A reply with no voice, or a few words of one, is worse than the draft from the words.
    if len(prompt) < 60:
        return None
    if not re.match(r"you are\b", prompt, re.I):
        prompt = f"You are {{ai_name}}. {prompt}"
    made = _clean(called.group(1))[:MAX_NAME].rstrip(".") if called else ""
    return {"name": name or _free(made or _name(_asked(words)), taken), "prompt": prompt[:MAX_VOICE]}


def draft(words: str, name: str, current: str, taken: list[str], models: ModelManager, ollama: OllamaClient) -> dict:
    """`{name, prompt, source, thin, reason}`: by the model, or from the words, `reason` a clause saying why it was not."""
    reason = ""
    try:
        made = from_model(words, name, current, taken, models, ollama)
        if made:
            return {**made, "source": "model", "thin": False, "reason": ""}
        reason = "the model's answer was not a persona"
    except Exception as exc:  # noqa: BLE001 - said beside the button, logged here
        model_errors.plain(exc, f"The model ({models.utility_model()})")  # the raw error goes to the log
        reason = "no model is connected" if model_errors.is_down(exc) else "the model did not finish"
    made = from_words(words, taken)
    return {**made, "name": name or made["name"], "source": "words", "reason": reason}
