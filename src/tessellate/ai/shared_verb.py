"""The second half of "what time do I start on Snowdon and what time on Scafell Pike", with the verb the first half gave it.

Each ask of a message runs as its own turn (`chat_service_parts`), and "what time on Scafell Pike?", asked alone, was
answered with that note's old boots: a real 1.5B missed the hour in two runs of three (the agent's jobs, 2026-12-26).
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_WH = r"(?P<wh>what (?:time|day|date|month|year)|when|where|who|which \w+|how (?:much|long|often|far|soon|many(?: \w+)?))"
_JOIN = r"(?P<join>on|in|at|for|from|to|with|by|during|under)"
_VERB = r"(?:do|does|did|is|are|was|were|can|could|will|would|should|have|has|had)"
_BARE = lazy_compile(rf"^{_WH} {_JOIN} (?!.*\b{_VERB}\b)(?P<rest>\S.*)$", re.I)
_WHOLE = lazy_compile(
    rf"^{_WH} (?P<said>{_VERB} .+) {_JOIN} \S.*$", re.I
)


def completed(before: str, part: str) -> str:
    """`part` with the words it shares with `before`, or `part` itself when it has its own verb or asks another thing."""
    bare, whole = _BARE.match(part.strip()), _WHOLE.match(before.strip())
    if not bare or not whole or bare["join"].lower() != whole["join"].lower():
        return part
    if not f"{whole['wh']} ".lower().startswith(f"{bare['wh']} ".lower()):
        return part
    return f"{whole['wh']} {whole['said']} {bare['join']} {bare['rest']}"
