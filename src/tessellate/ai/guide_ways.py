"""Every way to do one act, the asking tab's first (hub, 2026-12-01).

Asked "how do I link two notes" on the Graph, the Guide named only typing [[
in a note and its button was Notes. A topic whose `TOPIC_META` entry has
`ways` ((id, tab, line), one line each) answers a how-to about its act with
all of them, the asking tab's own leading, and `tab_badges` gives that tab's
button (on the Graph, Start a link starts the graph's link mode).
"""

from __future__ import annotations

import re
from collections.abc import Callable

from tessellate.ai.help_topics_more import TOPIC_META

#: "How do I link two notes", "ways to connect notes"; not a question about a link's type, kind or reason.
ASKED = re.compile(
    r"^\W*(?:how (?:do|can|could|should|would) (?:i|you|we)|how to|can i|is there a way to|(?:what are the |other )?ways to)"
    r"\s+(?:\w+\s+){0,2}?(?:link|connect)\b(?!.*\b(?:type|kind|reason)s?\b)",
    re.I,
)


def lines(question: str, topics: list[dict], tab: str | None) -> list[str]:
    """The lead topic's ways for a how-to about its act, the asking tab's own
    first; empty for any other question or topic."""
    ways = TOPIC_META.get(topics[0]["id"], {}).get("ways", ()) if topics else ()
    if not ways or not ASKED.match(question or ""):
        return []
    return [line for _id, _tab, line in sorted(ways, key=lambda way: way[1] != tab)]


def answer(question: str, topics: list[dict], tab: str | None, otherwise: Callable[[], str]) -> str:
    """The composed answer: the lead way, then the others one line each; `otherwise()` when `lines` is empty."""
    ways = lines(question, topics, tab)
    return "\n\n".join([ways[0], "**Other ways:**\n" + "\n".join(f"- {way}" for way in ways[1:])]) if ways else otherwise()


def badge(question: str, topics: list[dict], tab: str | None) -> dict | None:
    """The asking tab's own button for the lead topic, when `lines` answers."""
    return TOPIC_META[topics[0]["id"]].get("tab_badges", {}).get(tab or "") if lines(question, topics, tab) else None


def prompt(question: str, topics: list[dict], tab: str | None) -> str:
    """The ways for the model's reference notes, in the same order; "" when none."""
    ways = lines(question, topics, tab)
    return "\nEvery way, this tab's first; lead with the first:\n" + "\n".join(ways) if ways else ""
