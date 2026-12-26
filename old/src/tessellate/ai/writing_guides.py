"""Writing guides: a format contract for one piece of output (L-chat-842).

A guide is a named instruction set the AI follows when it writes: how to lay
out an assignment, how LaTeX should look, when a diagram is the answer, a house
style for meeting notes. It is not a persona (voice, applied to everything) and
not a skill (a procedure that runs): it constrains, it does not run, and
several can apply at once.

Named "writing guides" in the app, not "Guides": the help chat is already the
Guide (CHAT_PLAN decision 15), and two things answering to one name is the
confusion decision 15 was taken to end.

Selected, never always-on: a guide is attached by hand in the chat composer or
the document editor's AI panel, and `offer` only suggests one, from the same
deterministic matcher the tool focus uses (`toolwords.score_groups`). Guides are
prose, prose is the fixed cost of every turn, and a guide that attached itself
would spend it silently. Its text rides in the system prompt, which
`context.plan` measures, so a long guide visibly leaves less room for notes;
`context.guide_chars` caps it at its own share of the window.

Examples (few-shot) are allowed per guide and off unless the guide says so:
they help a small model most and cost the most, so the person who wrote the
guide decides (the owner's open question, BACKLOG BL-96-4, taken as a flag).

Stored like personas and skills: the `writing_guides` preference, a list the
Settings history undoes. A saved guide with a built-in's name replaces it,
which is how a built-in is edited.
"""

from __future__ import annotations

import logging

from pydantic import BaseModel, Field

from tessellate.ai import context, toolwords

log = logging.getLogger(__name__)

MAX_GUIDES = 20
MAX_NAME = 40
MAX_WHEN = 200
MAX_BODY = 2000
MAX_EXAMPLES = 2000
MAX_ATTACHED = 3


class GuideItem(BaseModel):
    """One guide as Settings saves it (the `writing_guides` preference)."""

    name: str = Field(min_length=1, max_length=MAX_NAME)
    #: When it applies: comma-separated words or phrases `offer` matches.
    when: str = Field(default="", max_length=MAX_WHEN)
    body: str = Field(min_length=1, max_length=MAX_BODY)
    examples: str = Field(default="", max_length=MAX_EXAMPLES)
    #: Send `examples` with the guide. Off by default: they cost the most.
    use_examples: bool = False


BUILTIN_GUIDES: tuple[dict, ...] = (
    {
        "name": "Assignment",
        "when": "assignment, essay, coursework, report for class, homework",
        "body": (
            "Open with a one-sentence thesis that answers the question set. Use headings for the "
            "introduction, each argument and the conclusion. Each argument section makes one claim, "
            "gives the evidence and says why it supports the thesis. Cite sources in the text as "
            "(Author, year) and list them under References. Keep the conclusion to what the body showed."
        ),
    },
    {
        "name": "LaTeX",
        "when": "latex, equation, formula, maths, math, proof",
        "body": (
            "Write mathematics as LaTeX: inline as $...$ and displayed as $$...$$ on its own lines. "
            "Use \\frac, \\sum, \\int and \\mathbb rather than plain-text stand-ins. Number steps of a "
            "derivation one per line and say in words what each step did."
        ),
    },
    {
        "name": "Diagram",
        "when": "diagram, flowchart, mermaid, process, sequence, workflow",
        "body": (
            "When the answer is a process, a sequence of steps or how parts connect, give a Mermaid "
            "diagram in a ```mermaid fence, then two or three sentences on what it shows. Use flowchart "
            "TD for a process and sequenceDiagram for messages between parts. Keep labels under five "
            "words. When the answer is a single fact, do not draw."
        ),
    },
    {
        "name": "Meeting notes",
        "when": "meeting notes, minutes, standup, meeting",
        "body": (
            "Lay meeting notes out as: Date and who came, one line. Decisions, as a list. Actions, as "
            "a list with an owner and a due date on each. Open questions, as a list. Leave out "
            "discussion that led nowhere."
        ),
    },
)


def _clean(raw: dict) -> dict:
    item = GuideItem.model_validate(raw)
    return {**item.model_dump(), "name": item.name.strip()}


