"""The chips under a composed answer, made to continue the conversation (fable-composer-1110 F5).

`continue_chips` takes the composer's own next questions, cleans their subjects against the
notes, puts the frame's questions first (`ai/composer_chips`), and keeps only a chip that is
new to this chat (not the question just asked, not one asked before, and one whose answer is
not an answer already given) and that the composer can answer on the notes it read. A chip
that acts ("Remind me the day before") is kept as text: pressing it asks, and the usual
Confirm card does the rest. Used by the composed answer and the model's draft alike.
"""

from __future__ import annotations

import logging

from collections.abc import Callable

from tessellate.ai import composer, composer_chips, grounding

_log = logging.getLogger("tessellate.chat")
#: Chips that act or open, or read the turn before (L-chat-310): not tried against the notes. The week chip is
#: tried on its own window (`_week_lead`).
_NOT_TRIED = ("Open ", "Remind me", "What did I make or change that", "Tomorrow", "Friday", "In an hour", "Which is higher")
#: Whether the agenda holds anything for a week (first day, last day) past the given note ids (`week_holds_else`).
Week = Callable[..., bool]


def _asked(history: list[dict] | None, question: str) -> list[str]:
    return [question, *(str(t.get("question") or "") for t in history or [] if isinstance(t, dict))]


def _given(history: list[dict] | None, text: str) -> set[str]:
    return {composer_chips.lead(str(t.get("answer") or "")) for t in history or [] if isinstance(t, dict)} | {composer_chips.lead(text)}


def _answer_lead(chip: str, notes: list[dict], today, voice: str, says_cannot) -> str | None:  # noqa: ANN001
    """The first line `chip` would be answered with on `notes`, "" for a chip that acts or opens
    (not tried), None when the composer has no answer for it."""
    if chip.startswith(_NOT_TRIED) or not notes:
        return ""
    try:
        trial = composer.compose(chip, notes, today=today, voice=voice)
    except Exception:  # noqa: BLE001 - a chip that cannot be tried is not offered
        _log.warning("a follow-on chip could not be tried, so it is not offered: %r", chip, exc_info=True)
        return None
    text = str(trial.get("text") or "")
    return composer_chips.lead(text) if trial.get("grounding") and not says_cannot(text) else None


def week_reader(session):  # noqa: ANN001, ANN201
    """`week_holds_else` on this session, read when the week chip is tried."""
    return lambda first, last, shown: week_holds_else(session, first, last, shown)


def week_holds_else(session, first, last, shown: set) -> bool:  # noqa: ANN001
    """Whether the agenda `reminder_events` lays out for `first` to `last` holds a reminder, a goal or a dated note
    other than the `shown` ones: "What else is on that week?" is offered only then (L-chat-756)."""
    from tessellate.ai import composer_plan
    from tessellate.ai.composer_study import Ctx
    from tessellate.api.chat_extra import _goals, _notes, _reminders
    from tessellate.core import deps
    from tessellate.core.config import user_now

    now = user_now(deps.get_config()).replace(tzinfo=None)
    ctx = Ctx(question="", notes=_notes(session), now=now, reminders=_reminders(session), goals=_goals(session))
    found, _overdue = composer_plan.events(ctx, first, last)
    return any(e.note_id is None or e.note_id not in shown for e in found)


def _week_lead(result: dict, today, week: Week | None) -> str | None:  # noqa: ANN001
    """"" when "What else is on that week?" would name something past this turn's notes, else None (L-chat-756: it was
    offered on every dated answer and gave rent and uni days). The pressed chip is answered by the agenda reader over the
    notebook's dated notes and reminders (`chat_extra.reminder_events`), not this turn's notes, so the trial asks that
    reader's events for the week (`week`): one read, no compose (D28)."""
    days = composer_chips.week_days(result.get("frame") or {}, today)
    if week is None or days is None:
        return None
    try:
        return "" if week(days[0], days[1], set((result.get("frame") or {}).get("note_ids") or [])) else None
    except Exception:  # noqa: BLE001 - a chip that cannot be tried is not offered
        _log.warning("the week chip could not be tried, so it is not offered", exc_info=True)
        return None


def _candidates(result: dict, current: list[dict], today) -> list[tuple[str, list[dict]]]:
    """(chip, the notes to try it on): the frame's questions on the notes it names, then the composer's own."""
    frame, ids = result.get("frame") or {}, set((result.get("frame") or {}).get("note_ids") or [])
    scope = [n for n in current if n.get("source_id", n.get("id")) in ids] or current
    own = composer_chips.frame_chips(frame, current, str(result.get("text") or ""), today.isoformat())
    return [*((c, scope) for c in own), *((c, current) for c in result.get("next") or []), *((c, current) for c in composer_chips.week_chips(frame, today.isoformat(), str(result.get("text") or "")))]


def continue_chips(result: dict, question: str, history: list[dict] | None, current: list[dict], today, voice: str, says_cannot, week: Week | None = None) -> list[str]:  # noqa: ANN001
    """The chips to send under `result`, at most `MAX_CHIPS`; `week` tries the week chip."""
    vocab = composer_chips.vocabulary(current, result.get("frame") or {})
    titles = {composer_chips.norm(n.get("title") or "") for n in current}
    asked, given = _asked(history, question), _given(history, str(result.get("text") or ""))
    kept: list[str] = []
    for chip, notes in _candidates(result, current, today):
        if len(kept) >= composer_chips.MAX_CHIPS:
            break  # a full turn tries no more: each trial is a whole compose (D28)
        chip = composer_chips.clean(chip, vocab, titles)
        if not chip or composer_chips.kind(chip) in {composer_chips.kind(k) for k in kept} or composer_chips.spent(chip, asked):
            continue
        said = _week_lead(result, today, week) if chip == composer_chips.WEEK_CHIP else _answer_lead(chip, notes, today, voice, says_cannot)
        if said is None or (said and said in given):
            continue
        given.add(said)  # two chips with one answer are one chip
        kept.append(chip)
    return kept[: composer_chips.MAX_CHIPS]


def shows_first(composed: dict) -> bool:
    """Whether the composed draft is sent ahead of a model's answer (`composed_preview`): it must quote the notes
    and not be mostly the app's reading of pictures, since that draft would flash a claim the notebook does not
    make (P1). The judgement is `grounding.composed_support`'s, the one that marks the finished answer."""
    rows = composed.get("grounding") or []
    return bool(rows) and not grounding.composed_support(composed.get("support"), rows)["low"]
