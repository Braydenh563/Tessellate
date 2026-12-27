"""The audit log, the activity feed with undo and redo, the recycle bin, and the support bundle.

Mounted in app.py beside that module's router.
"""


from __future__ import annotations

import csv
import io
import json
import platform
import sys
import zipfile

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from tessellate.api import paging
from tessellate.api.this_computer import this_computer_only, without_folders
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate import __version__
from tessellate.ai import backend_hint
from tessellate.core import deps, events, events_redo, file_bin, logbuffer, question_seal, security
from tessellate.core.database import utcnow
from tessellate.core.database_models_more import AuditLog
from tessellate.core.deps import get_session
from tessellate.repo import reminders as reminder_repo
from tessellate.entry import manager
from tessellate.entry import manager_purge
from tessellate.repo import audit as audit_repo
from tessellate.repo import categories as categories_repo
from tessellate.repo import diagnostics as diagnostics_repo
from tessellate.entry import kept_bin
from tessellate.repo import relations
from tessellate.search import searxng_manager

router = APIRouter(tags=["settings"])



@router.get("/audit")
def audit_log(
    limit: int = Query(default=100, ge=1, le=500),
    entity_type: str = Query(default="", max_length=40),
    id: int | None = Query(default=None),  # noqa: A002
    session: Session = Depends(get_session),
) -> list[dict]:
    """The activity log, newest first (viewer in the UI).

    `entity_type` filters *before* the limit, and that ordering is the whole
    reason it exists. The Library's AI Skills tab asked for 20 rows and then
    filtered them in the browser for skill runs, so on any notebook where the
    last twenty things that happened were note edits, a real history of skill
    runs rendered as "No skill execution logs found". Reported as the skill
    logs not working. Filtering in SQL means the limit counts the rows you
    asked for rather than the rows you are about to throw away.

    `id` is the Library Activity card's own "view the whole thing", its own
    list comes from `_activity()` (routes_library.py), which clips `detail`
    to `ACTIVITY_DETAIL_CHARS` so a long one doesn't blow out the card grid.
    This route never clips (`detail` below is the raw column), so re-fetching
    one row by id is what a click-to-expand needs, without a second endpoint.
    """
    rows = audit_repo.events_page(session, id, entity_type, limit)
    hidden_now = question_seal.hiding(session)
    return [
        {
            "id": row.id,
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "actor": row.actor or events.ACTOR_USER,
            "detail": question_seal.shown(row.action, row.detail, hidden_now),
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


#: A spreadsheet runs a cell that opens with one of these as a formula, and an
#: audit trail carries free text a person (or a web page the agent read) wrote.
_CSV_FORMULA_LEAD = ("=", "+", "-", "@", "\t", "\r")

#: One page of the export, and the most one call may ask for: the list
#: endpoints' recipe (`limit`, `offset`, `X-Total-Count`), with a ceiling
#: because "bounded by the retention rule" has been wrong before and a file of
#: a million rows is a file nobody opens. A caller with more walks `offset`.
AUDIT_EXPORT_MAX_ROWS = 100_000

#: The columns, in order: when, who, what, which kind of thing, which one, and
#: its title (the log's own one-line description of it). No payload, ever.
AUDIT_EXPORT_COLUMNS = ["time", "actor", "action", "entity kind", "entity id", "title"]


def _csv_safe(value: object) -> object:
    """A cell that cannot be read as a formula (the OWASP CSV-injection rule)."""
    if isinstance(value, str) and value.startswith(_CSV_FORMULA_LEAD):
        return "'" + value
    return value


@router.get("/audit/export.csv")
def audit_export_csv(
    limit: int = Query(default=AUDIT_EXPORT_MAX_ROWS, ge=1, le=AUDIT_EXPORT_MAX_ROWS),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    entity_type: str = Query(default="", max_length=40),
    session: Session = Depends(get_session),
) -> Response:
    """The activity log as a file a professional can hand over: who, what, when.

    Oldest first (a trail reads forward), six columns, and never a payload
    value: a payload holds whole note texts. Events about private notes are
    left out (`repo.audit.not_private`). Every cell is defanged against CSV
    formula injection (`_csv_safe`): the log carries free text a person, or a
    web page the agent read, wrote. `limit` and `offset` page it and
    `X-Total-Count` is the size of the same filtered set. The export is itself
    logged, so the trail records who took it.
    """
    offset = paging.start(cursor, offset)
    total, rows = audit_repo.export_page(session, entity_type, limit, offset)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(AUDIT_EXPORT_COLUMNS)
    for row in rows:
        writer.writerow(
            [
                _csv_safe(value)
                for value in (
                    row.created_at.isoformat(),
                    row.actor or events.ACTOR_USER,
                    row.action,
                    row.entity_type,
                    row.entity_id if row.entity_id is not None else "",
                    question_seal.QUESTION_HIDDEN if row.action in question_seal.QUESTION_ACTIONS and row.detail else row.detail or "",
                )
            ]
        )
    manager.log_action(session, "exported", "data", detail="audit csv")
    session.commit()
    exported = Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=tessellate-activity.csv",
            "X-Total-Count": str(total),
        },
    )
    #: The list recipe's next-page cursor, beside `X-Total-Count`.
    paging.finish(exported, offset, limit, total)
    return exported


