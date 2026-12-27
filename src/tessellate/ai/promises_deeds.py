"""Which deed is which: "emailed" is sending, "repaired" is fixing, and reading a scope is not sending one.

A sentence about the same thing settles a promise, or answers "did I", only when what it says was done is what was
promised (`settles`) or asked (`same`). Verbs are kept in kinds, by their plain form; a verb in none is a kind of its
own, so "watered the plants" settles "water the plants" and nothing else."""

from __future__ import annotations

import re

from tessellate.ai import factgraph

_KINDS = {
    "hand": "send,share,give,forward,email,message,text,post,deliver,drop,drop off,bring,provide,supply,circulate,upload,submit,hand,hand over,pass,show,come through,introduce,invoice",
    "back": "give back,return,bring back,take back,send back,hand back",
    "take": "collect,pick up",
    "make": "write,draft,make,prepare,finish,cook,print,put together,complete,quote,estimate",
    "say": "reply,respond,answer,tell,let,update,get back,come back,follow up,remind,invite",
    "call": "call,ring,phone,speak,talk,speak to,talk to,speak with",
    "okay": "approve,sign,sign off,agree",
    "confirm": "confirm,decide",
    "look": "review,check,read,proofread,test,look at,look over,look into",
    "ask": "ask,find out,chase",
    "book": "book,arrange,organise,organize,schedule,set up,reserve",
    "buy": "order,buy,get",
    "pay": "pay,refund,transfer",
    "fix": "fix,repair,replace,mend",
    "done": "do,sort,sort out,settle",
    "arrive": "arrive",
}
_KIND = {verb: kind for kind, verbs in _KINDS.items() for verb in verbs.split(",")}

#: What else settles each kind, besides itself and "done": what is sent was written, an answer can be a call.
_ALSO = {
    "hand": "arrive back",
    "back": "arrive hand take",
    "make": "arrive hand",
    "say": "arrive hand call confirm okay",
    "call": "say",
    "okay": "confirm",
    "confirm": "arrive okay say call hand",
    "look": "okay",
    "ask": "say call look",
    "book": "buy",
    "buy": "arrive book hand take",
    "take": "arrive buy hand",
    "pay": "arrive",
    #: Something owed or waited for that names no verb: "the SMS budget", "a call".
    "": "arrive hand back make say call okay confirm pay",
}
_SETTLED_BY = {kind: frozenset({kind, "done", *also.split()}) for kind, also in _ALSO.items()}

#: Each past form and the verb it is of: the one table told days, promises and jobs read. The common ones are the fact
#: reader's; the rest it has no event for, or a regular ending hides ("tied" is no "ti").
PAST = {form: lemma for lemma, past, done in factgraph._IRREGULAR if lemma not in ("be", "have") for form in (*past.split(), done)} | {  # noqa: SLF001
    "replied": "reply", "died": "die", "dies": "die", "dying": "die", "tied": "tie", "tying": "tie", "dyed": "dye", "lied": "lie", "laid": "lay",
    "sewn": "sew", "mown": "mow", "sown": "sow", "swept": "sweep", "burnt": "burn", "learnt": "learn", "spilt": "spill", "dreamt": "dream",
    "knelt": "kneel", "leapt": "leap", "smelt": "smell", "spelt": "spell", "bled": "bleed", "sank": "sink", "sunk": "sink", "shrank": "shrink",
    "wept": "weep", "wed": "wed", "added": "add", "used": "use", "owed": "owe", "agreed": "agree", "became": "become",
    "bound": "bind", "beat": "beat", "beaten": "beat", "clung": "cling", "crept": "creep", "fled": "flee", "forgave": "forgive", "forgiven": "forgive",
    "sought": "seek", "shone": "shine", "sped": "speed", "spun": "spin", "stung": "sting", "struck": "strike", "swore": "swear", "wound": "wind",
    "hurt": "hurt", "split": "split", "burst": "burst", "overtook": "overtake", "withdrew": "withdraw", "rebuilt": "rebuild", "dealt": "deal", "meant": "mean",
}
#: What is here has come.
_HERE = dict.fromkeys(("in", "here", "back", "arrived"), "arrive")


def base(verb: str) -> str:
    """The plain form of a verb and its little word: "picked up" is "pick up", "rang" is "ring"."""
    first, _, rest = verb.casefold().strip().partition(" ")
    return " ".join(filter(None, (_HERE.get(first) or plain(first), rest)))


#: "Cancelled", "travelled": the British doubled "l" of a verb of two syllables or more; "spelled" and "retold" keep theirs.
_DOUBLE_L = re.compile(r"[aeiou][a-z]{1,3}elled$")


def plain(word: str) -> str:
    """The plain form of one past form: "ran" is "run", "tied" is "tie"."""
    low = word.casefold()
    return PAST.get(low) or _undone(low)


def _undone(word: str) -> str:
    if not word.endswith("ed") or word.endswith("eed") or len(word) < 5:
        return word
    if word.endswith("ied"):
        return word[:-3] + "y"
    if _DOUBLE_L.search(word) and not word.startswith(("re", "fore", "un", "out", "over", "mis")):
        return word[:-3]
    #: "shared" is "share", "emailed" is "email", "dropped" is "drop", "watered" is "water".
    bare = word[:-2]
    for plain in (word[:-1], bare, bare[:-1] if bare[-1] == bare[-2] else bare):
        if plain in _KIND:
            return plain
    #: "proposed" is "propose": no plain verb ends in one "s".
    return bare[:-1] if bare[-1] == bare[-2] and bare[-1] not in "ls" else word[:-1] if bare[-1] == "s" != bare[-2] else bare


def kind(verb: str) -> str:
    """The kind of a plain verb: its own when it is in none. "" is no verb at all."""
    if verb in _KIND:
        return _KIND[verb]
    first = verb.partition(" ")[0]
    return _KIND.get(first) or first.rstrip("e")


def settles(done: str, promised: str) -> bool:
    """Whether doing `done` is doing what was `promised`, both plain forms."""
    wanted = kind(promised)
    return kind(done) in _SETTLED_BY.get(wanted, {wanted, "done"})


def same(asked: str, deed: str) -> bool:
    """Whether a question's verb means the deed: "did I send" is about "emailed", and not about "paid"."""
    one, other = kind(asked), kind(deed)
    return one == other or {one, other} in ({"hand", "arrive"}, {"back", "arrive"}, {"hand", "back"}) or "done" in (one, other)


def longest(words: str) -> tuple[str, str]:
    """The verb a phrase opens on, in its plain form, and the rest: "give back the lamp" is "give back", "the lamp"."""
    parts = words.split(" ")
    pair = base(" ".join(parts[:2])) if len(parts) > 1 else ""
    size = 2 if pair in _KIND else 1
    return (pair if size == 2 else base(parts[0])), " ".join(parts[size:])
