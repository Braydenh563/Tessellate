"""The agent's turn in the stream: its events, its first event, a starter
read, and the stop a client can send.

Moved whole from `routes_chat.py` (audit AR3, gods-1101): the code is
unchanged, and `routes_chat` re-exports every name here that anything
reads, so `routes_chat._agent_events` still works. Imports run one way, down the
layer list in `routes_chat.py`'s docstring, never back to `routes_chat`.
"""

from __future__ import annotations

import asyncio
import contextvars
import json
import logging
import re
from collections.abc import Iterator
from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from tessellate.ai import act_steps, acts, agent_policy, budget as run_budget, commands, composer_compose, consent_store, edit_lock
from tessellate.ai import skill_runner, starter_acts, tools
from tessellate.ai.lazy import LazyModule
from tessellate.ai.tools import tool_off
from tessellate.api.chat_request import ChatRequest, _StreamRequest, _in_full, _small_model_mode
from tessellate.core import deps, stream_steps
from tessellate.entry import manager
from tessellate.core.logbuffer import safe_value

agent = LazyModule("tessellate.ai.agent")



def _starter_read(req: _StreamRequest, model_ready: bool) -> tuple[str, dict] | None:
    """A popup agent starter the engine answers when no model can (AGENT_SKILLS_REFORM
    "Deepened 2026-10-10" row 1); with a model the agent has it."""
    if model_ready or req.skill or req.body.notes_only:
        return None
    return starter_acts.read(req.question)


_DRY_RUN_LEAD = re.compile(r"dry[ -]?run[ \t]*:[ \t]*", re.I)


def with_dry_run(body: ChatRequest) -> ChatRequest:
    """L-chat-841: "dry run: <ask>" is the agent describing what it would change, changing nothing."""
    q = body.question.lstrip()
    if (lead := _DRY_RUN_LEAD.match(q)) and (rest := q[lead.end() :].lstrip()):
        body.dry_run, body.question = True, rest
    return body


def _agent_events(req: _StreamRequest, prepared: dict, tools_provider) -> Iterator[dict]:  # noqa: ANN001
    """The event stream of a skill run or an agent turn for this request.

    Lifted from `_stream_lines` with no behaviour change (audit 2026-10-05,
    ARCH-22: it was 334 lines)."""
    shared = {
        "style": prepared["style"],
        "profile": prepared["profile"],
        "history": req.history,
        "persona_prompt": req.persona_prompt,
    }
    if req.skill:
        # A skill runs step by step, the runner emits the plan, ticks
        # each step, and ends with what changed. Its first event has
        # the same meaning as the agent's, so the fallback below is
        # unchanged.
        agent_events = skill_runner.run_skill(
            req.session,
            req.skill["skill"],
            req.body.skill_inputs or {},
            prepared["notes"],
            req.model_manager,
            req.ollama,
            start_at=req.body.skill_from_step,
            only_step=req.body.skill_only_step,
            step_text=req.body.skill_step_text,
            clean_sig=req.body.skill_clean_sig,
            manual=req.body.skill_manual,
            manual_note=req.body.skill_manual_note,
            small_model=_small_model_mode(),
            # The run's own budget (Brief 13), read from the user's
            # settings here rather than inside the runner so that the
            # runner stays testable without app state and so a caller
            # with its own budget (an eval, a background job) can pass
            # one instead.
            #: The step count goes with it: the token allowance is per
            #: step, and a nine-step skill held to one step's worth is how
            #: a correct run came to stop after three of them.
            #: And the skill's own declared caps on top (Phase E, decision 3).
            budget=_stoppable(run_budget.for_skill(deps.get_config(), req.skill["skill"]), req),
            **shared,
        )
    elif not req.allowed_tools and (off := tool_off.switched_off_line(_in_full(req))):
        #: Said before any model call (L-chat-2), not as a refusal after the model tried.
        agent_events = iter([{"type": "answer", "delta": off}])
    elif tools_provider is req.ollama and not agent_policy.size_tier(asked := req.model_manager.chat_model()).tools:
        agent_events = iter([agent_policy.too_small_event(asked)])
    else:
        agent_events = _budgeted(
            req,
            agent.run_agent,
            req.session,
            _in_full(req),
            prepared.get("model_notes", prepared["notes"]),
            req.model_manager,
            tools_provider,
            mode=req.mode,
            allowed_tools=req.allowed_tools,
            images=req.images,
            image_context=req.image_context,
            why=_in_full(req),
            dry_run=req.body.dry_run,
            **shared,
        )
    return agent_events


