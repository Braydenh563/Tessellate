"""The kind words of a dated list ("reminders next week"), kept off composer_plan's line cap (L-chat-2235)."""
from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

#: The words of what the list is of: its items are the answer, never a subject to match.
LIST_STEMS = frozenset({"remind", "task", "deadli"})

#: "reminders next week", "my tasks on Friday": a kind of dated item and a window ahead is that window's list.
KIND_WINDOW = lazy_compile(r"^(?:(?:please|pls|can you|could you|hey|ok|okay|so|and|right)[, ]+)*(?:my |the |our )?(?:reminders?|tasks?|deadlines?|appointments?|events?)\b", re.I)
