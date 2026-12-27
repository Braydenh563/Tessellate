"""The background job tables: what ran last, what is running, and the queue that outlives the process; re-exported by `core/database.py`."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Float, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from tessellate.core.database_base import Base, DateTime, SealedJSON, SealedTitle, stamp


class JobRun(Base):
    """The last run of each kind of background or on-demand job (INBOX 438).

    **One row per `kind`, not one per run.** The question this answers is
    "when did the search index last rebuild, and did it work?", which is a
    lookup by kind; a history of every run is `core/taskhistory.py`'s ring
    and the audit log's job, and a table that grows by one row per upload
    would need a cleanup job this one does not. Written only through
    `core/jobruns.py`'s `job_run`, so every job reports the same shape.

    `status` is "running", "ok", "failed" or "cancelled". A person stopping a
    job is not a failure, and reporting it in red teaches people to ignore
    red. `result` is the one-line success summary ("indexed 412 notes") and
    `error` the one-line reason a run failed; at most one of them is set.
    """

    __tablename__ = "job_runs"

    kind: Mapped[str] = mapped_column(String(40), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    status: Mapped[str] = mapped_column(String(12), default="running")
    result: Mapped[str] = mapped_column(String(400), default="")
    error: Mapped[str] = mapped_column(String(400), default="")
    duration_ms: Mapped[float | None] = mapped_column(Float, default=None)


class JobRunLog(Base):
    """One finished run, kept across restarts (L-world-class-570).

    `JobRun` is the last run of each kind; this is the History tab's list of
    every run, with its origin, why and process lines, so a restart no longer
    empties it. Written at a run's finish from `core/jobruns.py`'s ledger entry
    and pruned there (`jobruns.KEEP_ROWS` rows, `KEEP_DAYS` days by the
    person's own clock), so it cannot grow without end.
    """

    __tablename__ = "job_run_log"

    run_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), default="")
    #: A chat run's quote the question: sealed with a vault (L-general-960, `jobrun_log.persist`).
    title: Mapped[str] = mapped_column(SealedTitle(400, locked="A private question"), default="")
    label: Mapped[str] = mapped_column(SealedTitle(400, locked="A private question"), default="")
    origin: Mapped[str] = mapped_column(String(20), default="")
    why: Mapped[str] = mapped_column(String(400), default="")
    outcome: Mapped[str] = mapped_column(String(12), default="completed")
    detail: Mapped[str] = mapped_column(SealedTitle(400), default="")
    started: Mapped[float] = mapped_column(Float, default=0.0)
    ended: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    duration_ms: Mapped[float | None] = mapped_column(Float, default=None)
    count: Mapped[int] = mapped_column(Integer, default=1)
    #: A chat run's lines quote what was looked for: sealed with its title (L-general-3094).
    lines: Mapped[list] = mapped_column(SealedJSON, default=list)
    #: What it worked on, `[kind, id]` pairs (`core/run_about.py`): never a name.
    about: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    #: The person's own clock when it ended: what the 30-day prune reads.
    logged_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class ActivityRun(Base):
    """One Agent runs row of the Activity panel, kept across a reload (L-chat-1113).

    `JobRunLog` is the History tab's list of server runs; this is the panel's
    own list as the reader saw it: a chat turn's plan, skill or agent run with
    its steps and tool calls, which only the browser drew. Written when a run
    ends and pruned to `core/activity_runs.KEEP_ROWS`.
    """

    __tablename__ = "activity_runs"

    run_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), default="")
    #: An agent run is named by the question it answered: sealed with a vault, as `JobRunLog.title`.
    name: Mapped[str] = mapped_column(SealedTitle(400, locked="A private question"), default="")
    icon: Mapped[str] = mapped_column(String(40), default="")
    state: Mapped[str] = mapped_column(String(12), default="done")
    detail: Mapped[str] = mapped_column(SealedTitle(400), default="")
    started: Mapped[float] = mapped_column(Float, default=0.0)
    ended: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    #: `[{"text", "state", "tools": [label, ...]}]`, the steps as the row drew them.
    steps: Mapped[list] = mapped_column(SealedJSON, default=list)


class DurableJob(Base):
    """One piece of queued background work that outlives the process
    (WORLD_CLASS_PLAN B2). Written only through `core/jobstore.py`.

    **One row per job, unlike `JobRun`'s one per kind**: the question here
    is "what was unfinished when the app closed", which is a row per thing
    to do. Finished rows are pruned at launch (`jobstore.prune`), so the
    table holds the work in hand plus a short tail of what ended.

    `state` is "queued", "running", "done", "failed" or "cancelled". A row
    is *running* only while `owner` (a process token) holds an unexpired
    `lease_until`, which its heartbeat renews; a running row whose lease has
    lapsed belongs to a process that is gone, and is queued again.
    `payload` is the JSON arguments of the handler `kind` names in
    `jobstore.HANDLERS`, never code. The handler re-establishes the space
    itself, as `_file_entry_in_background` does; `workspace_id` only says
    whose job it is, for `/jobs` (null: notebook-wide, shown in every space).
    `schema_version` is the app's `jobstore.SCHEMA_VERSION` when written: an
    older app leaves a newer row alone rather than run arguments it may
    misread (L-general-1631; the two columns are migration c7e2a9d4f1b3).
    """

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    state: Mapped[str] = mapped_column(String(12), default="queued", index=True)
    payload: Mapped[str] = mapped_column(Text, default="{}")
    #: The pool's dedupe key as JSON, so a resumed job still dedupes against
    #: a fresh request for the same picture.
    dedupe_key: Mapped[str | None] = mapped_column(String(300), default=None)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    owner: Mapped[str] = mapped_column(String(64), default="")
    lease_until: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    heartbeat: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    result: Mapped[str] = mapped_column(String(400), default="")
    error: Mapped[str] = mapped_column(String(400), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    schema_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    workspace_id: Mapped[str | None] = mapped_column(String(40), default=None, index=True)


#: Rows the app writes about its own work: a cache keyed on writes leaves them out.
BOOKKEEPING = (ActivityRun, JobRun, JobRunLog)
