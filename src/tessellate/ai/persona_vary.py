"""The composer's own answers said a different way each chat, no model (L-chat-393).

The owner, 2026-12-07: the composer's responses "as varied as the avatar
procedural generation". Over 200 chats a found answer, a nothing-found
answer, a count, a list lead, a Confirm line and the follow-on chips each
read one way (the audit's probe: 1, 1, 1, 1, 6, 0 or 1). Here each is read
back into its slots (the count, the topic, the quote, the change, the note)
and said again from seeded parts (`persona_vary_parts`): a frame, now and
then a lead-in, and in a persona the voice's own interjection and address
(`persona_build.voice_parts`), in an order the chat's salt fixes, stepping
past what the last answers said. The slots go back word for word, and a
rewording that lost one is dropped, so a fact, a count or a citation never
changes; only the words round them do.

A request for the bare answer ("just the count", "one line", "no chatter"),
read through the speller first, is never varied or dressed: `plain_asked`
names it and `terse` cuts the answer to what was asked.
"""

from __future__ import annotations

import random
import re
from collections.abc import Iterable
from functools import cache

from tessellate import data
from tessellate.ai import persona_vary_parts as parts
from tessellate.core import first_line, text_memo
from tessellate.core.calendar_words import MONTH_ALT

_NUM = r"(?:no|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+)"
_NOUN = r"(?:notes?|files?|documents?)"
_LIST = re.compile(rf"^I found (?P<count>{_NUM} {_NOUN})(?P<about> about “[^”\n]+”)?\.(?P<more> The first \w+ of \d+\.)?$")
_MEASURED = re.compile(r"^Your notes say (?P<v>[^,:\n]+), in (?P<t>[^:\n]+): (?=\S)")
_GENERAL = "That's general knowledge rather than something in your notes."
_MONTHS = MONTH_ALT
#: A span says when ("from 17 July to 4 August", "all this week"): it holds a digit or a word of time.
_SPAN = rf"(?P<span>[^,.\n]*(?:\d|{_MONTHS}|week|month|year|today|yesterday)[^,.\n]*)"
_NOTES_COUNTED = re.compile(rf"\b{_NUM} {_NOUN}\b", re.I)

#: How often a line gets a lead-in, one in `_EVERY` (a persona's interjection one in two).
_EVERY = 3


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _low(text: str) -> str:
    return text if re.match(r"I\b|I'", text) or text.startswith(("“", "[", "**")) else text[:1].lower() + text[1:]


def _be(count: str) -> str:
    return "is" if count.split()[0].lower() in ("one", "1") else "are"


def _template_rx(template: str, slots: dict[str, str]) -> re.Pattern[str]:
    rx = re.escape(template).replace(re.escape("‹, {span}›"), f"(?:, {_SPAN})?")
    for name, pattern in slots.items():
        rx = rx.replace(re.escape("{" + name + "}"), f"(?P<{name}>{pattern})", 1)
    return re.compile(f"^{rx}$")


@cache
def _count_rxs() -> tuple[re.Pattern[str], ...]:
    """The digest's count leads (`composer_digest_sentences.VOICES` "overview", kept in `data/composer_tables.json`), each read back to its slots."""
    said = [t for leads in data.table("composer_tables.json")["VOICE_OVERVIEW.1"].values() for t in leads]
    slots = {"count": f"{_NUM} notes?", "Count": rf"(?i:{_NUM}) notes?", "topic": r"[^.:\n]+?"}
    return tuple(_template_rx(t, slots) for t in dict.fromkeys(said))


@cache
def _table_rx() -> re.Pattern[str]:
    """The count the notebook's tables answer with (`query_say`: "You have 3 open reminders due this week, soonest first:"),
    of a kind they keep. Never of "You have no": "yet" and its like are said of having none."""
    from tessellate.ai.query_kinds import KINDS

    many = "|".join(re.escape(kind.many) for kind in KINDS.values())
    one = "|".join(re.escape(kind.one) for kind in KINDS.values())
    of = rf"(?:1 (?:[\w-]+ ){{0,3}}?(?:{one})|\d[\d,]* (?:[\w-]+ ){{0,3}}?(?:{many}))\b"
    #: A name in quotes or a link may hold a full stop; the sentence ends at the first one outside them.
    return re.compile(rf"^You have (?P<thing>{of}(?:“[^”\n]*”|\[[^\]\n]*\]\([^)\n]*\)|[^.:\n“\[])*)(?P<end>[.:])(?=\s|$)")


