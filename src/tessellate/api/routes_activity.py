"""The Activity panel's own routes: what is running, what ended, the history,
and Stop. Split from `routes_tasks.py`, whose `collect()` it draws on.

Every row leaves here through `activity_names.dressed`, which names what the run
worked on (a note by its title, never by a number), says whose run it was, and
hides both while the note is private and the vault is locked."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from tessellate.api import activity_names
from tessellate.api.routes_tasks import MODEL_CALL_KINDS, _RUN_KINDS_IN_COLLECT, CancelTaskBody, _stop_model_calls, cancel_task, collect
from tessellate.core import deps, jobruns
from tessellate.core.deps import get_session

router = APIRouter(tags=["tasks"])


def _model_state() -> dict:
    """The chat model and whether the backend holds it in memory now."""
    try:
        provider = deps.get_ollama()
        model = deps.get_model_manager().chat_model()
    except Exception:  # noqa: BLE001  # no backend configured is a state, not a 500
        return {"model": "", "loaded": None, "stoppable": False}
    from tessellate.api import routes_models

    #: The bounded snapshot, not a live `/api/ps`: this route is polled, and a
    #: busy runner held a worker for 2 s a poll (audit 1029 H5).
    loaded = routes_models.loaded_snapshot() if callable(getattr(provider, "loaded_models", None)) else None
    is_loaded = None if loaded is None else any(name == model or name.split(":")[0] == model.split(":")[0] for name in loaded)
    return {"model": model, "loaded": is_loaded, "stoppable": loaded is not None}


#: The name the start-up housekeeping is queued under (`app.create_app`).
STARTUP_HOUSEKEEPING = "startup maintenance"


def activity_rows() -> list[dict]:
    """Every running job: `collect()`'s rows, the booked runs it does not
    draw, and what registered with `core/activity.py`."""
    from tessellate.core import activity, passes

    rows: list[dict] = []
    for task in collect():
        #: A ledger run's own row (`_ledger_rows`): drawn below from the run
        #: or from `activity`, which carries its Stop.
        if task.get("run_id") and task.get("name") == task["run_id"]:
            continue
        #: The app's own start-up housekeeping is not something the person started or waits on: under load it sat
        #: in the running bar for minutes (L-general-8517). Settings, Background jobs still lists it.
        if task.get("name") == STARTUP_HOUSEKEEPING:
            continue
        rows.append({
            "id": f"task:{task['kind']}:{task.get('name', '')}",
            "kind": task["kind"],
            "label": task["label"],
            #: A picture's job is named by its stored file name, which says nothing: `about` names it.
            "detail": "" if task.get("about") else task.get("detail", ""),
            "about": task.get("about") or [],
            "yours": task.get("origin") == "you",
            "progress": task.get("progress"),
            "started": task.get("started"),
            "queued": bool(task.get("queued")),
            "stoppable": bool(task.get("cancellable")),
            "run_id": task.get("run_id", ""),
            "lines": task.get("lines") or [{"text": line} for line in task.get("log") or []],
        })
    tracked = activity.snapshot()
    #: A job that registered with `activity` itself (an import, with Stop)
    #: is that row, not a second one from its run record.
    #: A pool job's row says `job-<kind>`, its run says `<kind>`: one job, one row (L-chat-810).
    covered = {row["kind"].removeprefix("job-") for row in rows + tracked} | set(passes.PASS_KINDS) | _RUN_KINDS_IN_COLLECT
    for live in jobruns.live():
        if live["kind"].removeprefix("job-") in covered:
            continue
        rows.append({
            #: One row per run: two model requests at once are two rows (audit 1206 #21).
            "id": f"run:{live['id']}" if live["kind"] == "ai-call" else f"run:{live['kind']}",
            "kind": live["kind"],
            "label": live["title"],
            "detail": live.get("detail", ""),
            "progress": live.get("progress"),
            "started": live.get("started"),
            "queued": False,
            #: A model request's Stop is the model's (`/activity/model/stop`).
            "stoppable": live["kind"] in MODEL_CALL_KINDS,
            "run_id": live["id"],
            "about": live["about"],
            "yours": live["origin"] == "you",
            "lines": live["lines"],
        })
    rows.extend(tracked)
    return rows


@router.get("/activity")
def list_activity(session: Session = Depends(get_session)) -> dict:
    """What is running now, each with Stop where Stop does something, and
    the chat model's state for "Stop the model"."""
    jobs, ended = activity_rows(), finished_rows()
    activity_names.dressed(session, deps.get_db(), jobs + ended)
    return {"jobs": jobs, "finished": ended, "model": _model_state(), "now": time.time()}


@router.get("/activity/history")
def activity_history(session: Session = Depends(get_session)) -> dict:
    """Every AI and background run the app remembers, newest first (L669):
    what started it, what it was, when, how long it took, how it ended and
    why. The runs in flight come first, then the stored history."""
    rows = [_history_row(run, "running") for run in reversed(jobruns.live()) if not jobruns.own_start_up(run)]
    rows.extend(_history_row(run, run.get("outcome", "completed")) for run in jobruns.history()
                if not jobruns.own_start_up(run, run.get("outcome", "completed")))
    return {"runs": activity_names.dressed(session, deps.get_db(), rows)}


