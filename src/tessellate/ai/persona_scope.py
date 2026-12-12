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
#: What an edit is done to: the text in hand, or a named piece of writing
#: ("my bread note", "the intro"); "my week" and "my mood" are not text (L-world-class-934).
_TEXT = (
    r"(?:notes?|notebook|docs?|documents?|drafts?|pages?|entry|entries|text|paragraphs?|sentences?|intro(?:duction)?"
    r"|conclusion|ending|opening|titles?|headings?|tags?|wording|spelling|grammar|punctuation|typos?|prose|writing|bio"
    r"|letter|email|essay|post|story|poem|jokes?|recipe|section|lines?|passage|caption|description|message|copy|words"
    r"|list|summary|outline)"
)
#: Up to three words before the text noun, never across "of", "for" or "with": "edit history of my note" is not an edit.
_FILLER = r"(?:(?!(?:of|for|with|about|from|in|to|on|and|or|if)\b)[\w'-]+ ){0,3}?"
_OBJECT = rf"(?:(?:this|that|it|these|those|them|here)\b|(?:(?:the|my|this|that|your|its|our) {_FILLER})?{_TEXT}\b)"
_VERBS = (
    r"(?:re-?write|re-?phrase|re-?word|paraphrase|tidy(?: up)?|clean up|spruce up|touch up|smarten up|punch up|fix(?: up)?"
    r"|proof-?read|polish|edit|correct|auto-?correct|spell-?check|tighten(?: up)?|shorten|simplify|improve|re-?title|rename"
    r"|title|tag|untag|translate|re-?format|copy-?edit|change|update|redo)"
)
#: "Summarise my week" asks for an answer; "summarise this" rewrites the text in hand.
_SUMMARISE = r"(?:summari[sz]e|sum up|condense) (?:this|that|it|these|those|here)\b"
_MAKE = (
    rf"make {_OBJECT} (?:(?:sound|read|look|flow) )?(?:(?:a bit|a little|much|way) )?"
    r"(?:(?:more|less) [a-z]+|[a-z]+er|clear|concise|formal|casual|friendly|professional|readable|simple|neat|tidy|short|brief|punchy|polished)\b"
)
_GIVE = rf"give {_OBJECT} an? (?:[a-z]+ )?(?:title|name|heading|tags?|intro|ending|polish|tidy|edit)\b"
#: An ask whose result is text for the notebook: an edit verb and the text it works on, leading a sentence or clause.
#: Read on `_spaced` text, so one space at most follows the stop (CodeQL: a run of spaces read twice is slow).
EDIT_ASK = re.compile(rf"(?:^|[.!?;,:\n] ?){_LEAD}(?:{_VERBS} {_OBJECT}|{_SUMMARISE}|{_MAKE}|{_GIVE})", re.I)
#: Words written into a note or document: "add this to my note", "write a note about".
_INTO = re.compile(
    r"\b(?:write|add|put|save|append|insert|draft)\b[^.?!\n]{0,60}?\b(?:in(?:to)?|to|as)\s+(?:(?:a|an|the|my|this|that|new)\s+)?"
    r"(?:[a-z]+\s+){0,2}?(?:note|document|doc|draft|page|entry)\b|\b(?:write|draft|make|create|start)\s+(?:me\s+)?(?:a|an)\s+(?:new\s+)?"
    r"(?:note|document|doc)\b",
    re.I,
)
_WHO = r"(?P<{g}>(?:an?\s+|the\s+|my\s+)?[a-z][a-z' -]{{1,40}}?)"
_ONE = r"(?P<{g}>[a-z][a-z']{{1,20}})"
#: What a text is rewritten as, never who: "as a poem" is not the poet, "as a pirate map" not the pirate.
_FORMS = frozenset(
    "poem haiku limerick sonnet song verse rhyme story list table letter email mail memo summary tweet post outline "
    "bullet bullets points paragraph sentence script speech essay report recipe checklist note document map maps spell "
    "spells diagram flowchart chart graph timeline faq one-liner markdown question questions reminder steps english json "
    "csv code quiz flashcards slides agenda headline tl;dr dialogue".split()
)
#: The persona a request names: "as the pirate", "as if you were a pirate",
#: "like Gandalf would", "as Yoda would say it", "in a pirate's voice", "in
#: pirate speak", "pirate style", "pirate-ify", "in the style of a noir detective".
_NAMED = re.compile(
    rf"\b(?:as|like)\s+(?:(?:if|though)\s+(?:you\s+were|it\s+was)\s+)?{_WHO.format(g='a')}(?P<would>\s+would(?:\s+\w+){{0,3}})?\s*(?:[.?!,;:]|$)"
    rf"|\bin\s+(?:the\s+)?(?:voice|style|manner)\s+of\s+{_WHO.format(g='b')}\s*(?:[.?!,;:]|$)"
    rf"|\bin\s+{_WHO.format(g='c')}(?:'s)?\s+(?:voice|style|persona|tone|speak|talk|lingo|slang|accent|dialect)\b"
    rf"|(?:^|[\s,]){_ONE.format(g='d')}[ -]style\b"
    rf"|\b{_ONE.format(g='e')}-ify\b",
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
        who = next(match.group(g) for g in "abcde" if match.group(g)).strip(" '").removesuffix("'s")
        bare = re.sub(r"^(?:an?|the|my)\s+|\s+persona$", "", who.lower())
        if not bare or _FORMS & set(bare.split()):
            continue
        if (persona := saved.get(bare)) and persona.get("prompt"):
            return Named(str(persona["name"]), librarian.fill_ai_name(str(persona["prompt"])))
        cues = greeting_voice._cued(persona_words.read(bare), False)
        #: A role or a mood the cues read ("a professional" is formal), or anyone "would": "as a kid would".
        if match.group("would") or any(cue in persona_voices.ROLES or cue in persona_voices.MOODS for cue in cues):
            who = _person(who)
            return Named("", f"You are {who}. Speak as {who} would.")
    return None


def _person(who: str) -> str:
    """"pirate" as "a pirate"; a name ("Yoda") and "the pirate" as they are."""
    if who[:1].isupper() or re.match(r"(?:an?|the|my)\s", who, re.I):
        return who
    return f"{'an' if who[:1].lower() in 'aeiou' else 'a'} {who}"


def for_request(question: str | None, name: str | None, config) -> tuple[str | None, str]:  # noqa: ANN001
    """(persona prompt, persona name) this request is answered with: the
    chat's own, except for an edit, which takes the persona it names (a named
    role has no persona name) or none, the app's plain prompt."""
    from tessellate.ai import librarian

    if not is_edit(question):
        return librarian.resolve_persona_prompt(name, config), name or ""
    asked = named(question, config)
    return (asked.prompt, asked.name) if asked else (None, "")
