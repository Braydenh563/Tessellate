"""Templates from Chat, with or without a model (L-chat-289, the owner 2026-12-05:
"can I make new templates and workshop them with the chat").

Same shape as `surface_acts`: the reader finds the sentence, the planner
resolves it against the saved templates (the `custom_templates` preference,
Settings, Templates) and draws the card that waits for Confirm, and the two
steps here (`save_template`, `drop_template`) write it, each with an Undo.
"Show the Lab report template" answers at once with its text. Built-in
templates live in the page (capture-ask.js `BUILTIN_TEMPLATES`), so Chat
edits only the person's own; a built-in is changed in Settings.
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

INTENTS = frozenset({"make_template", "template_section", "delete_template", "show_template"})
OWN_STEPS = frozenset({"save_template", "drop_template"})
LIMIT = 20  # routes_settings: custom_templates max_length
#: The page's own templates (capture-ask.js `BUILTIN_TEMPLATES`); routes_settings reads this, so the set has one home and no import cycle.
BUILTIN_TEMPLATE_NAMES = frozenset({
    "Journal", "Daily plan", "Weekly review", "Meeting", "Project", "Decision", "Idea", "Book notes", "Class notes", "Trip", "Recipe", "Contact",
})

_LEAD = r"^(?:(?:please|pls|can you|could you|would you)\s+)*"
_NAME = r"(?:the\s+|my\s+|a\s+)?(?:template\s+(?:called\s+|named\s+)?[“\"]?(?P<n1>.+?)[”\"]?|[“\"]?(?P<n2>.+?)[”\"]?\s+template)"
_MAKE = lazy_compile(
    rf"{_LEAD}(?:make|create|add|start|build|set up|write)\s+(?:me\s+)?(?:a\s+|an\s+)?(?:new\s+)?template\s+(?:called\s+|named\s+|for\s+)?[“\"]?(?P<name>.+?)[”\"]?"
    r"(?:\s+(?:with|having)\s+(?:the\s+)?(?:sections?|headings?|parts?)\s+(?P<sections>.+?)|\s*:\s*(?P<listed>.+?))?\W*$", re.I)
_SECTION = lazy_compile(
    rf"{_LEAD}(?P<verb>add|remove|drop|take out|delete)\s+(?:a\s+|the\s+)?(?:section|heading|part)\s+(?:called\s+|named\s+)?[“\"]?(?P<section>.+?)[”\"]?\s+(?:to|from|in)\s+{_NAME}\W*$", re.I)
_DELETE = lazy_compile(rf"{_LEAD}(?:delete|remove|bin|get rid of)\s+{_NAME}\W*$", re.I)
_SHOW = lazy_compile(rf"{_LEAD}(?:show|preview|open|read|what(?:'s| is) in)\s+(?:me\s+)?{_NAME}\W*$", re.I)


def _named(found: re.Match) -> str:
    return " ".join((found.group("n1") or found.group("n2") or "").split()).strip(" .")


def sections(text: str) -> list[str]:
    """"Aim, Method and Results" as its three section names."""
    parts = re.split(r"\s*(?:,|;|\band\b|\bthen\b)\s*", text or "", flags=re.I)
    return [p.strip(" .“”\"").capitalize() if p.islower() else p.strip(" .“”\"") for p in parts if p.strip(" .“”\"")]


def body(names: list[str]) -> str:
    """A template's markdown: a heading per section and room under each."""
    return "\n\n".join(f"## {n}" for n in names) + "\n"


def read(text: str) -> dict | None:
    """The template act `text` is, or None."""
    said = " ".join((text or "").split())
    if found := _SECTION.match(said):
        removes = found.group("verb").lower() != "add"
        return {"intent": "template_section", "name": _named(found), "section": found.group("section").strip(), "remove": removes}
    if found := _SHOW.match(said):
        return {"intent": "show_template", "name": _named(found)}
    if found := _DELETE.match(said):
        return {"intent": "delete_template", "name": _named(found)}
    if found := _MAKE.match(said):
        listed = found.group("sections") or found.group("listed") or ""
        return {"intent": "make_template", "name": found.group("name").strip()[:40], "sections": sections(listed)}
    return None


def _saved() -> list[dict]:
    from tessellate.core import deps

    return [dict(t) for t in deps.get_config().get_preference("custom_templates", []) or [] if isinstance(t, dict)]