def _budgeted(req: _StreamRequest, turn, *args, **kwargs) -> Iterator[dict]:  # noqa: ANN001, ANN002, ANN003
    """An agent turn inside its own budget: a skill run's checks of tokens, calls and Stop (L-chat-3673)."""
    with run_budget.spending(_stoppable(run_budget.for_turn(deps.get_config()), req)):
        yield from turn(*args, **kwargs)


def _first_agent_event(req: _StreamRequest, agent_events: Iterator[dict]) -> dict | None:
    """The stream's first event, or an answer saying what went wrong if the
    run failed before it could yield one. Lifted from `_stream_lines` (ARCH-22)."""
    # Everything `agent.run_agent`/`skill_runner.run_skill` themselves
    # expect to go wrong (OllamaError, ToolsUnsupportedError) is
    # already caught inside them and turned into a real event, this
    # is the outer boundary, for whatever isn't. Reported directly: a
    # skill run that "failed before even completing the first step
    # ... no answer and no tool call", an exception here had nothing
    # catching it, so it killed the generator and the stream just
    # ended with nothing rendered, no error, the plan card (if any)
    # never even reaching the page. Silence was the bug, not the
    # underlying failure, which is why this doesn't try to guess
    # which failure it was, it says what actually happened and stays
    # on stage instead of vanishing.
    try:
        first = next(agent_events, None)
    except Exception as exc:  # noqa: BLE001  # the outer boundary
        logging.getLogger("tessellate.chat").exception(
            "%s: unhandled error before the first event: %s",
            "skill run" if req.skill else "agent turn",
            exc,
        )
        first = {
            "type": "answer",
            # CodeQL #419, the same finding as #296 one branch over: this
            # arm was written before `safe_value` existed and kept `exc`'s
            # own str(), which can carry a file path or a connection
            # detail out to the browser. The sanitiser the mid-stream arm
            # below already trusts.
            "delta": (
                "It could not start: "
                f"{safe_value(exc)}"
            ),
        }
    return first


#: L-chat-357: how often a silent wait on the model is reported to the page.
HEARTBEAT_SECONDS = 5.0


async def stop_when_gone(stop, lines, heartbeat: float = 0.0):  # noqa: ANN001
    """The stream's lines, with the browser's Stop (or a closed tab) made the
    model's Stop (audit 1028 E3). Starlette cancels this generator when the
    client goes; the abort used to end only the HTTP response, so the model
    kept generating to the end and the next question queued behind it. The
    cancel sets the stream's stop flag, which cuts the upstream request
    (`activity.stop_aware`); the sync generator is closed once its current
    step returns, so its `finally` blocks run.

    **Why an async generator at all** (L889, measured on Starlette 1.10 with uvicorn 0.54): a sync
    generator handed to StreamingResponse is never closed when the client goes, so its `finally`
    (the model's connection, the Activity row) waited for the whole stream to be read (a Stop 1 s
    into a 15.7 s pass left the model writing to the end); an async generator's `finally` runs
    within a second. `stop` is the StopEvent the stream's job was started with
    (`activity.tracked_stream(stop_event=...)`).

    `heartbeat` seconds (L-chat-357): while one step is still waiting on the model, a
    `{"type": "waiting", "seconds": n}` line goes out that often, so the page can say
    "still waiting, n s" instead of sitting silent for a minute."""
    source = iter(lines)
    done = object()
    #: One context for every step (L-chat-3673): the threadpool gives each call its own copy, so a scope the
    #: generator opened (a run's budget, with its Stop) was gone on the second event.
    kept = contextvars.copy_context()

    def step():  # noqa: ANN202
        #: Listed while it runs: the engine is not disposed under it (core/stream_steps.py).
        with stream_steps.running(stop):
            return kept.run(next, source, done)

    def close_after(finished) -> None:  # noqa: ANN001 - the step's future
        if not finished.cancelled():
            finished.exception()  # read, so asyncio does not log it as never retrieved
        kept.run(_close_quietly, source)

    task = None
    try:
        while True:
            task = asyncio.ensure_future(run_in_threadpool(step))
            waited = 0.0
            while heartbeat and not (await asyncio.wait({task}, timeout=heartbeat))[0]:
                waited += heartbeat
                yield json.dumps({"type": "waiting", "seconds": int(waited)}) + "\n"
            line = await asyncio.shield(task)
            task = None
            if line is done:
                return
            yield line
    finally:
        #: Two ways out besides the end. A cancel while a step runs in the worker thread: the
        #: source closes once that step returns. A cancel that lands in the server's own `send`
        #: leaves this generator suspended at `yield`; Starlette 1.10 never acloses it, so it is
        #: finalized when dropped, and nothing else would close the source (the model's stream
        #: stayed open until the loop shut down, leg 1 on 38c73e48d). Close it here then.
        stop.set()
        if task is None or task.done():
            kept.run(_close_quietly, source)
        else:
            task.add_done_callback(close_after)


