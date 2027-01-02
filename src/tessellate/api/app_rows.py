"""The router table (split from app.py, L624): one `Row` per router, named rather than
imported, with its gate and the path segments that reach it. `app.py` re-exports every
name here and reads `ROUTER_ROWS` from its own namespace, so a test that patches
`app.ROUTER_ROWS` still steers the lazy loader."""

from __future__ import annotations

import importlib
from typing import NamedTuple

from fastapi import APIRouter

#: How a router is reached: behind the unlock, open (a few, each with its reason), or
#: behind the unlock that also takes the media cookie (a plain `<img src>` never sends the
#: token header). `tests/test_middleware_table_1031.py` holds the table to every router.
OPEN, LOCKED, MEDIA = "open", "locked", "media"


class Row(NamedTuple):
    """One router in the table, named rather than imported (L-world-class-230): the module
    under `tessellate.api`, the router's attribute, its gate, and the first path segments
    its routes start with, space-separated. A route module is imported, and its router
    included, at the first request whose path starts with one of those segments, so app
    import no longer pays for 100 modules (825 of 2,060 ms) the lock screen never calls.
    `tests/test_lazy_routes.py` holds each row's segments to the routes it serves."""

    module: str
    attr: str
    gate: str
    segments: str

    def router(self) -> APIRouter:
        return getattr(importlib.import_module(f"tessellate.api.{self.module}"), self.attr)


