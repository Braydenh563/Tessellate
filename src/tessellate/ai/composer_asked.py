"""A message told at length, said as the one ask it holds: which sentence asks, which gives facts, which is background.

The writers and cards read a short request well. Told as "ive got 5 exams and havent started. help me make a timetable, i
can do 6 hours a day" the ask is the second sentence and the figures are in both, so `plain_ask` puts the ask first
and the facts after it, in the words the writers know. A message with no ask in it is returned as it is.
"""

from __future__ import annotations

import re

_SENTENCE = re.compile(r"(?<=[.!?])\s+")
#: "what does 'x' actually mean, people use it for everything": the quoted word is the question, not text to work on.
_MEANS = re.compile(r"^(?:so )?what (?:does|do) ['\"“‘](?P<word>[\w' -]{2,30}?)['\"”’] (?:actually |really |even |exactly )*mean\b.*$", re.I)
#: "laptop for uni: mac or windows?": what the choice is for, then the two sides of it.
_FOR_WHAT = re.compile(r"^(?:an? )?(?P<on>[\w]+ for [\w ]{2,20}): (?P<pair>[\w ]{2,20} or [\w ]{2,20})\?\s*(?P<rest>.*)$", re.I)
#: A question first, then only why it is asked: the question is the ask.
_HOW_FIRST = re.compile(r"^(?P<ask>how (?:do|can|should|would) i [^?]{6,120}?)(?: without [^?]{3,60})?\?\s+(?P<why>(?:i'?ve |ive |i have |i am |i'?m |been |it'?s |we'?ve )[^?]*)$", re.I)
#: The thing wanted named with no verb: "cheap day out ideas for ...", "pub quiz team names, ...".
_NAMED_WANT = re.compile(r"^(?!(?:give|what|which|who|how|any|some|i|my|the|write|make|show|find|list|do|does|is|are|can|did|have)\b)(?:[\w'-]+ ){0,4}(?:ideas|names|resolutions|captions|suggestions)\b(?!.*\bnotes?\b)", re.I)
_PLANNING = re.compile(r"^(?:i'?m |im |i am |we'?re |were )?(?:planning|organi[sz]ing|arranging) (?=(?:a|an|my|our)\b)", re.I)
#: "i want to go from the sofa to running 5k": how that is done is what is asked.
_WANT_FROM = re.compile(r"^(?:i (?:want|need|would like|'?d like) to|i'?m trying to|im trying to) (?P<go>(?:go|get) from .{3,60}? to .{3,60})$", re.I)
#: "... help me make a timetable, i can do about 6 hours a day": the piece, then the facts from the whole message.
_HELP_MAKE = re.compile(r"(?:^|[.!?]\s+|,\s*)(?:(?:can|could) you |please )?help me (?:to )?(?:make|write|plan|draw up|put together) (?P<piece>(?:a|an|my|some) (?:[\w-]+ ){0,2}?(?:timetable|schedule|plan|list|budget|rota))\b(?P<rest>[^.!?]*)", re.I)


def _facts(said: str, found: re.Match) -> str:
    before = said[: found.start()].strip(" .!?,")
    before = re.sub(r"^(?:i'?ve|ive|i have|i|we have|we'?ve)(?: got)? ", "", before, flags=re.I)
    before = re.sub(r"(?:\s+and)?\s+(?:i )?(?:haven'?t|havent|have not) (?:even )?(?:started|begun)\b.*$", "", before, flags=re.I)
    after = re.sub(r"^[\s,.]*(?:i can (?:do|manage) (?:about |around )?)?", "", found["rest"], flags=re.I).strip(" .!?,")
    return ", ".join(part for part in (before, after) if part)


def plain_ask(question: str) -> str:
    """`question` as the one ask it holds, or as it stands."""
    said = " ".join(str(question or "").replace("’", "'").split())
    if asked_for := _FOR_WHAT.match(said):
        return f"{asked_for['pair']} for {asked_for['on']}? {asked_for['rest']}".strip()
    if len(said) > 600 or ":" in said:
        return question
    if found := _MEANS.match(said):
        return f"what does {found['word']} mean"
    if found := _HOW_FIRST.match(said):
        return found["ask"]
    if _NAMED_WANT.match(said):
        return f"write me {said}" if re.match(r"(?:gift|present)\b", said, re.I) else said
    if found := _PLANNING.match(said):
        return f"plan {said[found.end():]}"
    if (found := _WANT_FROM.match(_SENTENCE.split(said)[0].split(",")[0].strip(" .!?"))) is not None:
        return f"how to {found['go']}"
    if (found := _HELP_MAKE.search(said)) and (facts := _facts(said, found)):
        piece = found["piece"].replace("timetable", "study timetable") if "exam" in facts.lower() else found["piece"]
        return f"make {piece} for {facts}"
    return question
