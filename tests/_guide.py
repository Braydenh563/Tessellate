"""The Guide's own pages, for tests that ask whether a control is written down (standing order 13)."""

from __future__ import annotations

from tessellate.ai.help_topics_core import HELP_TOPICS


def guide(*topics: str) -> str:
    """The pages of these topics, headings and lists included, as one text; every page with no name given."""
    pages = {topic["id"]: topic["page"] for topic in HELP_TOPICS}
    return "\n".join(pages[name] for name in topics or pages)
