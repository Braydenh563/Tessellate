"""The Statistics page's question answered by the model (owner, 2026-12-24: "can it be switchable between the composer
and ai").

The model is given this notebook's counts for the page's days, already counted, and says them; it never counts. A number
in its reply that is in none of them is a guess, so that reply is dropped and the counted answer is shown instead, with
the reason. So the AI side can be wrong in its wording and not in its figures.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from tessellate.ai import presets
from tessellate.ai.model_manager import ModelManager
from tessellate.ai.ollama_client import OllamaClient, OllamaError
from tessellate.ai.stats_say import Counted

logger = logging.getLogger(__name__)

NO_MODEL = "No model is running, so this is the composer's answer."
FAILED = "The model did not answer, so this is the composer's answer."
GUESSED = "The model gave a number that is not in your counts, so this is the composer's answer."

#: The lines of counts a question is sent with: what fits a small model's window beside the question.
FACT_LINES = 40
_NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")

SYSTEM = (
    "You answer questions about a person's notebook from its counts. Use only the counts given: never add, divide, "
    "estimate or invent a number. Answer the question first, in one to three short sentences, as plain text, to "
    "\"you\". Point out a pattern only when the counts show it. If they do not answer the question, say so."
)


@dataclass
class Said:
    """What the box shows: the answer, who worded it ("model" or "composer"), and why it is not the model's when it is not."""

    text: str
    by: str
    note: str = ""


def facts(page: dict) -> list[str]:
    """The page's own counts as lines, most telling first."""
    lines = [f"Days counted: {page['period']['days']}."]
    lines += [figure["said"] for figure in page["headline"]]
    for section in page["sections"]:
        lines += [figure["said"] for figure in section["figures"]]
        for chart in section["charts"]:
            if "rows" in chart and (rows := [f"{row['label']} {row['value']:,}" for row in chart["rows"] if row["value"]]):
                lines.append(f"{chart['title']}: {', '.join(rows)}.")
        lines += [f"{one['title']}: {', '.join(row['title'] for row in one['rows'])}." for one in section["lists"]]
    return list(dict.fromkeys(lines))[:FACT_LINES]


def _numbers(text: str) -> set[float]:
    """The numbers a text says: "2026-12-04" and "4 December" agree on the 4."""
    return {float(found.replace(",", "")) for found in _NUMBER.findall(text)} - {0.0}


def say(question: str, counted: Counted, page: dict, models: ModelManager, ollama: OllamaClient) -> Said:
    """The model's words on `counted` and the page's counts, or the counted answer with why."""
    model = models.utility_model()
    if not model or not ollama.is_running():
        return Said(counted.text, "composer", NO_MODEL)
    known = facts(page)
    if counted.kind not in ("none", "social"):
        known.insert(0, f"The answer, counted: {counted.text}")
    ask = "Counts:\n" + "\n".join(f"- {line}" for line in known) + f"\n\nQuestion: {question}"
    try:
        reply = ollama.chat(model, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": ask}], mode=presets.BACKGROUND_MODE)
    except OllamaError:
        logger.warning("the model did not answer a statistics question", exc_info=True)
        return Said(counted.text, "composer", FAILED)
    text = str(reply.get("content") or "").strip()
    if not text:
        return Said(counted.text, "composer", FAILED)
    if _numbers(text) - _numbers(ask):
        logger.info("a statistics answer had a number that was not counted; the composer's was shown")
        return Said(counted.text, "composer", GUESSED)
    return Said(text, "model")