def _feed_item(row: AuditLog, hidden_now: bool) -> dict:
    """One event as the feed reports it: what happened, not what it stored."""
    span = events.snapshot_span(row)
    item = {
        "id": row.id,
        "action": row.action,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "actor": row.actor or events.ACTOR_USER,
        "detail": question_seal.shown(row.action, row.detail, hidden_now),
        # A snapshot's `after` is the whole state, not the fields this event
        # set, so naming them would be a lie about what changed.
        "changed": [] if span else sorted((row.payload or {}).get("after", {}) or {}),
        #: How many events this row stands for, absent on an ordinary one.
        "snapshot": span,
        #: Its values were dropped by the compactor; the row is still a fact.
        "compacted": events.is_compacted(row),
        "created_at": row.created_at.isoformat(),
    }
    #: A restore by an undo names the events it reversed, so the Recent
    #: activity widget can stop offering to undo what is already undone.
    undid = (row.payload or {}).get("undid") if row.action == "restored" else None
    if isinstance(undid, list):
        item["undid"] = [i for i in undid if isinstance(i, int)]
    #: A redo names the undo it took back, so that undo no longer hides the
    #: AI's changes from the "Undo what Atlas did" row.
    redid = (row.payload or {}).get("redid") if row.action == "redone" else None
    if isinstance(redid, list):
        item["redid"] = [i for i in redid if isinstance(i, int)]
    return item


class UndoBody(BaseModel):
    #: Whose changes: `system:librarian`, `ai:<tool>`, `system:<job>`.
    actor: str = Field(default="", max_length=80)
    #: Or several, as one: a skill run's tools (its result's `undo_span`).
    actors: list[str] = Field(default_factory=list, max_length=40)
    #: Undo what they did after this event id (the feed's cursor).
    since: int = Field(default=0, ge=0)
    #: And up to this one, inclusive (a run's last event); 0 for no bound.
    until: int = Field(default=0, ge=0)
    #: On by default: the first answer is always the plan, never the change.
    dry_run: bool = True
    #: Put back the actor's fields even on a note changed since by someone else.
    force: bool = False


@router.post("/events/undo")
def undo_actor(body: UndoBody, session: Session = Depends(get_session)) -> dict:
    """Undo what one actor did since a point in the log (`events.undo`).

    "Undo auto-filing" and a skill run's Undo (Brief 13) both come down to
    this: the actor's changes after a mark, each field put back to what it was
    before the actor's first change. A dry run by default, so the plan a
    person is shown is the plan that runs. The person is not an actor this
    undoes: their own history is the per-note History sheet, one change at a
    time, where they can see what they are putting back.
    """
    names = [a for a in body.actors if a] or ([body.actor] if body.actor else [])
    if not names or any(len(a) > 80 for a in names):
        raise HTTPException(status_code=422, detail="Say whose changes to undo.")
    if events.ACTOR_USER in names:
        raise HTTPException(status_code=400, detail="Undo works on the AI's changes, not yours.")
    result = events.undo(
        session,
        body.actor if not body.actors else names,
        body.since,
        until_id=body.until or None,
        apply=not body.dry_run,
        force=body.force,
    )
    if not body.dry_run:
        session.commit()
    return result


class RedoBody(BaseModel):
    #: The `restored` events an applied `/events/undo` returned.
    restored: list[int] = Field(min_length=1, max_length=500)
    dry_run: bool = False
    force: bool = False


@router.post("/events/redo")
def redo_undo(body: RedoBody, session: Session = Depends(get_session)) -> dict:
    """Take an AI-change undo back (`events.redo`): the server re-applies the
    events that undo reversed, so those undos join the normal undo stack with
    Redo (owner decision, L805)."""
    result = events_redo.redo(session, body.restored, apply=not body.dry_run, force=body.force)
    if not body.dry_run:
        session.commit()
    return result


