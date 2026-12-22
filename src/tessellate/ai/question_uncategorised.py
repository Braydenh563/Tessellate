"""The notes with no category, asked in other words (L-general-526).

"uncategorised notes" was read as notes about the word, "notes without a
category" was not understood. Each is the question "what is in uncategorised",
which the route already answers from the category of that name; so the
question is rewritten once, before anything reads it (`api/chat_service._asked`)."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_LEAD = r"(?:(?:please |pls )?(?:show|list|give|find|get)(?: me)?|what are|which are|what|which|are there|do i have)\s+"
_NONE = r"(?:uncategori[sz]ed|unfiled|unsorted|uncategori[sz]ed or unfiled)"
_WITHOUT = r"(?:(?:with|having) (?:no|zero) (?:categor(?:y|ies)|folder)|without (?:a |any )?(?:categor(?:y|ies)|folder)|(?:(?:that|which) )?(?:(?:have|has|are in) (?:no|not in any|not in a)|(?:haven't got|have not got|don't have|do not have|lack) (?:any|a)) (?:categor(?:y|ies)|folder)|(?:not|aren't|are not) (?:in|filed (?:in|under)) (?:any|a) (?:categor(?:y|ies)|folder))"
_NOTES = r"(?:notes?|entries)"
_ASK = lazy_compile(
    rf"^\s*(?:{_LEAD})?(?:(?:all |any )?(?:of )?(?:my |the )?)?(?:(?:{_NONE}\s+{_NOTES})|(?:{_NOTES}\s+(?:{_WITHOUT}|that are {_NONE}|i have {_NONE}))|(?:{_NOTES}\s+{_NONE}))\s*[?.]*\s*$",
    re.I,
)


def as_category(question: str) -> str:
    """"what is in uncategorised" for a question that lists the notes with no category, else the question."""
    return "what is in uncategorised" if _ASK.match(question or "") else question