def validated(raw: list) -> list[dict]:
    """The list as Settings stores it: each guide cleaned, a repeated name kept once (the last)."""
    out: dict[str, dict] = {}
    for item in raw or []:
        guide = _clean(item.model_dump() if isinstance(item, BaseModel) else item)
        out.pop(guide["name"].lower(), None)
        out[guide["name"].lower()] = guide
    return list(out.values())[:MAX_GUIDES]


def builtins() -> list[dict]:
    """The shipped guides, marked as shipped."""
    return [{**_clean(g), "builtin": True} for g in BUILTIN_GUIDES]


def stored(config) -> list[dict]:  # noqa: ANN001
    """The person's own guides, each still valid (a bad one is skipped, not fatal)."""
    out = []
    for raw in config.get_preference("writing_guides", []) or []:
        try:
            out.append({**_clean(raw), "builtin": False})
        except (ValueError, TypeError):
            continue
    return out


def catalog(config) -> list[dict]:  # noqa: ANN001
    """Built-ins first, a saved guide of the same name in a built-in's place, then the rest."""
    own = {g["name"].lower(): g for g in stored(config)}
    out = [own.pop(g["name"].lower(), g) for g in builtins()]
    return [*out, *own.values()]


def chosen(config, names: list[str] | None) -> list[dict]:  # noqa: ANN001
    """The guides named, in the order given, unknown names dropped, at most `MAX_ATTACHED`."""
    if not names:
        return []
    by_name = {g["name"].lower(): g for g in catalog(config)}
    picked = [by_name[n.strip().lower()] for n in dict.fromkeys(names) if n and n.strip().lower() in by_name]
    return picked[:MAX_ATTACHED]


def offer(text: str, config, attached: list[str] | None = None) -> list[str]:  # noqa: ANN001
    """Guide names worth offering for what was typed, best first.

    "Write my assignment on X" offers Assignment; "what is an assignment"
    offers nothing (`toolwords.looks_like_a_question_about`), nor does a guide
    already attached.
    """
    text = (text or "").strip()
    if len(text) < 4 or toolwords.looks_like_a_question_about(text):
        return []
    taken = {n.lower() for n in attached or ()}
    guides = [g for g in catalog(config) if g["name"].lower() not in taken]
    groups = [((g["name"],), tuple(c.strip() for c in g["when"].split(",") if c.strip())) for g in guides]
    ranked, _fired = toolwords.score_groups(text, groups)
    return [guides[i]["name"] for i, _score in ranked[:2]]


def block(guides: list[dict], window_tokens: int | None = None) -> str:
    """The guides as one system-prompt section, cut to `context.guide_chars`."""
    if not guides:
        return ""
    parts = ["Follow these writing guides for the form of your answer:"]
    for g in guides:
        parts.append(f"## {g['name']}\n{g['body']}")
        if g.get("use_examples") and g.get("examples"):
            parts.append(f"Examples for {g['name']}:\n{g['examples']}")
    text = "\n\n".join(parts)
    cap = context.guide_chars(window_tokens)
    return text if len(text) <= cap else text[: cap - 1].rstrip() + "\u2026"


def with_guides(prompt: str | None, names: list[str] | None, config, window_tokens: int | None = None) -> str | None:  # noqa: ANN001
    """`prompt` (a persona, an instruction) with the named guides after it."""
    text = block(chosen(config, names), window_tokens)
    if not text:
        return prompt
    return f"{prompt}\n\n{text}" if prompt else text


def window_of(ollama, model: str | None) -> int | None:  # noqa: ANN001
    """The window the answering model reports, when its provider can say (None: the default)."""
    report = getattr(ollama, "usable_context", None)
    try:
        return report(model) if callable(report) and model else None
    except Exception:  # noqa: BLE001  # a provider that cannot say leaves the default cap
        log.debug("the provider could not report its window for %s", model, exc_info=True)
        return None


def for_turn(persona: str | None, names: list[str] | None, ollama, model_manager) -> str | None:  # noqa: ANN001
    """A chat turn's persona with its guides, cut to the chat model's window."""
    if not names:
        return persona
    from tessellate.core import deps

    return with_guides(persona, names, deps.get_config(), window_of(ollama, model_manager.chat_model()))
