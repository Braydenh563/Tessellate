"""Optional re-rank of a search's top hits by the small helper model (L-chat-824).

Off by default (Settings, Search: "Re-rank search results"). The fused order is
what the person gets unless the switch is on, a model is running and its reply
parses; every other path returns the hits untouched, so a search never fails or
slows past one short call because of this.

The model is asked only for an order, never trusted alone: its order and the
fused order are blended by reciprocal rank, so one bad guess moves a hit a few
places instead of burying a keyword match.
"""

from __future__ import annotations

import json
import logging
import re

logger = logging.getLogger("tessellate.search")

#: How many of the fused top hits the model sees. More is a longer prompt for a small model.
RERANK_DEPTH = 20
#: Characters of each hit's title and snippet shown to the model.
TITLE_CHARS = 80
SNIPPET_CHARS = 160
#: The model's order counts this many times the fused one in the blend.
MODEL_WEIGHT = 1.5
RRF_K = 10
PREFERENCE = "search_rerank_enabled"
NOTE = "Moved by the re-rank pass"

PROMPT = (
    "You order search results. Given a QUERY and numbered RESULTS, reply with a JSON list of the "
    "result numbers, most useful for the query first. Include each number once. Reply with the list only."
)


def enabled() -> bool:
    """The switch, read from this notebook's settings; False when settings are unreachable."""
    try:
        from tessellate.core import deps

        return deps.get_config().get_preference(PREFERENCE, False) is True
    except Exception:  # noqa: BLE001  # a bare session with no app state: no re-rank
        logger.debug("re-rank setting unreadable: searching without it", exc_info=True)
        return False


def build_prompt(query: str, hits: list) -> str:
    lines = [f"QUERY: {query.strip()[:300]}", "RESULTS:"]
    for number, hit in enumerate(hits, 1):
        snippet = " ".join((hit.snippet or "").split())[:SNIPPET_CHARS]
        lines.append(f"{number}. {(hit.title or '').strip()[:TITLE_CHARS]}: {snippet}")
    return "\n".join(lines)


def parse_order(text: str, count: int) -> list[int] | None:
    """Zero-based indexes in the model's order, or None when the reply is not an order.

    Numbers out of range or repeated are dropped; hits it left out follow in their fused order.
    A reply naming fewer than half the results is not trusted."""
    match = re.search(r"\[[^\[\]]*\]", text or "")
    if not match:
        return None
    try:
        raw = json.loads(match.group(0))
    except ValueError:
        return None
    seen: list[int] = []
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, int):
            continue
        if 1 <= item <= count and item - 1 not in seen:
            seen.append(item - 1)
    if len(seen) * 2 < count:
        return None
    return seen


def blend(count: int, model_order: list[int]) -> list[int]:
    """New order of `range(count)`: the fused rank and the model's, by reciprocal rank."""
    model_rank = {index: place for place, index in enumerate(model_order)}
    score = []
    for index in range(count):
        value = 1 / (RRF_K + index)
        if index in model_rank:
            value += MODEL_WEIGHT / (RRF_K + model_rank[index])
        score.append((-value, index))
    return [index for _value, index in sorted(score)]


def rerank(hits: list, query: str, model: str, ollama) -> list:  # noqa: ANN001
    """`hits` with the first RERANK_DEPTH re-ordered, or `hits` itself on any failure."""
    head = hits[:RERANK_DEPTH]
    if len(head) < 3 or not (query or "").strip():
        return hits
    try:
        if not ollama.is_running():
            return hits
        reply = ollama.chat(
            model,
            [{"role": "system", "content": PROMPT}, {"role": "user", "content": build_prompt(query, head)}],
            mode="quick",
        )
    except Exception:  # noqa: BLE001  # any transport failure leaves the fused order
        logger.info("re-rank skipped: the helper model did not answer")
        return hits
    order = parse_order((reply or {}).get("content") or "", len(head))
    if order is None:
        return hits
    placed = blend(len(head), order)
    moved = [head[index] for index in placed]
    for place, hit in enumerate(moved):
        if placed[place] != place and NOTE not in hit.explain:
            hit.explain.append(NOTE)
    return moved + hits[RERANK_DEPTH:]


def apply(hits: list, query: str) -> list:
    """The engine's seam: `rerank` with this app's helper model, when the switch is on."""
    if not hits or not enabled():
        return hits
    from tessellate.core import deps

    return rerank(hits, query, deps.get_model_manager().utility_model(), deps.get_ollama())