def _close_quietly(source) -> None:  # noqa: ANN001
    close = getattr(source, "close", None)
    try:
        if close is not None:
            close()
    except Exception as exc:  # noqa: BLE001 - the turn has ended; nothing waits on this
        logging.getLogger("tessellate.chat").debug("chat: closing the stopped stream failed: %s", exc)


def _stoppable(spend, req):  # noqa: ANN001, ANN202
    """The run's budget, wired to this turn's Stop."""
    spend.stop_event = req.stop
    return spend


def _refuse_if_off(names) -> None:
    """A tool switched off in Settings is refused for that reason. It used to
    reach `_refuse_failed`, whose sentence ("the note may have changed") is
    about a different cause and sent the person looking in the wrong place."""
    if not all(tools.tool_enabled(name) for name in names):
        raise HTTPException(status_code=409, detail="That tool is turned off in Settings, Tools it can use.")


def _refuse_failed(name: str, result: dict) -> None:
    """A failed confirmed call is a 400 with a sentence about the click.
    `result["error"]` is written for the model (it names the tool and its
    arguments), so it goes to the log, not to the person."""
    if "error" not in result:
        return
    logging.getLogger("tessellate.chat").warning(
        "confirmed tool %r failed: %s", safe_value(name, 40), safe_value(result["error"], 300)
    )
    raise HTTPException(
        status_code=400,
        detail="That couldn't be done. The note or item may have changed since you asked, so check it and try again.",
    )


def _undo_steps(undo) -> list[dict]:  # noqa: ANN001
    """A tool's undo (`{tool, arguments}`, or a batch of them) as the steps an Undo row posts."""
    one = undo.get("steps") if isinstance(undo, dict) and undo.get("tool") == "batch" else [undo]
    return [{"name": u["tool"], "arguments": u.get("arguments") or {}} for u in one if isinstance(u, dict) and u.get("tool") in commands.RUNNABLE]


def run_card_events(session, label: str, steps: list[dict], skipped: list[dict], say: dict | None, consent_id: str = "") -> list[dict]:  # noqa: ANN001
    """An act card's steps run, in the card's own words, with Undo: what Confirm and a
    typed yes both show. `consent_id` names the card a typed yes settles."""
    done = acts.run_said(session, label, steps, skipped, say)
    if done["ok"]:
        consent_store.note_latest(label, done["undo"])
    return [
        {"type": "answer", "delta": done["summary"]},
        {"type": "act", "label": label, "steps": steps, "skipped": skipped, "notice": "", "done": True, "settle": bool(consent_id), "consent_id": consent_id,
         "summary": done["summary"], "undo": done["undo"], "open": done.get("open")},
        *_made_frame(steps if done["ok"] else [], done["undo"]),
    ]


def _made_frame(steps: list[dict], undo: list[dict] | None) -> list[dict]:
    """The turn's frame after a done act: what it made or changed, so "it" next turn is that thing (L-chat-944)."""
    from tessellate.ai import frame_refs

    made = frame_refs.made(steps, undo)
    return [{"type": "frame", "frame": made}] if made else []