@cache
def _confirm_rxs() -> tuple[re.Pattern[str], ...]:
    """The Confirm lines (`composer_replies.CONFIRM`), each read back to the change it names."""
    lines = dict.fromkeys([*(t for family in data.table("composer_tables.json")["CONFIRM.1"].values() for t in family), *parts.LEGACY_CONFIRM])
    return tuple(_template_rx(t, {"label": r"[^\n]+?", "change": r"[^\n]+?"}) for t in lines)


@cache
def _none_leads() -> tuple[str, ...]:
    said = [lead for family in data.table("composer_tables.json")["NOTHING_FAMILIES.1"]["none_found"].values() for lead in family]
    return tuple(sorted({*said, *(f.split("{topic}")[0] for f in parts.NONE_FRAMES)}, key=len, reverse=True))


# --- reading an answer back into its slots -----------------------------------------------


def _read_count(paragraph: str) -> tuple[str, dict[str, str], str] | None:
    for rx in _count_rxs():
        if m := rx.match(paragraph):
            count = (m.groupdict().get("count") or m.groupdict().get("Count") or "").lower()
            return "count", {"count": count, "topic": m["topic"], "span": f", {m['span']}" if m["span"] else ""}, ""
    return None


def _read_none(paragraph: str) -> tuple[str, dict[str, str], str] | None:
    m = re.match(r"^(?P<lead>[^.?\n]+?) (?P<topic>“[^”\n]+”|[^ .?\n]+)\. (?P<ask>[^\n]+\?)$", paragraph)
    if m and any(m["lead"] + " " == lead for lead in _none_leads()):
        return "none", {"topic": m["topic"]}, ""
    return None


def _read_confirm(paragraph: str) -> tuple[str, dict[str, str], str] | None:
    for rx in _confirm_rxs():
        if m := rx.match(paragraph):
            label = (m.groupdict().get("label") or _cap(m.groupdict().get("change") or "")).rstrip(".")
            return "confirm", {"label": label, "change": label[:1].lower() + label[1:]}, ""
    return None


def _shape(paragraph: str, rest: bool) -> tuple[str, dict[str, str], str] | None:
    """(shape, slots, what follows the lead) for a paragraph whose lead is the composer's own."""
    if rest and (m := _LIST.match(paragraph)):
        return "list", {"count": m["count"], "about": m["about"] or ""}, m["more"] or ""
    if m := _MEASURED.match(paragraph):
        return "measured", {"v": m["v"], "t": m["t"]}, paragraph[m.end():]
    if paragraph.startswith(_GENERAL + " ") or paragraph == _GENERAL:
        return "general", {}, paragraph[len(_GENERAL):]
    if (read := _read_count(paragraph)) is None and (m := _table_rx().match(paragraph)):
        return "table", {"thing": m["thing"], "end": m["end"]}, paragraph[m.end():]
    return read or _read_none(paragraph) or _read_confirm(paragraph)


def _frames(shape: str, slots: dict[str, str]) -> list[str]:
    """Every wording of the lead, its slots filled."""
    if shape == "confirm":
        return [f"{h.format(**slots)} {t}" for h in parts.CONFIRM_HEADS for t in parts.CONFIRM_TAILS]
    if shape == "none":
        return [f"{f.format(**slots)} {a}" for f in parts.NONE_FRAMES for a in parts.NONE_ASKS]
    if shape == "found":
        return [f" {tail}" for tail in parts.FOUND_TAILS]
    if shape == "general":
        return list(parts.GENERAL_FRAMES)
    table = {"count": parts.COUNT_FRAMES, "list": parts.LIST_FRAMES, "measured": parts.FOUND_MEASURED, "table": parts.TABLE_FRAMES}[shape]
    count = slots.get("count") or slots.get("thing", "")
    filled = {**slots, "Count": _cap(count), "be": _be(count) if count else "", "V": _cap(slots.get("v", ""))}
    return [f.format(**filled) for f in table]


# --- putting a lead together -----------------------------------------------------------------


def _addressed(line: str, address: str) -> str:
    """`line` with ", <address>" before its first stop, colon or question mark."""
    m = re.search(r"[.:?](?=\s|$)", line)
    return line if not m else f"{line[:m.start()]}, {address}{line[m.start():]}"