@router.get("/events")
def event_feed(
    since: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    entity_type: str = Query(default="", max_length=200),
    include_quiet: bool = Query(default=False),
    tail: int = Query(default=0, ge=0, le=100),
    session: Session = Depends(get_session),
) -> dict:
    """The event log forwards, for anything that follows what happens here.

    `tail=N` is where a follower starts: the newest N events (after `since`
    and the filters), still oldest first, with the cursor after the last. A
    strip opening for the first time wants the last few things that
    happened, and without it the only way in was the first hundred events of
    the notebook's life, or `/audit` backwards and a cursor worked out by
    hand. It is the Dashboard's Recent activity widget's first read.

    `/audit` reads backwards from now, which is what a viewer wants and what
    a feed cannot use: a poller has to ask "what has happened since the last
    thing I saw" and get it in the order it happened. So this is ascending
    from `since` (exclusive), with `cursor` to pass back next time, and it
    is what a Dashboard or Timeline activity strip should read instead of
    scanning the notes table for recency (WORLD_CLASS_PLAN B1).

    Payloads are not returned: they carry whole field values, which for a
    note is its entire text, and a feed that ships every version of every
    note is a different thing from a feed. `changed` names the fields each
    event set, which is what a strip renders, and `/entries/{id}/history`
    has the values when something actually needs them.

    **A compacted event says what it is instead of naming fields.** The
    compactor (`events.compact`) folds a run of old events into one
    snapshot whose `after` holds the entity's whole state at that point, so
    reading `after` off it named every field of the note and reported one
    change as having set all of them at once, which never happened. Such a
    row reports `changed: []` and a `snapshot` count of the events it
    stands for; the rows behind it, whose values were dropped, report
    `compacted: true`. Both are the honest answer to "what happened here",
    and both are what a strip needs to render a run of folded history as
    one line rather than as a burst of edits.
    """
    #: One type or a comma list: a strip about the notebook's content wants
    #: notes, documents, boards and reminders, and not the preference toggles
    #: and model downloads that would otherwise fill its last ten rows.
    types = [part.strip() for part in entity_type.split(",") if part.strip()]
    quiet = None if include_quiet else sorted(events.QUIET_ACTIONS)
    rows = audit_repo.feed(session, since, types, quiet, tail, limit)
    hidden_now = question_seal.hiding(session)
    names = audit_repo.feed_names(session, rows)
    items = [_feed_item(row, hidden_now) | {"name": names.get((row.entity_type, row.entity_id), "")} for row in rows]
    return {"items": items, "cursor": rows[-1].id if rows else since}


@router.delete("/audit", dependencies=[Depends(this_computer_only)])  # as the log (audit B11)
def clear_audit_log(
    entity_type: str = Query(..., max_length=40),
    session: Session = Depends(get_session),
) -> dict:
    """Asked for directly: a "Clear" button for the AI Skills sidebar's own
    log list. `entity_type` is required, not optional: this deliberately
    cannot clear the whole audit trail (note edits, deletes, private-note
    decryption events: real accountability history, not a scrollback
    buffer someone would want to blank), only one filtered slice of it at a
    time, the same scope `GET /audit?entity_type=` already reads."""
    deleted = audit_repo.clear_type(session, entity_type)
    session.commit()
    return {"deleted": deleted}


@router.post("/recycle-bin/empty")
def empty_recycle_bin(response: Response, session: Session = Depends(get_session)) -> dict:
    from tessellate.entry import bin as other_bin

    if back := reminder_repo.gone_with_bin(session):
        response.headers.update({"X-Reminders": "1", "X-Reminders-Kept": str(back)})
    removed = manager_purge.empty_recycle_bin(
        session, uploads_dir=deps.get_config().uploads_dir
    )
    #: The bin's documents and reminders go with its notes (5 item 10).
    removed += other_bin.empty(session) + kept_bin.empty(session)
    removed += file_bin.empty(session, deps.get_config().data_dir)
    return {"removed": removed}


# Preferences safe to put in a file the user will send to a stranger.
#
# An allowlist, not a denylist, and that choice is the whole design. A denylist
# has to predict every sensitive key anyone will ever add; this one only has to
# name the ones that help diagnose a bug. Anything not here is reported by
# name, type and size, "persona_prompt: string, 412 chars", which is enough
# to tell whether a setting is involved without disclosing what it says.
DIAGNOSTIC_PREFERENCES = frozenset(
    {
        "ai_enabled",
        "tools_enabled",
        "chat_model",
        "utility_model",
        "embedding_backend",
        "embedding_model",
        "embedding_st_model",
        "recycle_bin_days",
        "conversation_retention_days",
        "timezone",
        "week_start",
        "web_search_enabled",
        "searxng_autostart",
        "search_provider",
        "thinking_enabled",
        "guided_mode",
        "auto_categorise",
        # Which backend answered is the first question any "the AI is broken"
        # report needs. `llm_api_key` is deliberately NOT here, it stays
        # described-not-disclosed like every other secret.
        "llm_provider",
        "llm_base_url",
        "local_only_ai",
        "offline_lock",
        # How long answers were asked to be, which is the first thing to check
        # in a "the AI is slow" or "the AI is too terse" report (§11).
        "response_mode",
    }
)


