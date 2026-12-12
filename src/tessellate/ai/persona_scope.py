"""Personas speak; they do not edit (the owner, 2026-12-07: "personas should
not affect autocorrect, document or other edits, or rewrites unless the user
requests them in a specific persona").

A persona's voice colours Chat's replies and the dashboard greeting. Text that
lands in the notebook never takes it: autocorrect, spelling and prose fixes,
rewrites and tidies, document edits, summaries written into notes, titles and
tags. The dedicated edit routes read no persona at all
(`tests/test_persona_isolation_1207.py` holds them to that); a chat turn that
asks for one of these edits is answered with the app's plain prompt, unless it
names a persona ("rewrite this as the pirate", "in Gandalf's voice"), which
then speaks for that one request only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_LEAD = (
    r"(?:(?:please|pls|kindly|now|ok(?:ay)?|so|just|then|and|also)\s+|(?:can|could|would|will)\s+you\s+(?:please\s+)?"
    r"|(?:help\s+me|i\s+(?:want|need|'d\s+like)\s+(?:you\s+)?to|go\s+ahead\s+and|let'?s)\s+)*"
)
_VERBS = (
    r"(?:re-?write|re-?phrase|re-?word|paraphrase|tidy|clean\s+up|proof-?read|polish|edit|fix|correct|auto-?correct"
    r"|spell-?check|tighten|shorten|condense|simplify|improve|summari[sz]e|re-?title|rename|title|tag|untag"
    r"|translate|re-?format|copy-?edit|make\s+(?:this|it|that|my|the)\b)"
)
#: An ask whose result is text for the notebook: an edit verb leading a sentence.
#: Read on `_spaced` text, so one space at most follows the stop (CodeQL: a run of spaces read twice is slow).
EDIT_ASK = re.compile(rf"(?:^|[.!?;\n] ?){_LEAD}{_VERBS}\b", re.I)
#: Words written into a note or document: "add this to my note", "write a note about".
_INTO = re.compile(
    r"\b(?:write|add|put|save|append|insert|draft)\b[^.?!\n]{0,60}?\b(?:in(?:to)?|to|as)\s+(?:(?:a|an|the|my|this|that|new)\s+)?"
    r"(?:[a-z]+\s+){0,2}?(?:note|document|doc|draft|page|entry)\b|\b(?:write|draft|make|create|start)\s+(?:me\s+)?(?:a|an)\s+(?:new\s+)?"
    r"(?:note|document|doc)\b",
    re.I,
)
_WHO = r"(?P<{g}>(?:an?\s+|the\s+|my\s+)?[a-z][a-z' -]{{1,40}}?)"
#: What a text is rewritten as, never who: "as a poem" is not the poet.
_FORMS = frozenset(
    "poem haiku limerick sonnet song verse rhyme story list table letter email mail memo summary tweet post outline "
    "bullet bullets points paragraph sentence script speech essay report recipe checklist note document".split()
)
#: The persona a request names: "as the pirate", "like Gandalf would", "in a
#: pirate's voice", "in the style of a noir detective".
_NAMED = re.compile(
    rf"\b(?:as|like)\s+{_WHO.format(g='a')}(?:\s+would(?:\s+\w+)?)?\s*(?:[.?!,;:]|$)"
    rf"|\bin\s+(?:the\s+)?(?:voice|style|manner)\s+of\s+{_WHO.format(g='b')}\s*(?:[.?!,;:]|$)"
    rf"|\bin\s+{_WHO.format(g='c')}(?:'s)?\s+(?:voice|style|persona|tone)\b",
    re.I,
)


def is_edit(question: str | None) -> bool:
    """The request asks for text that lands in a note, a document, a title or a tag."""
    text = _spaced(question)
    return bool(text and (EDIT_ASK.search(text) or _INTO.search(text)))


def _spaced(question: str | None) -> str:
    """Each line with its runs of spaces and tabs made one space, lines kept apart as sentence ends."""
    return "\n".join(filter(None, (" ".join(line.split()) for line in (question or "").splitlines())))


@dataclass(frozen=True)
class Named:
    #: A saved or built-in persona's name, or "" when a role was named ("the pirate").
    name: str
    prompt: str


def named(question: str | None, config) -> Named | None:  # noqa: ANN001
    """The persona the request asks the edit to be written in, or None: a
    saved or built-in persona by name, else a role the voice cues read
    ("the pirate", "a grumpy sea captain")."""
    from tessellate.ai import greeting_voice, librarian, persona_voices, persona_words

    if config.get_preference("personas_off", False):
        return None
    saved = {str(p.get("name", "")).lower(): p for p in [*config.get_preference("personas", []), *librarian.BUILTIN_PERSONAS]}
    for match in _NAMED.finditer(question or ""):
        who = next(g for g in match.groups() if g).strip(" '").removesuffix("'s")
        bare = re.sub(r"^(?:an?|the|my)\s+|\s+persona$", "", who.lower())
        if bare.split()[-1] in _FORMS:
            continue
        if (persona := saved.get(bare)) and persona.get("prompt"):
            return Named(str(persona["name"]), librarian.fill_ai_name(str(persona["prompt"])))
        cues = greeting_voice._cued(persona_words.read(bare), False)
        if any(cue in persona_voices.ROLES for cue in cues):
            return Named("", f"You are {who}. Speak as {who} would.")
    return None


def for_request(question: str | None, name: str | None, config) -> tuple[str | None, str]:  # noqa: ANN001
    """(persona prompt, persona name) this request is answered with: the
    chat's own, except for an edit, which takes the persona it names (a named
    role has no persona name) or none, the app's plain prompt."""
    from tessellate.ai import librarian

    if not is_edit(question):
        return librarian.resolve_persona_prompt(name, config), name or ""
    asked = named(question, config)
    return (asked.prompt, asked.name) if asked else (None, "")