def _dressed(line: str, rng: random.Random, voice: tuple[tuple[str, ...], tuple[str, ...]], keep: str = "",
             calls_too: bool = True) -> str:
    """Now and then a lead-in, and in a persona its interjection and address;
    a line that starts with a name (`keep`, a note's title) keeps its case.
    `calls_too` False: no interjection ("Nice, nothing mentions boiler")."""
    said, (calls, names) = line, voice
    calls = tuple(c for c in calls if c not in parts.NOT_BEFORE_A_COMMA) if calls_too else ()
    low = said if keep and said.startswith(keep) else _low(said)
    #: No bare ack before a fact ("So,", "Right,", "Well,"; L-chat-558): only a persona's own interjection.
    if calls and rng.randrange(2) == 0:
        said = f"{rng.choice(calls)}, {low}"
    if names and rng.randrange(_EVERY) == 0:
        said = _addressed(said, rng.choice(names))
    return said


def _pick(options: list[str], key: str, turn: int, recent: str) -> tuple[str, random.Random]:
    """The `turn`th of `options` in the order `key` fixes, past one the recent answers said."""
    rng = random.Random(key)
    order = options[:]
    rng.shuffle(order)
    start = rng.randrange(len(order))
    for step in range(len(order)):
        line = order[(start + turn + step) % len(order)]
        if line.strip() not in recent:
            return line, random.Random(f"{key}|{turn + step}")
    return order[(start + turn) % len(order)], random.Random(f"{key}|{turn}")


def _kept(slots: dict[str, str], said: str) -> bool:
    """Every slot said again word for word (its first letter's case aside: "Make" after "I will" is "make")."""
    return all(v.strip(", ")[1:] in said for v in slots.values() if v.strip(", "))


def lead(shape: str, slots: dict[str, str], *, key: str, turn: int = 0, recent: str = "",
         voice: tuple[tuple[str, ...], tuple[str, ...]] = ((), ())) -> str:
    """One wording of `shape`'s lead with `slots`, the chat's `key` and `turn` choosing it."""
    line, rng = _pick(_frames(shape, slots), f"{key}|{shape}", turn, recent)
    if shape == "found":
        return line
    #: A miss or a Confirm line is no place for "Nice" or "Boom".
    return _dressed(line, rng, voice, slots.get("t", ""), calls_too=shape not in ("none", "confirm"))


def _quoted(paragraph: str, quotes: Iterable[str]) -> bool:
    """Whether the paragraph opens on a note's own sentence (a found answer said bare)."""
    head = paragraph.split(". ", 1)[0].strip().rstrip(".")
    return len(head) >= 12 and head[:1].isupper() and any(head in q for q in quotes if q)


def for_voice(seed: str, voice) -> tuple[str, tuple[tuple[str, ...], tuple[str, ...]]]:  # noqa: ANN001
    """(the key a chat's wording is chosen by, the voice's interjections and
    addresses) for a `greeting_voice.Voice`: Atlas, and personas off, have none."""
    from tessellate.ai import persona_build

    names = tuple(voice.names)
    key = f"{seed}|{'+'.join(names)}|{voice.mark}"
    if names in ((), ("atlas",)):
        return key, ((), ())
    calls, addresses = persona_build.voice_parts(names)
    #: One way to call the user for the whole chat (L-chat-771), chosen by the chat's key.
    one = random.Random(f"{key}|address").choice(addresses) if addresses else None
    return key, (calls, (one,) if one else ())


def _one_fact(text: str, quotes: Iterable[str]) -> bool:
    """Whether the answer is one fact in a note's words, so where it came from can follow it. Under what several notes say
    that is a stock line in the middle of it (L-chat-8503)."""
    held = [q for q in quotes if q]
    return len(held) == 1 and "\n" not in text and text.endswith(".") and " note" not in text and _quoted(text, held)


def reword(text: str, *, key: str, turn: int = 0, recent: Iterable[str] = (), quotes: Iterable[str] = (),
           voice: tuple[tuple[str, ...], tuple[str, ...]] = ((), ()), dressed: bool = False) -> tuple[str, str]:
    """(`text` with its composer lead said another way, the shape read) or
    (`text`, "") when no lead is the composer's own. `quotes`: the grounding
    sentences, so a bare found answer is said to be the note's; `dressed`: a persona
    already opened it, so it does not get a second."""
    said = "\n".join(recent)
    paras = text.split("\n\n")
    for i, para in enumerate(paras[:3]):
        read = _shape(para, rest=i + 1 < len(paras))
        if read is None:
            continue
        shape, slots, tail = read
        if shape == "confirm" and len(paras) > 1:
            return text, ""
        new = lead(shape, slots, key=key, turn=turn, recent=said, voice=voice)
        out = new + tail if shape in ("measured", "general", "table") else f"{new}{tail and ' ' + tail.strip()}"
        if not _kept(slots, out):
            return text, ""
        return "\n\n".join([*paras[:i], out, *paras[i + 1:]]), shape
    if not dressed and _one_fact(text, quotes):
        return text + lead("found", {}, key=key, turn=turn, recent=said, voice=voice), "found"
    return text, ""


