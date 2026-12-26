"""A given text made excited, sure of itself, easy for a child, a paragraph from notes, or short enough to post."""

from __future__ import annotations

import re

from tessellate.ai import composer_reword as base

_CALENDAR = r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|april|june|july|august|september|october|november|december|christmas|easter"


def _dated(text: str) -> str:
    """Days, months and "I" raised; "may" only where it is plainly the month."""
    text = re.sub(rf"\b(?:{_CALENDAR})\b", lambda m: m[0].capitalize(), text)
    text = re.sub(r"\b(in|early|late|until|since|next|last|this) (may|march)\b(?! (?:be|have|not)\b)", lambda m: f"{m[1]} {m[2].capitalize()}", text)
    return re.sub(r"\bi\b", "I", text)


def excited(request) -> str:  # noqa: ANN001
    parts = [p.strip().rstrip(".!") for p in re.split(r"(?<=[.!?])\s+", base.mend(request.given)[0].strip()) if p.strip()]
    parts = [p if p.endswith("?") else f"{_dated(p)}!" for p in parts]
    first = parts[0]
    opener = "Big news: " if not re.match(r"(?:we|i|you|it)\b", first, re.I) else "Guess what? "
    parts[0] = opener + (base._mid(first) if opener.endswith(": ") else first)  # noqa: SLF001
    return " ".join(parts) + (" Can't wait!" if len(parts) == 1 else "")


_HEDGES = re.compile(
    r"\b(?:sorry(?: to (?:bother|ask)(?: you)?)?,? but|i'?m no expert,? but|i was (?:just )?wondering (?:if|whether)|i (?:just )?(?:think|feel like|feel that|guess|suppose|believe|reckon)(?: that)?(?=\s)|"
    r"in my opinion|if that makes sense|if you (?:want|like|don'?t mind|think so)|if that(?:'s| is) ok(?:ay)?|if possible|maybe|perhaps|possibly|probably|kind of|sort of|just|a (?:little )?bit|hopefully|somewhat)\b,?\s*", re.I)


def confident(text: str) -> str:
    made = _HEDGES.sub("", text.replace("’", "'"))
    made = re.sub(r"(?i)^\s*(?:you (?:could|can|would|might) )(send|share|call|check|help|reply|let|tell|give|review|confirm)\b([^.?!]*)\?", r"please \1\2.", made)
    if made != text:
        made = re.sub(r"\b(I|we|you|they|he|she|it) (?:could|might|may)(?= (?:be|have)\b)", r"\1 would", made, flags=re.I)
        made = re.sub(r"\b(we|i|you|they|it) (?:could|might|may)\b", r"\1 can", made, flags=re.I)
        made = re.sub(r"\bmight want to\b", "should", made, flags=re.I)
    made = re.sub(r"\bi would like to\b", "I want to", made, flags=re.I)
    made = re.sub(r"\s+([,.;:!?])", r"\1", " ".join(made.split()))
    made = re.sub(r",(?=[.!?]|$)", "", made).strip(" ,")
    return base._stop(base._cap(re.sub(r"\bi\b", "I", made)))  # noqa: SLF001


#: long words a child may not know -> plain ones
_PLAIN = tuple((re.compile(rf"\b{a}\b", re.I), b) for a, b in (pair.split(":") for pair in (
    "the process by which:the way|organisms:living things|organism:living thing|chlorophyll-containing:green|convert:change|converts:changes|converted:changed|chemical energy:food|light energy:light|utili[sz]e:use|utili[sz]es:uses|"
    "approximately:about|sufficient:enough|demonstrate:show|demonstrates:shows|require:need|requires:needs|obtain:get|numerous:many|commence:start|terminate:end|purchase:buy|assist:help|consequently:so|therefore:so|however:but|"
    "nevertheless:still|furthermore:also|in order to:to|due to:because of|prior to:before|subsequently:later|endeavou?r:try|facilitate:help|comprehend:understand|enormous:huge|minuscule:tiny|phenomenon:thing that happens|"
    "atmosphere:air around the Earth|precipitation:rain or snow|evaporates:turns into vapour|species:kinds of living thing|environment:surroundings|temperature:how hot or cold it is|approximately:about|individuals:people|"
    "individual:person|accumulate:build up|absorbs:soaks up|absorb:soak up|produce:make|produces:makes|generate:make|generates:makes|transform:change|transforms:changes|essential:very important|composed of:made of|consists of:is made of").split("|")))