def _history_row(run: dict, outcome: str) -> dict:
    return {
        "run_id": run.get("run_id") or run["id"], "kind": run["kind"], "label": jobruns.kind_label(run["kind"]) or run["label"],
        "title": jobruns.shown_title(run["kind"], run["title"]), "origin": jobruns.ORIGINS.get(run.get("origin", ""), ""), "why": run.get("why", ""),
        "yours": run.get("origin") == "you", "outcome": outcome, "result": run.get("detail", ""),
        "started": run.get("started"), "finished": run.get("ended"), "duration_ms": run.get("duration_ms"),
        "count": run.get("count", 1), "about": run.get("about") or [],
    }


#: Finished runs the Running tab lists under what is running, newest first.
FINISHED_ROWS = 20


def _finished_run_row(run: dict, report: dict | None) -> dict:
    """One ledger run as a Running-tab row, with the report it left, if any."""
    return {
        "id": f"run:{run['run_id']}",
        "kind": run["kind"],
        "label": run["label"],
        "title": run["title"],
        "detail": run.get("detail", ""),
        "outcome": run.get("outcome", "completed"),
        "origin": jobruns.ORIGINS.get(run.get("origin", ""), ""),
        "why": run.get("why", ""),
        "started": run.get("started"),
        "finished": run.get("ended") or 0.0,
        "duration_ms": run.get("duration_ms"),
        "count": run.get("count", 1),
        "about": run.get("about") or [],
        "yours": run.get("origin") == "you",
        "run_id": run["run_id"],
        "lines": run.get("lines") or [],
        "report": report.get("report") if report else None,
        "stoppable": False,
        "queued": False,
    }


def _report_twin(rows: list[dict], extra: dict) -> dict | None:
    """The reportless run row that the report job `extra` belongs to."""
    return next(
        (
            row for row in rows
            if not row.get("report") and row["kind"] == extra["kind"] and row["title"] == extra.get("title")
            and abs((row.get("finished") or 0.0) - (extra.get("finished") or 0.0)) <= 5.0
        ),
        None,
    )


def _merge_report_jobs(rows: list[dict], reports: dict) -> None:
    """A report job that kept no run of its own (an import opens its run
    beside it) lends that run its report; one whose run has left the ring
    is still a page to open."""
    from tessellate.core import activity

    for extra in activity.recent():
        if not extra.get("report") or (extra.get("run_id") and extra["run_id"] not in reports):
            continue
        twin = _report_twin(rows, extra)
        if twin is not None:
            twin["report"] = extra["report"]
            twin["detail"] = extra.get("detail") or twin["detail"]
        else:
            rows.append(extra)


def finished_rows(now: float | None = None) -> list[dict]:
    """What ended in the last half hour (INBOX 805: "when they are finished
    as well"): every run in the ledger with its outcome, start, end, length
    and lines, plus the activity jobs that left a report to open."""
    from tessellate.core import activity

    now = time.time() if now is None else now
    cutoff = now - activity.RECENT_SECONDS
    reports = {row.get("run_id"): row for row in activity.recent() if row.get("run_id")}
    rows = [
        _finished_run_row(run, reports.pop(run["run_id"], None))
        for run in jobruns.finished()
        if (run.get("ended") or 0.0) >= cutoff and not jobruns.own_start_up(run, run.get("outcome", "completed"))
    ]
    _merge_report_jobs(rows, reports)
    rows.sort(key=lambda row: row.get("finished") or 0.0, reverse=True)
    return rows[:FINISHED_ROWS]


@router.post("/activity/{job_id:path}/stop")
def stop_activity(job_id: str) -> dict:
    """Stop one job by the id `/activity` gave it; `model` unloads the chat
    model after stopping every answer that is using it."""
    from tessellate.core import activity

    if job_id == "model":
        stopped = activity.stop_kind("generation")
        state = _model_state()
        if not state["model"]:
            return {"status": "ok", "stopped": False, "detail": "No chat model is set, so there is nothing to stop."}
        unload = getattr(deps.get_ollama(), "unload", None)
        acted, detail = unload(state["model"]) if callable(unload) else (False, "This model server cannot unload its model.")
        return {"status": "ok", "stopped": acted or bool(stopped), "detail": detail}
    if job_id.startswith("task:"):
        _, kind, name = (job_id.split(":", 2) + ["", ""])[:3]
        if not kind or len(kind) > 40:
            return {"status": "ok", "stopped": False, "detail": "That job has already finished."}
        return cancel_task(CancelTaskBody(kind=kind, name=name))
    if job_id.startswith("run:"):
        if any(run["id"] == job_id[4:] and run["kind"] in MODEL_CALL_KINDS for run in jobruns.live()):
            return _stop_model_calls()
        return {"status": "ok", "stopped": False, "detail": "This job cannot be stopped part way; it will finish on its own."}
    stopped, detail = activity.stop(job_id)
    return {"status": "ok", "stopped": stopped, "detail": detail}
