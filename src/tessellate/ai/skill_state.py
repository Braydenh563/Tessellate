"""What a skill run carries from step to step (split from skill_runner.py, L624): the
bounds on the carried state and the functions that fold a tool event's touched notes,
tags and read ids into it. Plain dicts and lists, no session, no model."""

from __future__ import annotations

#: How much of a tool's own result the carried state remembers. One line, so a
#: later step can see *what* the last call came back with without the whole
#: payload being resent on every round of every step after it.
STATE_RESULT_CHARS = 200

#: How many ids or tags the state tracks in total. The state line itself names
#: fewer (see `skills.MAX_STATE_IDS`); this is the ceiling on what a long run
#: accumulates in memory before it starts forgetting the oldest.
MAX_STATE_TRACKED = 40

#: How many note ids a run's `seen_ids` ledger holds (Brief 13). Deliberately
#: far larger than `MAX_STATE_TRACKED`, because the two answer different
#: questions: that one is "which notes is this run talking about", where a
#: forgotten oldest id costs a little precision, and this one is "how much of
#: the notebook has this run actually looked at", where forgetting is the
#: failure. Ints only, and nothing but the count reaches a prompt.
MAX_SEEN_TRACKED = 2000

#: **How many times one step may call its tool to page through a read.**
#: CHAT_PLAN decision 10's "up to N tool calls (default 6)". A step that has
#: paged this many times and still has pages left is reading something far
#: larger than a step was meant to cover; the run says so rather than spending
#: the rest of its budget on page seven.
MAX_PAGES_PER_STEP = 6

#: Argument names that carry tags. A name rule rather than a per-tool table for
#: the same reason `tools.call_example` builds itself from the schema: a tool
#: added later is covered without anyone remembering to come back here.
#:
#: `new` is deliberately **not** in this list, though `rename_tag(old, new)`
#: puts a tag there: `rename_category` has the same argument and puts a
#: category name in it, and this state is read back to the model as fact. A
#: tag that is missing costs a little precision; a category listed as a tag is
#: a wrong fact in the prompt, which is the more expensive of the two. See
#: `_tag_arguments` for the narrow case where `new` is read after all.
_TAG_ARGUMENT_KEYS = ("tags", "tag", "add")


def _tag_arguments(event: dict) -> tuple[str, ...]:
    """Which of a tool call's arguments name tags, for this particular call."""
    if "tag" in str(event.get("tool") or ""):
        # `rename_tag`, `delete_tag`, `tag_note`, the tag tools, where `new`
        # is a tag by definition.
        return (*_TAG_ARGUMENT_KEYS, "new")
    return _TAG_ARGUMENT_KEYS


def _remember(state: dict, key: str, value) -> None:
    """Add one value to a list in the state, newest last and no duplicates.

    A value seen again moves to the end: the state line names the newest
    (`skills.state_line`), and a note a later step read is the one it is
    talking about. Kept in first-seen order, Find loose ends' write-up was
    shown the first page of `list_notes` instead of the eight candidates it
    had just read, and fetched those (owner's eval, 2026-11-29)."""
    seen = state.setdefault(key, [])
    if value in seen:
        seen.remove(value)
    seen.append(value)
    if len(seen) > MAX_STATE_TRACKED:
        del seen[0]


def _absorb(state: dict, event: dict) -> None:
    """Fold one tool event into the run's structured state.

    **The third structural cause of the reported failure** (see this module's
    header and AGENT_SKILLS_REFORM.md): only prose used to cross a step
    boundary, so a step told to act on "those notes" got a sentence about them
    rather than their ids, and either re-searched, finding a different set , 
    or guessed. What a tool actually touched is already on the event, because
    the chat transcript needs it for the same reason; this keeps it.
    """
    if event.get("type") != "tool":
        return
    _absorb_touched(state, event.get("touched"))
    _absorb_tags(state, event)
    if not event.get("ok"):
        # A failed call touched nothing and read nothing. Recording it as
        # "last tool run" would tell the next step a lie in one word.
        return
    _absorb_seen(state, event.get("seen"))
    if event.get("tool"):
        state["last_tool"] = event["tool"]
    summary = event.get("result_summary")
    if isinstance(summary, str) and summary.strip():
        state["last_tool_result"] = summary[:STATE_RESULT_CHARS]


def _absorb_touched(state: dict, touched) -> None:  # noqa: ANN001
    for item in touched or []:
        if not isinstance(item, dict) or not isinstance(item.get("id"), int):
            continue
        _remember(state, "document_ids" if item.get("kind") == "document" else "note_ids", item["id"])


def _absorb_tags(state: dict, event: dict) -> None:
    arguments = event.get("arguments")
    if not isinstance(arguments, dict):
        return
    for key in _tag_arguments(event):
        value = arguments.get(key)
        for tag in value if isinstance(value, list) else [value]:
            if isinstance(tag, str) and tag.strip():
                _remember(state, "tags", tag.strip())


def _absorb_seen(state: dict, seen) -> None:  # noqa: ANN001
    # Every note this read returned, uncapped by the chip limit: the ledger a
    # paging step is judged against (`_pages_left`), and the one number the
    # state line carries so the model can tell page one from the whole
    # notebook.
    #
    # A list and a linear membership test rather than a set, deliberately:
    # the whole `state` dict is yielded on the `result` event and serialised
    # straight to NDJSON, and a set there is a `TypeError` at the last line of
    # a run that did everything right. Order is also what makes the ledger
    # readable. Two thousand ints against a page of twenty is nothing.
    ledger = state.setdefault("seen_ids", [])
    for note_id in seen or []:
        if not isinstance(note_id, int) or note_id in ledger:
            continue
        if len(ledger) >= MAX_SEEN_TRACKED:
            break
        ledger.append(note_id)


def _absorb_change(state: dict, change: dict) -> None:
    """The ids a *write* touched, kept apart from the ids a read merely saw."""
    for field, key in (("note_id", "note_ids"), ("document_id", "document_ids")):
        if isinstance(change.get(field), int):
            _remember(state, key, change[field])
            _remember(state, "touched", change[field])
