"""Sentences that stand alone, so the turn before never lends them a subject (L-chat-736).

Four kinds the follow-on readers (`composer_dialogue.refers_back`, `_follow_pronoun`) must leave alone:
a demonstrative that opens its own noun phrase ("that uni friend of a friend"), and an ask about the
assistant itself ("what do you do", "who are you"), an ask for
all there is to do ("what do I have to do"), and one about the person ("how old am I", "where do I live"). Each reads the same alone and after any other turn.
"""

from __future__ import annotations

import re

from tessellate.ai import personal
from tessellate.core.lazyre import lazy_compile

#: Words that may follow a demonstrative without starting a noun phrase of its own: a verb the pronoun
#: reading leans on ("that cost me", "that is due"), a small word, a pronoun.
_NOT_NOUN = (
    "is was are were be been has had have do does did can could will would should may might must cost costs mean means "
    "say said says include includes happen happens apply applies work works take takes change changes sound sounds look looks get "
    "make makes one ones again too also as to for in on at of with and or but if so from by about than then when where what who "
    "how why which it me us him her them you i we they there here now all any some more less much many very just only still "
    "belong belongs relate relates matter matters need needs seem seems become cover covers hold holds show shows go goes come "
    "comes put keep stay leave start end finish stop run mention mentions note notes"
).split()
_WORD = rf"(?!(?:{'|'.join(_NOT_NOUN)})\b)[a-z][a-z'-]+"
#: "that uni friend", "this gym thing": a demonstrative and two plain words.
_OWN_PHRASE = lazy_compile(rf"\b(?:that|this|those|these)\s+{_WORD}\s+{_WORD}", re.I)
#: "when does my car need its MOT", "does Biscuit need her jabs": the pronoun's subject is said before it.
_OWN_SUBJECT = lazy_compile(r"\b(?:(?:my|the|our)\s+\w+|(?-i:[A-Z][a-z]+))\s+(?:needs?|has|have|gets?|wants?|takes?)\s+(?:its|her|his|their)\s+\w", re.I)
#: "what do you do", "what can't you do", "who are you": the assistant is the subject, whatever the last answer was about.
_ABOUT_ME = lazy_compile(
    r"^(?:and |so |ok |okay )*(?:what|who|how)\s+(?:do|can|could|can't|cannot|don't|are|will|won't)\s+you\b"
    r"(?!.*\b(?:it|that|this|them)\b)(?!\s+(?:think|mean|say|want|recommend|suggest))",
    re.I,
)


#: "what do I have to do", "what should I do next", "what's due today", "what have I promised": everything to do, not what the last note leaves to do.
_ALL_TO_DO = lazy_compile(
    r"^(?:and |so |ok |okay )*what\s+(?:else\s+)?(?:do|should|must|can|shall)\s+(?:i|we)\s+(?:(?:still\s+)?(?:have|need|got)\s+to\s+)?(?:do|get done)(?:\s+(?:next|now|first))?\W*$"
    r"|^(?:and |so |ok |okay )*what(?:['’]s|\s+is)\s+(?:due|overdue|on)\s+(?:today|tonight|tomorrow|now|soon|this week|next week|this month)\W*$"
    r"|^(?:and |so |ok |okay )*what\s+(?:have\s+(?:i|we)\s+promised|(?:do|did)\s+(?:i|we)\s+(?:owe|promise))(?:\s+(?:people|anyone|anybody|to do))?\W*$",
    re.I,
)


def own_phrase(text: str) -> bool:
    return bool(_OWN_PHRASE.search(text) or _OWN_SUBJECT.search(text))


def stands_alone(text: str) -> bool:
    return own_phrase(text) or bool(_ABOUT_ME.search(text)) or bool(_ALL_TO_DO.match(text)) or personal.asked(text) is not None