def _reworded(lead_line: str, said: str) -> bool:
    """Whether `said` is `lead_line` said another way: a source after it, or its slots in another frame."""
    if said.startswith(lead_line):
        return True
    read = _shape(lead_line, rest=True)
    slots = [v.strip(", ")[1:] for v in (read[1].values() if read and read[0] != "confirm" else ()) if v.strip(", ")]
    return bool(slots) and all(v in said for v in slots)


def repeats(text: str, history: list[dict] | None, same=None) -> bool:  # noqa: ANN001
    """Whether `text` opens as the last answer did (`same`, `composer_dialogue.repeats`,
    compares the words) once its wording is set aside: the last answer may be
    `text` reworded here (its lead in another frame, a source said after it)."""
    if same is not None and same(text, history):
        return True
    lead_line, said = first_line.of(text), first_line.of(((history or [{}])[-1] or {}).get("answer"))
    return bool(lead_line and said) and _reworded(lead_line, said)


def offers(asks: list[str], *, key: str, turn: int = 0) -> list[str]:
    """The follow-on chips, each said one of its ways (`parts.OFFERS`): the subject kept word for word."""
    out = []
    for n, ask in enumerate(asks):
        for g, group in enumerate(parts.OFFERS):
            subject = next((m["t"] for t in group if (m := _template_rx(t, {"t": r"[^?\n]+"}).match(ask))), None)
            if subject is not None:
                rng = random.Random(f"{key}|offer|{g}|{n}")
                ask = group[(rng.randrange(len(group)) + turn) % len(group)].format(t=subject)
                break
        out.append(ask)
    return out


# --- the bare answer, when that is what was asked ----------------------------------------------


_TERSE_COUNT = re.compile(r"\b(?:just|only)\b(?: \w+){0,4}? (?:count|number|total|figure)\b|\b(?:count|number|total|figure) only\b")
_TERSE_LINE = re.compile(r"\b(?:one|single|1) ?line\b|\bone ?liner\b|\bin a line\b")
_TERSE_PLAIN = re.compile(
    r"\bno (?:chatter|fluff|waffle|extras|frills|preamble|filler|commentary|small talk)\b|\bjust the (?:answer|facts)\b"
    r"|\b(?:keep it|be) (?:short|brief|terse)\b|\bterse(?:ly)?\b|\bstraight answer\b|\bplain answer\b|\bbriefly\b|\btl ?;? ?dr\b"
)


@text_memo.lru(512)
def _read(question: str) -> str:
    """The question lower-cased with each slip put right (`question_noise.destretch`,
    `meaning.fold_typo` onto the words that ask for brevity, `spelling.is_word`)."""
    from tessellate.ai import meaning, question_noise, spelling

    words = []
    for token in re.findall(r"[a-z0-9;]+", question_noise.destretch(question.lower())):
        if token.isalpha() and token not in parts.TERSE_WORDS and not spelling.is_word(token):
            token = meaning.fold_typo(token, set(parts.TERSE_WORDS)) or token
        words.append(token)
    return " ".join(words)


def plain_asked(question: str | None) -> str:
    """"count", "line" or "plain" when the request asks for the bare answer; "" when it does not."""
    read = _read(str(question or "")[:400])
    if _TERSE_COUNT.search(read):
        return "count"
    if _TERSE_LINE.search(read):
        return "line"
    return "plain" if _TERSE_PLAIN.search(read) else ""


def terse(text: str, kind: str) -> str:
    """The answer cut to what a bare request asked: the count's own sentence,
    or everything on one line; "plain" leaves the words as the composer said them."""
    if kind == "count":
        #: The first sentence that counts notes, outside a quote ("It needs three ripe bananas" is no count).
        sentences = re.split(r"(?<=[.?])\s+", re.sub(r"“[^”]*”", lambda m: m[0].replace(" ", "\u00a0"), text.strip()))
        sentence = next((s for s in sentences if _NOTES_COUNTED.search(re.sub(r"“[^”]*”", "", s))), "")
        return sentence.replace("\u00a0", " ").strip() or text
    if kind == "line":
        lines = [ln.strip().removeprefix("- ").strip() for ln in text.strip().splitlines() if ln.strip()]
        out = ""
        for ln in lines:
            out += ("; " if out.endswith(tuple("abcdefghijklmnopqrstuvwxyz)0123456789")) else " " if out else "") + ln
        return out
    return text
