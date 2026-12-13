"""The words that name a doing ("made", "edited", "binned", "done") and an edit-history ask: a leaf, so the part
splitter (`composer_long`) and the records reader (`composer_query`) read them without importing the readers."""

from __future__ import annotations

import re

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
_VERB = re.compile(r"\b(?:" + "|".join(f"(?P<{k}>{v})" for k, v in _VERBS) + r")\b", re.I)


#: The question asks about edits, not about what a thing says.
_ASKED = re.compile(
    r"\b(?:how many times|how often|edit history|version history|history of|"
    r"(?:last|first) (?:edit|chang|modif|updat|touch)\w*|"
    r"what(?:'s| has| have)? (?:i )?changed? in|what did i change in|"
    r"when (?:did|was|were|have|has)\b.*\b(?:edit|chang|modif|updat|touch)\w*|"
    r"(?:every|each|all the|which|what) (?:dates?|days?|times?) (?:(?:did|have) )?i (?:edit|chang|modif|updat|touch)\w*)",
    re.I,
)
_EDIT = re.compile(r"\b(?:edit|chang|modif|updat|touch|histor|version)\w*", re.I)


def doing(text: str) -> str | None:
    """The doing a question's verb names ("made", "edited", "binned", "done", "all"), or None: "which boards did I
    edit in November" reads the edited date, not the made one (`composer_query`)."""
    said = [next(k for k, v in m.groupdict().items() if v) for m in _VERB.finditer(text or "")]
    #: "did I edit": the auxiliary "did" is every doing, the verb after it the one asked.
    return next((k for k in said if k != "all"), said[0] if said else None)


def asks(text: str) -> bool:
    """The words ask for an edit history ("how many times and when did I edit X", "... and what did I add"): one
    ask the history reader answers whole, never parts (`composer_long.asked_parts`)."""
    return len(text) <= 160 and bool(_ASKED.search(text)) and bool(_EDIT.search(text))
