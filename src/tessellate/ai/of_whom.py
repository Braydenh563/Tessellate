""""When did my sister have surgery" is asked of the sister: a note of the writer's own surgery does not answer it.

A note that only names them elsewhere ("My sister rang") lent the writer's "Had surgery today" to them (L-chat-11500).
So a question of somebody else's doing is answered from the notes only where one of them ties the doing's thing to that
person (`told_when._theirs`); where notes hold the thing and none does, the answer says so."""

from __future__ import annotations

from dataclasses import replace

from tessellate.ai import told_when
from tessellate.ai.told_days import sentences
from tessellate.core.lazyre import lazy_compile

_KIN = (
    "sister brother mum mom mother dad father son daughter wife husband partner girlfriend boyfriend friend flatmate "
    "neighbour neighbor boss colleague cousin aunt uncle gran nan grandma grandpa grandad niece nephew")
#: "Did my sister have surgery", "when does Beth's brother move house", "when did Beth move".
_ASKED = lazy_compile(
    r"^\s*(?:(?:and|so),? )?(?:(?:when|where|what day|how long ago)(?: was it)? )?(?:did|has|does|is|was|will) "
    rf"(?P<who>(?i:my|our) (?:\w+ )??(?P<kin>(?i:{'|'.join(_KIN.split())}))(?!')|(?!(?:I|We|It|The|This|That|There|Your|My|Our)\b)(?P<name>[A-Z][a-z]+)) "
    r"(?P<verb>[a-z]+) (?P<thing>[^?.!]+?)\s*[?.!]*$")
#: Words of a doing or a thing that name nothing on their own.
_SAYS_NOTHING = frozenset("a an the her his their its my our some any to of for on in at from with yet ever last this that new own me us him them back money cash".split())


def asked(question: str) -> tuple[str, told_when.Ask] | None:
    """Whom the question names and what of theirs, or None."""
    found = _ASKED.match(" ".join(str(question or "").split()))
    if not found:
        return None
    who = found["who"]
    words = [w for w in found["thing"].split() if w.lower() not in _SAYS_NOTHING]
    if not words:
        return None
    #: The thing is what the phrase ends on ("surgery", "house"); the person is who it is asked of.
    person = told_when._key(found["kin"] or found["name"])  # noqa: SLF001
    ask = told_when.Ask(frozenset(), (told_when._key(words[-1]),), who=(person,), typed=(words[-1],))  # noqa: SLF001
    return ("your" + who[len(who.split()[0]):] if found["kin"] else who), ask


def unsaid(who: str, ask: told_when.Ask, rows: list[dict]) -> str:
    """The line that says no note ties the thing to them, where notes hold the thing; "" when one does, or none holds it."""
    #: "Mel is my sister": a note of Mel's is the sister's.
    names = [ask.who[0], *(a.thing[0] for a in told_when.also_called(replace(ask, thing=ask.who), rows))]
    held = False
    for row in rows:
        content = str(row["content"] or "")
        lines = list(sentences(content))
        about = {i for i, line in enumerate(lines) if ask.thing[0] in map(told_when._key, told_when._words(line[2]))}  # noqa: SLF001
        held = held or bool(about)
        if about and any(about & set(told_when._theirs(replace(ask, who=(name,)), content, lines)) for name in names):  # noqa: SLF001
            return ""
    return f"None of your notes that mention {ask.typed[0]} speaks of {who}." if held else ""
