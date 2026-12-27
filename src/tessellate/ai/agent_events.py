"""The agent loop's tool events (split from agent_turn.py, L624): the `tool`
event for one finished call and the chip-then-card sequence the chat draws.
Text unchanged; it imports `agent_policy` and `cards` and nothing above."""

from __future__ import annotations

import re
from collections.abc import Iterator

from tessellate.ai import answer_layout, cards, tool_says, tools
from tessellate.ai.agent_policy import (
    _WRITE_TOOLS,
    _result_summary,
    _seen_ids,
    _tool_sources,
    _touched_items,
)
from tessellate.core.sentence_end import SENTENCE_END


def _web_why(name: str, result: dict) -> str:
    """A web step's own reason, which is written for the person (the site refused, no connection); every other
    tool's error is a note to the model and stays in the row's detail."""
    said = re.split(SENTENCE_END + r"\s", str(result.get("error") or ""))[0].rstrip(".") if name in tools.ONLINE_TOOLS else ""
    return said if len(said) <= 110 else ""


#: The goals, reminders and contacts a result lists, by its key, and the one a tool's `id` is, by the tool.
_LISTS_READ = {"goals": "goal", "reminders": "reminder", "events": "reminder", "open_reminders": "reminder", "contacts": "contact"}
_ID_IS = {"edit_goals": "goal", "edit_contacts": "contact", "set_reminder": "reminder", "complete_reminder": "reminder",
          "delete_reminder": "reminder", "add_event": "reminder"}
_HELD_KINDS = frozenset(_LISTS_READ.values())


def rows_read(name: str, result: dict) -> list[dict]:
    """Which goals, reminders and contacts this call named, as {kind, id}: an answer that drew on one is held with it
    when it is shut away (`entry/private_answers.py`), whatever words the answer used."""
    if not isinstance(result, dict):
        return []
    found = [(_ID_IS.get(name), result.get("id")), ("goal", result.get("goal"))]
    for key, value in result.items():
        for row in value if isinstance(value, list) else ():
            if isinstance(row, dict):
                said = row.get("kind")
                found.append((_LISTS_READ.get(key) or (said if said in _HELD_KINDS else None), row.get("id")))
    #: An edit that sets a step's reminder answers with the reminder's id and the goal beside it.
    if name == "edit_goals" and isinstance(result.get("goal"), int):
        found[0] = ("reminder", result.get("id"))
    return [{"kind": kind, "id": ref} for kind, ref in dict.fromkeys((k, i) for k, i in found if k and type(i) is int)]


def _tool_event(name: str, arguments: dict, result: dict) -> dict:
    """The `tool` event for one finished call: what the chat's chip, the
    Sources panel, the live action line and `skill_runner` read. Lifted
    from `_run_and_record` (ARCH-22)."""
    return {
        "type": "tool",
        #: **The tool's own name.** The front end has always tried
        #: to read it (`SOURCE_TOOLS[event.tool || event.name]`,
        #: app.js) and it was never sent, so every web page and
        #: every file this app read was silently missing from the
        #: answer's Sources panel: a feature that could not have
        #: worked once.
        "tool": name,
        "label": tool_says.failed(name, str(result["error"]), why=_web_why(name, result)) if result.get("error") else result.get("label") or tool_says.done(name),
        "ok": "error" not in result,
        #: A write that went through: the chat asks before Regenerate or
        #: Edit re-runs a turn that made a change (INBOX audit E2).
        "wrote": name in _WRITE_TOOLS and "error" not in result and not result.get("dry_run"),
        "error": result.get("error"),
        #: Why it failed, when a front end acts on the cause (`searxng_down`).
        **({"reason": result["reason"]} if result.get("reason") else {}),
        #: The page a browser tool put in front of the model: the chat opens it in the web panel.
        **({"panel_url": result["panel_url"]} if name.startswith("browser_") and result.get("panel_url") else {}),
        #: What only the page can do for a result: apply a device setting, start a download (L-chat-403, 404).
        **({"client": result["client"]} if isinstance(result.get("client"), dict) else {}),
        "arguments": arguments,
        #: Titles, addresses and one line each of what was read,
        #: see `_tool_sources`. This is what the Sources panel
        #: draws its cards, previews and links from.
        "sources": _tool_sources(name, result),
        # UI display only: the version fed back to the model as
        # conversation context is `payload` below, with its own
        # separate, real token budget (`result_cap`). This is just
        # what the chat transcript's tool-call disclosure shows,
        # and that box already scrolls (.tool-chip-result, 12rem
        # max-height): 300 chars cut it down to a couple of
        # lines for no reason tied to cost. Reported live: "make
        # the tool call output view a scrollable text box rather
        # than it being truncated", the box already was one;
        # this is what was starving it. 4000 is generous enough
        # that raw JSON from a typical note/search/fetch result
        # reads in full, while still bounding a pathological
        # single result (a huge page fetch) from bloating the
        # SSE event.
        "result_summary": _result_summary(result),
        # What this call actually touched, for the chat's live
        # action line: see `_touched_items`.
        "touched": _touched_items(result),
        "read": rows_read(name, result),
        #: **The ids this read returned, and whether there are
        #: more pages of them** (Brief 13; CHAT_PLAN decision 10).
        #: A paging read already tells the *model* there is more
        #: (`note_to_model`, `next_offset`); nothing told the
        #: *app*, so `skill_runner` could only see that a tool had
        #: been called once and ticked the step off with four
        #: fifths of the notebook unread. Read off the result here
        #: rather than parsed back out of `result_summary` in the
        #: runner: the shape is this module's to know, and a
        #: regex over a truncated JSON blob is the version of this
        #: that breaks silently.
        "seen": _seen_ids(result),
        "more": bool(result.get("has_more")),
        "next_offset": result.get("next_offset"),
        #: **The same call, as things with actions** (PLAN.md §4
        #: A1). `touched` is notes and documents; this is all five
        #: kinds: a file, a board and a reminder are equally
        #: openable and had no representation at all. Kept beside
        #: `touched` rather than replacing it because a saved
        #: transcript from before this existed has only `touched`,
        #: and `skill_runner._absorb` reads it to carry ids across
        #: a run's steps.
        "cards": cards.result_cards(name, result),
    }


def _tool_events(event: dict, result: dict) -> Iterator[dict]:
    """The tool's chip, then the card it asks the chat to draw beside it."""
    if result.get("proposal"):
        # `save_user_preference` no longer saves anything: it asks.
        # The row exists but is inactive and flagged `proposed`, and
        # it stays out of every system prompt until somebody says
        # yes. Carrying the id and the text on the event is what
        # lets the chat draw the accept/decline card next to the
        # tool chip, so the answer is given where the suggestion was
        # made rather than three clicks away in Settings.
        event["proposal"] = result["proposal"]
    yield event
    if isinstance(result.get("layout"), dict):
        #: A records read (`read_records`, L-chat-634): the block the page draws under the model's answer,
        #: the one the same question draws with no model.
        yield answer_layout.event(result["layout"])
    if result.get("act_card"):
        #: A model's act (`propose_act`, decision 53): the registry's own card,
        #: drawn as a typed act's is, waiting for Confirm; nothing ran.
        yield result["act_card"]