def _redacted_preferences(preferences: dict) -> dict:
    """Diagnostic settings verbatim; everything else described, not disclosed."""
    kept: dict = {}
    withheld: dict = {}
    for key, value in sorted(preferences.items()):
        if key in DIAGNOSTIC_PREFERENCES:
            # An address is kept, a password typed into it is not (SEC-12).
            kept[key] = security.without_userinfo(value) if key.endswith("_url") and isinstance(value, str) else value
            continue
        shape = type(value).__name__
        if isinstance(value, str):
            withheld[key] = f"{shape}, {len(value)} chars"
        elif isinstance(value, (list, dict)):
            withheld[key] = f"{shape}, {len(value)} items"
        else:
            withheld[key] = shape
    return {"included": kept, "withheld": withheld}


BUNDLE_README = """Tessellate: support bundle
=============================

What this is
------------
A snapshot of what the app can see about itself, collected so you can attach
it to a bug report. Everything in it was already on this machine and already
visible somewhere in the app; this file only gathers it into one place.

Nothing was sent anywhere. This file was written to your disk and it is
entirely your choice whether to share it.

What is in it
-------------
  logs.json         the recent server log, exactly as Settings -> Logs shows
  preferences.json  your settings, with free-text ones withheld (see below)
  status.json       app version, platform, and the state of Ollama, the
                    embedding model and SearXNG
  counts.json       how many notes, categories and documents exist, numbers
                    only, never their contents

What is NOT in it
-----------------
  · No note, document, chat or reminder content of any kind.
  · No password, and nothing derived from one.
  · No private-note data, encrypted or otherwise.
  · Free-text settings (display name, personas, custom prompts) are listed by
    name and length only, under "withheld" in preferences.json.

Worth a glance before you send it
---------------------------------
Anything a log message quotes (a chat question, the title of a page you
opened) is replaced with [quoted text withheld]. A message can still name
words that were not quoted: open logs.json and skim it if that matters to you.
"""


@router.get("/support-bundle")
def support_bundle(request: Request, session: Session = Depends(get_session)) -> Response:
    """Everything a bug report needs, in one file, collected locally.

    Asked for indirectly ("an interface for managing the application… errors
    etc") and echoed by an outside review. Deliberately *not* crash reporting:
    nothing is transmitted, the file lands on disk, and the user decides
    whether it ever goes anywhere. That distinction is why this was accepted
    and opt-in telemetry was not.
    """
    config = deps.get_config()
    buffer = io.BytesIO()

    def _safely(collect, fallback):
        """A bundle that half-collects is far better than one that 500s.

        The moment this is most needed is when something is already broken, so
        any single probe failing must not take the whole file with it.
        """
        try:
            return collect()
        except Exception as exc:  # noqa: BLE001  # the reason IS the diagnostic
            return {"error": f"{type(exc).__name__}: {exc}", **fallback}

    status_payload = {
        "app_version": __version__,
        "generated_at": utcnow().isoformat(),
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "data_dir": str(config.data_dir),
        "models": _safely(_models_status_snapshot, {"models": None}),
        "searxng": _safely(lambda: searxng_manager.status(config.data_dir), {}),
        "logs": logbuffer.stats(),
    }
    counts = _safely(
        lambda: {
            **diagnostics_repo.entry_counts(session),
            "categories": categories_repo.count(session),
            "links": relations.count(session),
        },
        {},
    )

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("README.txt", BUNDLE_README)
        archive.writestr(
            "logs.json", json.dumps(without_folders(request, logbuffer.for_bundle(logbuffer.recent(logbuffer.MAX_RECORDS))), indent=2)
        )
        archive.writestr(
            "preferences.json",
            json.dumps(without_folders(request, _redacted_preferences(config.all_preferences())), indent=2),
        )
        archive.writestr("status.json", json.dumps(without_folders(request, status_payload), indent=2, default=str))
        archive.writestr("counts.json", json.dumps(counts, indent=2))

    manager.log_action(session, "exported", "data", detail="support bundle")
    session.commit()
    return Response(
        content=buffer.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": "attachment; filename=tessellate-support-bundle.zip"
        },
    )


def _models_status_snapshot() -> dict:
    """The model/AI state, without importing the models router's response."""
    ollama = deps.get_ollama()
    model_manager = deps.get_model_manager()
    embeddings = deps.get_embeddings()
    return {
        "ollama_running": backend_hint.running(ollama),
        "chat_model": model_manager.chat_model(),
        "utility_model": model_manager._config.get_preference("utility_model", ""),
        "embedding_backend": model_manager.embedding_backend(),
        "active_embedding_model": embeddings.active_model(),
        "embedding_ready": embeddings.is_ready(),
        "embedding_error": embeddings.last_error,
    }