def for_a_child(request) -> str:  # noqa: ANN001
    from tessellate.ai import composer_reference as reference
    from tessellate.ai.common_words import WORDS

    made = request.given.strip()
    for pattern, put in _PLAIN:
        made = pattern.sub(put, made)
    made = re.sub(r"\bthe way (green living things) (change) (.+?) into (.+?)([.]|$)", r"how \1 make \4. They \2 \3 into \4.", made, flags=re.I)
    made = re.sub(r";\s*|,\s+(?:and|but|so) (?=\w+ \w+)|,? which (?=(?:is|are|was|were)\b)", lambda m: ". It " if "which" in m[0] else ". ", made)
    made = re.sub(r",? (?=because\b)", ". That is ", made) if len(made.split()) > 20 else made
    made = base._stop(base._cap(re.sub(r"\.\.+", ".", made)))  # noqa: SLF001
    hard = []
    for word in dict.fromkeys(re.findall(r"[a-z]{9,}", made.lower())):
        key, rows = reference.senses(word) if word not in WORDS else ("", [])
        if key and word.startswith(key[:-1]) and rows and rows[0][1] and len(hard) < 2:
            hard.append(f"- **{key}**: {rows[0][1].split(';')[0]}")
    return made + ("\n\nA hard word:\n\n" + "\n".join(hard) if hard else "")


def paragraph(request) -> str:  # noqa: ANN001
    """Each note a sentence of its own, in its own words, with the small words a note drops put back."""
    who = "we" if re.search(r"\b(?:we|our)\b", request.given, re.I) else "I"
    notes = [n.strip(" -*•.\t") for n in re.split(r"\s*(?:/|\n|;|\s\|\s|•)\s*", request.given) if n.strip(" -*•.\t")]
    if len(notes) < 2:
        notes = [n.strip(" .") for n in re.split(r",\s*", request.given) if n.strip(" .")]
    said = []
    for note in notes:
        note = note if re.search(r"\b(?:is|are|was|were)\b", note) else re.sub(r"^((?:the |new |my |our )?[\w-]+(?: [\w-]+)??) (quieter|longer|shorter|louder|bigger|smaller|better|worse|nicer|cheaper|closer|further|great|good|bad|lovely|busy|quiet|nice)$", r"\1 is \2", note, flags=re.I)
        note = re.sub(r"^(new [\w-]+|commute|garden|flat|house|area|job|office|team|kitchen|rent) ", r"the \1 ", note, flags=re.I)
        if re.match(r"(?:moved|started|finished|got|bought|sold|joined|left|met|went|booked|visited|tried|signed|passed|began|changed|painted|fixed)\b", note, re.I):
            note = f"{who} {base._mid(note)}"  # noqa: SLF001
        said.append(base._stop(base._cap(_dated(note))))  # noqa: SLF001
    return " ".join(said)


def tweet(request) -> str:  # noqa: ANN001
    """The given words, tightened, then whole sentences and clauses kept until the limit."""
    found = re.search(r"\b(?:under|in|within|max(?:imum)?(?: of)?|fewer than|less than)? ?(\d{2,4}) ?(?:characters|chars)?\b", request.low)
    limit = max(40, int(found[1])) if found else 280
    made = base._tight(request.given)  # noqa: SLF001
    made = re.sub(r"(?i)\b(?:we are|we're|i am|i'm) (?:so |very |really )?(?:happy|pleased|excited|delighted|proud|thrilled) to (?:announce|share|say)(?: that)?,? ", "", made)
    made = re.sub(r"(?i)\bafter (?:many |a lot of )?(?:\w+ )?(?:months|weeks|years) of hard work,? ", "", made)
    made = re.sub(r"(?i)\b(?:so|very|really|finally|actually|just|every single one of) ", "", made)
    sentences = [base._cap(s) for s in re.split(r"(?<=[.!?])\s+", made) if s]  # noqa: SLF001
    kept = ""
    for sentence in sentences:
        if len(f"{kept} {sentence}".strip()) <= limit:
            kept = f"{kept} {sentence}".strip()
    if not kept or len(kept) < min(limit, len(sentences[0])) // 3:
        cut = sentences[0][:limit - 1]
        clause = max(cut.rfind(", "), cut.rfind(" and "))
        kept = base._stop(cut[:clause] if clause > limit // 2 else cut[:cut.rfind(" ")])  # noqa: SLF001
    return f"{kept}\n\n{len(kept)} characters of {limit}."