def _typed_tool_events(session, tool: dict | None, consent_id: str, label: str) -> list[dict] | None:  # noqa: ANN001
    """A typed yes on a parked tool call: the run, with the Undo row and refresh Confirm gives, or None."""
    if not (tool and str(tool.get("name") or "") in tools.TOOLS and tools.tool_enabled(str(tool["name"]))):
        return None
    result = tools.execute_tool(session, str(tool["name"]), tool.get("arguments") or {})
    if "error" in result:
        logging.getLogger("tessellate.chat").warning("typed-confirmed tool %r failed: %s", safe_value(str(tool["name"]), 40), safe_value(result["error"], 300))
        return None
    result = {**result, "undo": act_steps.lock_undo(session, str(tool["name"]), tool.get("arguments") or {}, result.get("undo"))}
    summary = acts.done_line(str(result.get("label") or label), label)
    steps = [{"name": tool["name"], "arguments": tool.get("arguments") or {}}] if tool["name"] in commands.RUNNABLE else []
    return [
        {"type": "answer", "delta": summary},
        {"type": "act", "label": label, "steps": steps, "skipped": [], "notice": "", "done": True, "settle": True, "consent_id": consent_id,
         "summary": summary, "undo": _undo_steps(result.get("undo"))},
        *_made_frame(steps, _undo_steps(result.get("undo"))),
    ]


def _declined_events(session, label: str, what: str, consent_id: str) -> list[dict]:  # noqa: ANN001
    """A typed no: the refusal is logged, the card settles and nothing is written."""
    if session is not None:
        manager.log_action(session, "ai_declined", "chat", detail=f"{label[:200]} (card declined)", actor=f"ai:declined@{deps.get_model_manager().chat_model()}"[:60])
        session.commit()
    return [
        {"type": "answer", "delta": f"Cancelled: {what.rstrip('.')}. Nothing was changed."},
        {"type": "act", "cancel": True, "label": label, "consent_id": consent_id},
    ]


def _runnable_steps(proposal: dict | None) -> bool:
    """An act's own steps, every one of them a command Confirm may run."""
    steps = (proposal or {}).get("steps")
    return bool(steps) and all(str(step.get("name") or "") in commands.RUNNABLE for step in steps)


def _still_open(session, found: dict) -> str:  # noqa: ANN001
    """Why a yes to this card runs nothing and leaves it open, unspent: "" when it runs."""
    held = consent_store.peek(found["id"]) if found["verdict"] == "yes" else None
    if held and held.get("form"):  # a yes fills nothing in
        return f"The form is still open: fill it in, then press {held['form']['submit']}."
    if held and found.get("only") is not None and not acts.picked(held.get("steps") or [], found["only"]):
        return "Nothing is ticked on that card, so nothing was changed."
    tool = (held or {}).get("tool") or {}
    if edit_lock.stale(session, str(tool.get("name") or ""), tool.get("arguments") or {}):
        return f"{edit_lock.SAID[tool['name']]} The card is still open: press Allow on it to see both versions."
    return ""


def consent_events(session, found: dict) -> list[dict]:  # noqa: ANN001
    """The events for a typed yes or no to the card that waits (`ai/consent.py`).

    No drops the card and writes nothing. Yes runs what the server parked under
    the card's id when it was drawn (`ai/consent_store.py`), by the same doors
    Confirm uses (`commands.RUNNABLE` for an act's steps, the registry for a
    parked tool call), with the same Undo and refresh, and settles the card so
    it is not pressed twice. What the page sends is never what runs."""
    if waits := _still_open(session, found):
        return [{"type": "answer", "delta": waits}]
    proposal = (consent_store.decline if found["verdict"] == "no" else consent_store.take)(found["id"])
    label = str((proposal or {}).get("label") or found["label"])
    what = label[:1].lower() + label[1:]
    if found["verdict"] == "no":
        return _declined_events(session, label, what, found["id"])
    if proposal and proposal.get("handoff"):
        #: The page's own skill or plan card: the hand-over goes again, already agreed, and the card settles.
        return [
            {"type": "answer", "delta": f"Starting: {what.rstrip('?.')}."},
            {"type": "act", "settle": True, "label": label, "consent_id": found["id"]},
            {**proposal["handoff"], "consented": True},
        ]
    if _runnable_steps(proposal):
        steps = acts.picked(proposal["steps"], found.get("only"))
        return run_card_events(session, acts.picked_label(label, len(steps), len(proposal["steps"])), steps, proposal["skipped"], proposal.get("say"), found["id"])
    if (ran := _typed_tool_events(session, (proposal or {}).get("tool"), found["id"], label)) is not None:
        return ran
    return [{"type": "answer", "delta": composer_compose.said_plain("card_gone", what)}]
