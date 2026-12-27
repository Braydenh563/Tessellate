"""How well a thing was done, asked as a yes or no: "did I sleep well this week" over "Slept badly, skipped the run" is a
no, with the line that says it. The word after the verb is how it went, never a thing to look for in the notes ("nothing in
your notes about well")."""

from __future__ import annotations

import re

from tessellate.ai import composer

_WELL = frozenset({"well", "great", "good", "fine", "ok", "okay", "soundly", "brilliantly", "nicely", "properly", "deeply", "better", "healthily"})
_BADLY = frozenset({"badly", "poorly", "terribly", "awfully", "horribly", "worse", "rough", "terrible", "bad", "awful"})
_NOT = frozenset({"not", "never", "didn't", "didnt", "hardly", "barely", "haven't", "wasn't"})
#: Hoped or meant, and so no word on how it went.
_WISHED = frozenset({"hope", "hoping", "want", "wish", "need", "should", "if", "will", "to", "might", "could", "tomorrow"})
#: How far past the verb its word may stand: "slept really very badly".
_NEAR = 4


def asked(words: list[str]) -> bool | None:
    """True for "sleep well", False for "sleep badly", None when the ask names a thing ("sleep in the tent")."""
    said = next((w for w in (w.lower() for w in words[1:]) if w not in ("really", "very", "too", "at", "all", "so")), "")
    return True if said in _WELL else False if said in _BADLY else None


def _went(text: str, verb: frozenset[str]) -> bool | None:
    """How the sentence says the doing went, or None when it does not say."""
    words = re.findall(r"[a-z']+", text.lower().replace("\u2019", "'"))
    for i, word in enumerate(words):
        if word not in verb and not verb & set(composer._words(word)):  # noqa: SLF001  # `verb` is held as stems
            continue
        if _WISHED & set(words[max(0, i - 3):i]):
            continue
        for said in words[i + 1:i + 1 + _NEAR]:
            if said in ("better", "worse") and "never" in words[max(0, i - 2):i]:
                return said == "better"  # "never slept better" is as well as it gets
            if said in _WELL or said in _BADLY:
                return (said in _WELL) != bool(_NOT & set(words[max(0, i - 2):i + _NEAR]))
    return None


def find(words: list[str], verb: frozenset[str], views: list):  # noqa: ANN201
    """`(yes, view, sentence)` from the newest note that says how it went, or None; `(None, view, sentences)` when that note
    says both."""
    if (well := asked(words)) is None:
        return None
    for view in sorted(views, key=lambda v: (v.written is None, -(v.written.toordinal() if v.written else 0), v.rank)):
        told = [(went, sentence) for sentence in view.sentences if (went := _went(sentence.text, verb)) is not None]
        if len({went for went, _ in told}) > 1:
            return None, view, [next(s for went, s in told if went == way) for way in dict.fromkeys(went for went, _ in told)]
        if told:
            return told[0][0] == well, view, told[0][1]
    return None