def _find(name: str) -> dict | None:
    want = name.casefold().strip()
    return next((t for t in _saved() if str(t.get("name") or "").casefold() == want), None)


def _builtin(name: str) -> bool:
    return name.casefold() in {b.casefold() for b in BUILTIN_TEMPLATE_NAMES}


def _missing(name: str) -> dict:
    if _builtin(name):
        return {"line": f"“{name}” is a built-in template, so it is changed in Settings, Templates."}
    mine = ", ".join(f"“{t['name']}”" for t in _saved()[:6])
    return {"line": f"I found no saved template called “{name}”." + (f" Yours are {mine}." if mine else " Say “make a template called” a name to start one.")}


def plan(parsed: dict, c: dict) -> dict:
    """The line and card for one of `INTENTS`. `c` is `commands`' lending."""
    intent, name = parsed["intent"], parsed["name"]
    if intent == "make_template":
        return _plan_make(parsed, c)
    found = _find(name)
    if found is None:
        return _missing(name)
    if intent == "show_template":
        return {"line": f"The template “{found['name']}”:\n\n{found.get('content') or '(empty)'}"}
    if intent == "delete_template":
        label = f"Delete the template “{found['name']}”"
        return {"line": c["confirm"](label), "card": c["card"](label, [{"name": "drop_template", "arguments": {"name": found["name"]}}])}
    return _plan_section(found, parsed, c)


def _plan_make(parsed: dict, c: dict) -> dict:
    name = parsed["name"]
    if _builtin(name) or _find(name):
        return {"line": f"There is a template called “{name}” already. Say “add a section called” a name “to the {name} template” to change it."}
    if len(_saved()) >= LIMIT:
        return {"line": f"You have {LIMIT} saved templates, the most there can be. Delete one first."}
    names = parsed.get("sections") or ["Notes"]
    content = body(names)
    label = f"Make the template “{name}” with {len(names)} section{'' if len(names) == 1 else 's'}: {', '.join(names)}"
    return {"line": c["confirm"](label), "card": c["card"](label, [{"name": "save_template", "arguments": {"name": name, "content": content}}])}


def _plan_section(found: dict, parsed: dict, c: dict) -> dict:
    content, section = str(found.get("content") or ""), parsed["section"]
    heading = re.compile(rf"^#+\s*{re.escape(section)}\s*$", re.I | re.M)
    if parsed["remove"]:
        if not heading.search(content):
            return {"line": f"The template “{found['name']}” has no section called “{section}”."}
        parts = re.split(r"(?m)^(?=#+\s)", content)
        content = "".join(p for p in parts if not heading.match(p.split("\n", 1)[0]))
        label = f"Take the section “{section}” out of the template “{found['name']}”"
    else:
        if heading.search(content):
            return {"line": f"The template “{found['name']}” has a section called “{section}” already."}
        content = content.rstrip() + ("\n\n" if content.strip() else "") + f"## {section}\n"
        label = f"Add the section “{section}” to the template “{found['name']}”"
    step = {"name": "save_template", "arguments": {"name": found["name"], "content": content[:2000], "description": found.get("description", "")}}
    return {"line": c["confirm"](label), "card": c["card"](label, [step])}


def run_step(name: str, args: dict) -> dict:
    """`save_template` (make or change one) and `drop_template`, each with the Undo that puts the list back."""
    from tessellate.core import deps

    config = deps.get_config()
    saved = _saved()
    want = str(args.get("name") or "").strip()[:40]
    if not want:
        return {"error": "A template needs a name."}
    before = next((t for t in saved if t.get("name") == want), None)
    rest = [t for t in saved if t.get("name") != want]
    undo = {"tool": "save_template", "arguments": before} if before else {"tool": "drop_template", "arguments": {"name": want}}
    if name == "drop_template":
        config.set_preference("custom_templates", rest)
        return {"label": f"Deleted the template “{want}”", "undo": undo}
    item = {"name": want, "content": str(args.get("content") or "")[:2000], "description": str(args.get("description") or "")[:200]}
    if before is None and len(rest) >= LIMIT:
        return {"error": f"There can be {LIMIT} saved templates at most."}
    at = saved.index(before) if before else len(saved)
    config.set_preference("custom_templates", [*rest[:at], item, *rest[at:]])
    return {"label": f"{'Changed' if before else 'Saved'} the template “{want}”", "undo": undo}
