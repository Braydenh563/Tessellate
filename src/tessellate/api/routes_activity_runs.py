"""The Activity panel's Agent runs, kept across a reload (L-chat-1113): `GET /activity/runs`,
`PUT /activity/runs/{run_id}` when a run ends, `DELETE` when the reader removes or clears one.
The browser draws a run step by step (agent-activity.js); this keeps what it drew, so a reload
lists the same finished runs instead of none."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.core import question_seal
from tessellate.core.database import ActivityRun
from tessellate.core.deps import get_session
from tessellate.repo import activity_runs

router = APIRouter(prefix="/activity/runs", tags=["activity"])

#: Rows kept, newest by end first: the panel shows 12 (`AGENT_RUN_LIMIT`), so a few clears still leave some.
KEEP_ROWS = 50
#: A run id as agent-activity.js mints it.
RunId = Path(pattern=r"^[A-Za-z0-9-]{1,40}$")


class StepIn(BaseModel):
    text: str = Field(default="", max_length=400)
    state: str = Field(default="", max_length=12)
    tools: list[str] = Field(default_factory=list, max_length=40)


class RunIn(BaseModel):
    kind: Literal["agent", "plan", "skill", "job"]
    name: str = Field(default="", max_length=400)
    icon: str = Field(default="", max_length=40)
    state: Literal["done", "failed", "stalled", "stopped", "paused"] = "done"
    detail: str = Field(default="", max_length=400)
    started: float = 0.0
    ended: float = 0.0
    steps: list[StepIn] = Field(default_factory=list, max_length=40)


def _row(run: ActivityRun) -> dict:
    return {
        "id": run.run_id, "kind": run.kind, "name": run.name, "icon": run.icon, "state": run.state,
        "detail": run.detail, "started": run.started, "ended": run.ended, "steps": run.steps or [],
    }


@router.get("")
def list_runs(limit: int = Query(KEEP_ROWS, ge=1, le=500), session: Session = Depends(get_session)) -> dict:
    """The kept runs, oldest first: the order the panel appends them in."""
    rows = activity_runs.newest(session, limit)
    return {"runs": [_row(run) for run in reversed(rows)]}


@router.put("/{run_id}")
def keep_run(body: RunIn, run_id: str = RunId, session: Session = Depends(get_session)) -> dict:
    """Keep one ended run, then prune to the newest `KEEP_ROWS`."""
    # An agent run is named by the question: stored as a question is (L-general-960).
    # Its steps and what it came to quote the same words (L-general-3094): the ones a job has quote nothing.
    name, detail, steps = body.name, body.detail, [step.model_dump() for step in body.steps]
    if body.kind == "agent":
        name = question_seal.seal(session, name, question_seal.TURN_HIDDEN)
    if body.kind != "job":
        detail, steps = question_seal.seal(session, detail, ""), question_seal.seal_rows(session, steps)
    activity_runs.keep(session, ActivityRun(
        run_id=run_id, kind=body.kind, name=name, icon=body.icon, state=body.state, detail=detail,
        started=body.started, ended=body.ended, steps=steps,
    ), KEEP_ROWS)
    session.commit()
    return {"ok": True}


@router.delete("/{run_id}")
def remove_run(run_id: str = RunId, session: Session = Depends(get_session)) -> dict:
    """Remove this run, or Clear finished and Clear failed, one id at a time."""
    activity_runs.remove(session, run_id)
    session.commit()
    return {"ok": True}