ROUTER_ROWS: tuple[Row, ...] = (
    Row("routes_auth", "router", OPEN, "/auth"),
    Row("routes_auth_recovery", "router", OPEN, "/auth"),  # the forgot-password and recovery routes of auth (L-world-class-914)
    Row("routes_auth_lan", "router", OPEN, "/auth"),  # the LAN-access routes of auth (L-world-class-914)
    Row("routes_auth_sessions", "router", OPEN, "/auth"),  # the session list routes of auth (L624)
    Row("routes_hello", "router", OPEN, "/auth"),
    Row("routes_origin_handoff", "router", OPEN, "/origin-handoff"),
    # Before routes_entries: its static paths (`/tensions`, `/link-suggestions`) must be tried ahead
    # of `GET /{entry_id}`, which they used to precede inside that one router (K24).
    Row("routes_entries_relations", "router", LOCKED, "/entries"),
    Row("routes_entries_links", "router", LOCKED, "/entries"),
    Row("routes_entries_history", "router", LOCKED, "/entries"),
    Row("routes_entries_reevaluate", "router", LOCKED, "/entries"),
    Row("routes_entries_offer", "router", LOCKED, "/entries"),
    Row("routes_entries", "router", LOCKED, "/entries"),
    Row("routes_wiki", "router", LOCKED, "/documents /entries /files /media /recordings"),  # [[name]] links, by every kind that has one
    Row("routes_references", "router", LOCKED, "/references"),
    Row("routes_mentions", "router", LOCKED, "/entries"),
    Row("routes_meetings", "router", LOCKED, "/entries /meetings"),
    Row("routes_inbox", "router", LOCKED, "/suggestions"),
    Row("routes_entities", "router", LOCKED, "/entities"),
    Row("routes_relations", "router", LOCKED, "/relation-types"),
    Row("routes_kept_numbers", "router", LOCKED, "/kept-numbers"),
    Row("routes_kept_words", "router", LOCKED, "/kept-words"),
    Row("routes_properties", "router", LOCKED, "/entries /note-types"),
    Row("routes_property_table", "router", LOCKED, "/property-table"),
    Row("routes_chat", "router", LOCKED, "/chat"),
    Row("routes_chat_meta", "router", LOCKED, "/chat"),  # its side routes (L624)
    Row("routes_ask_history", "router", LOCKED, "/ask-history"),
    Row("routes_models", "router", LOCKED, "/models"),
    Row("routes_hf_token", "router", LOCKED, "/models"),
    Row("routes_settings", "router", LOCKED, "/hotkey /personas /power /preferences /skills /system /templates"),
    Row("routes_settings_memory", "router", LOCKED, "/memory"),  # the memory stream (L-world-class-914)
    Row("routes_settings_audit", "router", LOCKED, "/audit /events /recycle-bin /support-bundle"),  # audit, activity feed, recycle bin, support bundle (L-world-class-914)
    Row("routes_settings_transfer", "router", LOCKED, "/export /import"),  # export and import routes (K24)
    Row("routes_settings_extras", "router", LOCKED, "/embedding-models /extras"),  # optional extras and embedding models (K24)
    Row("routes_settings_logs", "router", LOCKED, "/logs"),  # the log viewer (K24)
    Row("routes_maintenance", "router", LOCKED, "/system"),
    Row("routes_lag", "router", LOCKED, "/logs"),
    Row("routes_diag", "router", LOCKED, "/diagnostics"),
    # The browser's own crash reports, which have to reach the log *before*
    # unlock: that is when the failure they describe happens. One route, and
    # `routes_settings_logs.open_router`'s own comment says why it is separate.
    Row("routes_settings_logs", "open_router", OPEN, "/logs"),
    # The Run button's sandbox page: no data, its own sandboxing policy, and
    # registered before the documents router so `/documents/{id}` does not
    # claim the path (`api/run_sandbox.py`).
    Row("run_sandbox", "router", OPEN, "/documents"),
    # A long run's row in Activity (DOCUMENTS_PLAN 25 row 9): locked.
    Row("run_sandbox", "jobs_router", LOCKED, "/documents"),
    # The offline translator (WORLD_CLASS_PLAN 28.5 row 10): what is
    # installed is behind the unlock; the engine and model files are open,
    # like the Python runtime's, because a Worker's fetch carries no token.
    Row("routes_translate", "router", LOCKED, "/translate"),
    Row("routes_translate", "files_router", OPEN, "/translate"),
    Row("routes_update", "router", LOCKED, "/update"),
    # A lazy bundle's scripts in one request: public static text like `/js/` (L-general-143).
    Row("routes_bundle", "router", OPEN, "/bundle.js"),
    Row("routes_websearch", "router", LOCKED, "/websearch"),
    Row("routes_webclip", "router", LOCKED, "/links"),
    Row("routes_backups", "router", LOCKED, "/backups /storage"),
    Row("routes_backup_inside", "router", LOCKED, "/backups"),  # one thing out of a backup (L-general-4644)
    Row("routes_erase", "router", LOCKED, "/notebook"),
    Row("routes_spaces", "router", LOCKED, "/spaces"),
    Row("routes_private_spaces", "router", LOCKED, "/private-spaces /spaces"),
    Row("routes_files", "router", LOCKED, "/entries /files /media"),
    Row("routes_files_exports", "router", LOCKED, "/files /media"),  # exports and the media upload routes of files (L-world-class-914)
    Row("routes_desktop_print", "router", LOCKED, "/desktop"),  # the desktop window's own printing
    Row("routes_files_ocr", "router", LOCKED, "/files /media /ocr-readers"),  # the OCR routes of files and media (K24)
    Row("routes_files_readings", "router", LOCKED, "/files /media"),  # the reading-side routes of files and media (K24)
    Row("routes_ocr_corrections", "router", LOCKED, "/files /media /ocr"),  # a corrected section or page of a reading
    Row("routes_reading_bin", "router", LOCKED, "/files /media /reading-bin"),  # bin, restore and purge a reading (split from the readings routes)
    # A plain `<img src>` (or a note's own inline `![]()` markdown) never
    # attaches the X-Auth-Token header, so only these routes also accept the
    # media cookie, on their own gate rather than widening `locked` for every
    # route. See require_unlock_media's docstring.
    Row("routes_files", "media_router", MEDIA, "/files /media"),
    Row("routes_file_bin", "router", LOCKED, "/file-bin"),  # deleted pictures and files in the bin (L-general-4623)
    Row("routes_file_bin", "media_router", MEDIA, "/media"),
    Row("routes_search", "router", LOCKED, "/search"),
    Row("routes_tags", "router", LOCKED, "/tags"),
    Row("routes_categories", "router", LOCKED, "/categories"),
    Row("routes_groups", "router", LOCKED, "/entries /groups"),
    Row("routes_conversations", "router", LOCKED, "/conversations"),
    Row("routes_chat_folders", "router", LOCKED, "/chat-folders"),  # the chat sidebar's folders (L-chat-300)
    Row("routes_conversation_forks", "router", LOCKED, "/conversations"),  # a fork and the tree of forks (L-chat-1654)
    Row("routes_documents", "router", LOCKED, "/documents"),
    Row("routes_duplicates", "router", LOCKED, "/duplicates"),
    Row("routes_tidy", "router", LOCKED, "/tidy"),
    Row("routes_drafts", "router", LOCKED, "/drafts"),
    Row("routes_guides", "router", LOCKED, "/guides"),  # writing guides: the list and the composer's offer (L-chat-842)
    Row("routes_adapt", "router", LOCKED, "/adapt"),  # Settings, Learned from you: the registry of everything learned (L-world-class-2074)
    Row("routes_learned", "router", LOCKED, "/learned"),
    Row("routes_learned_audit", "router", LOCKED, "/learned"),
    Row("routes_night", "router", LOCKED, "/night"),
    Row("routes_bench", "router", LOCKED, "/models"),
    Row("routes_llama_server", "router", LOCKED, "/models"),  # llama.cpp server download and lifecycle (L-chat-873)
    Row("routes_blind", "router", LOCKED, "/models"),  # blind A and B model comparison (L-chat-822)
    Row("routes_review", "router", LOCKED, "/review"),  # the spaced-repetition queue (L-chat-828)
    Row("routes_mcp_servers", "router", LOCKED, "/mcp-servers"),  # outside MCP servers the agent may call (L-chat-2033)
    Row("routes_editor", "router", LOCKED, "/editor"),
    Row("routes_import", "router", LOCKED, "/export /import"),
    Row("routes_usage", "router", LOCKED, "/usage"),
    Row("routes_usage", "capture_router", LOCKED, "/capture"),
    Row("routes_questions", "router", LOCKED, "/questions"),
    Row("routes_note_tasks", "router", LOCKED, "/note-tasks"),
    Row("routes_promises", "router", LOCKED, "/promises"),  # what is owed, both ways, read from the notes
    Row("routes_still_open", "router", LOCKED, "/still-open"),  # tasks, promises, questions and late reminders in one list
    Row("routes_screen_acts", "router", LOCKED, "/screen-acts"),
    Row("routes_resurface", "router", LOCKED, "/resurface"),
    Row("routes_insights", "router", LOCKED, "/insights"),
    Row("routes_insights_merge", "router", LOCKED, "/insights"),
    Row("routes_insights_sky", "router", LOCKED, "/insights"),
    Row("routes_graph", "router", LOCKED, "/graph"),
    Row("routes_graph_paths", "router", LOCKED, "/graph"),  # the path finder and the pins of the graph (L-world-class-914)
    Row("routes_graph_projection", "router", LOCKED, "/graph"),
    Row("routes_help", "router", LOCKED, "/help"),
    #: Before the reminders' own, whose "/{reminder_id}" would read "/briefs" as one.
    Row("routes_reminder_brief", "router", LOCKED, "/reminders"),
    Row("routes_reminders", "router", LOCKED, "/reminders"),
    # A notification's Done and Snooze, pressed by the service worker with a
    # token scoped to one reminder and those two actions (core/reminder_token.py)
    # instead of a session: the one route here outside the gate, and why is in
    # `routes_reminders.act_from_notification` and tests/test_every_route_is_locked.py.
    Row("routes_reminders", "open_router", OPEN, "/reminders"),
    Row("routes_bookmarks", "router", LOCKED, "/bookmarks"),
    Row("routes_bookmarks", "media_router", MEDIA, "/media"),  # a saved link's icon and picture
    Row("routes_goals", "router", LOCKED, "/goals"),
    Row("routes_contacts", "router", LOCKED, "/contacts"),
    Row("routes_voice", "router", LOCKED, "/voice"),
    Row("routes_studio", "router", LOCKED, "/studio"),
    Row("routes_folder_sync", "router", LOCKED, "/sync"),
    Row("routes_recordings", "router", LOCKED, "/recordings"),
    Row("routes_recordings", "media_router", MEDIA, "/media"),
    Row("routes_captions", "router", LOCKED, "/voice"),
    Row("routes_tasks", "router", LOCKED, "/desktop /jobs /running-copies /shutdown /tasks"),
    Row("routes_activity", "router", LOCKED, "/activity"),  # the Activity panel: running, ended, history, Stop
    Row("routes_activity_runs", "router", LOCKED, "/activity"),
    Row("routes_timeline", "router", LOCKED, "/timeline"),
    Row("routes_library", "router", LOCKED, "/library"),
    Row("routes_bin", "router", LOCKED, "/bin"),  # the way out of the bin, one thing or all of it (L-general-10606)
    Row("routes_library_meta", "router", LOCKED, "/library"),
    Row("routes_whiteboard", "router", LOCKED, "/whiteboard"),
    Row("routes_whiteboard", "media_router", MEDIA, "/media"),
    Row("routes_board_library", "router", LOCKED, "/board-library /whiteboard"),
    Row("routes_board_convert", "router", LOCKED, "/whiteboard"),
    Row("routes_code_snippets", "router", LOCKED, "/code-snippets"),
    Row("routes_citation_styles", "router", LOCKED, "/citation-styles /documents"),
    Row("routes_code_assist", "router", LOCKED, "/documents"),
    Row("routes_document_ask", "router", LOCKED, "/documents"),
    Row("routes_board_history", "router", LOCKED, "/whiteboard"),
    Row("routes_map_suggest", "router", LOCKED, "/whiteboard"),
    Row("routes_board_affinity", "router", LOCKED, "/whiteboard"),
    Row("routes_document_claims", "router", LOCKED, "/documents"),
    Row("routes_document_story", "router", LOCKED, "/documents"),
    Row("routes_map_from_notes", "router", LOCKED, "/whiteboard"),
    Row("routes_documents_from_notes", "router", LOCKED, "/documents"),
    Row("routes_run_data", "router", LOCKED, "/documents"),
    Row("routes_debug", "router", LOCKED, "/debug"),
    Row("routes_privacy", "router", LOCKED, "/privacy"),
    Row("routes_capabilities", "router", LOCKED, "/capabilities"),
    #: INBOX 1860: making and revoking the tool server's tokens is a Settings act,
    #: behind the lock; `/mcp` itself checks its own bearer token instead.
    Row("routes_mcp", "router", LOCKED, "/mcp-clients"),
    Row("routes_mcp", "open_router", OPEN, "/mcp"),
    Row("routes_mcp_oauth", "router", LOCKED, "/mcp-oauth"),
    Row("routes_mcp_oauth", "open_router", OPEN, "/.well-known /oauth"),
    Row("routes_read", "router", LOCKED, "/read"),
    Row("routes_spelling", "router", LOCKED, "/grammar /spelling /spellpacks"),
    Row("routes_statistics", "router", LOCKED, "/statistics"),
    Row("routes_utilities", "router", LOCKED, "/utilities"),
    #: WORLD_CLASS_PLAN B6: the segment the other computer reads, and Sync now.
    Row("routes_sync", "router", LOCKED, "/sync"),
    #: Open in the table only: its one route's own gate takes a session or the paired
    #: computer's sync pass (decision 11), and refuses anything else with 401.
    Row("routes_sync", "open_router", OPEN, "/sync"),
    #: WORLD_CLASS_PLAN section 17: the review queue, most opened, tidy proposals, charts.
    Row("routes_vision", "router", LOCKED, "/charts /most-opened /review-queue /tidy-proposals"),
)
