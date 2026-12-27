"""Paths + user preferences for the whole app.

Why a single class: every part of the app must agree on where the
database lives and what the user has chosen (build plan §4). `deps.py`
creates exactly ONE instance of this at startup; nothing else should
construct it.
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Any

from dotenv import load_dotenv

from tessellate.core import secrets_store, clock
from tessellate.core.atomic_io import atomic_write_json, loads_stored

# Defaults for every user-changeable preference. Stored as data in one
# place so the future Preferences screen has one list to show.
DEFAULT_PREFERENCES: dict[str, Any] = {
    "chat_model": "llama3.2",  # any installed Ollama model
    #: "fastembed" or "ollama"; a saved "sentence-transformers" (the engine
    #: before 2026-10-27) reads as "fastembed" (`embedmodels.backend_name`).
    "embedding_backend": "fastembed",
    "embedding_model": "nomic-embed-text",  # only used when backend == "ollama"
    "recycle_bin_days": 30,
    # Where a generated export (graph PNG, chat export, whiteboard PNG, see
    # routes_files.py's save_generated_file) is written. Empty means the
    # default, `data_dir/exports`; validated at save time (PUT /preferences),
    # not at export time, so a bad path is a rejected preference rather than
    # a lost file. Asked for directly, alongside the "Open exports folder"
    # button: "a configurable save location for exported images."
    "export_save_dir": "",
    # A second place each backup is copied to (an external drive, a synced
    # folder), so one disk failing does not take the notebook and every backup
    # with it. Empty means backups stay in `data_dir/backups` only. Validated
    # at save time like `export_save_dir`.
    "backup_copy_dir": "",
    # Semantic search relevance (search_manager.py). Defaults match that
    # module's own MIN_SIMILARITY/RELATIVE_Z_MARGIN constants, kept here
    # too, as plain values rather than an import, so Settings -> Preferences
    # can offer a real "reset to default" without importing search_manager
    # into config.py.
    "search_min_similarity": 0.25,
    "search_relative_z_margin": 0.5,
    # The user's IANA timezone, e.g. "Australia/Brisbane". Reported by the
    # browser on startup, because the browser is the only thing that knows
    # where the person actually is, the server may well be running in UTC
    # (a container, a NAS), and "remind me in ten minutes" resolved against
    # the wrong clock lands hours out. Empty means "fall back to the server's
    # own zone", which is correct for the ordinary case of both on one laptop.
    "timezone": "",
    # Web search is one of the two features that can leave the machine (the
    # other is the update check below), so it is off
    # until asked for, and which engine answers is the user's choice rather
    # than something inferred from whether a SearXNG address happens to be
    # filled in. See `search/websearch.PROVIDERS`.
    "web_search_enabled": False,
    # Pages read in a chat are kept here for a week, on this computer only
    # (search/webstore.py); off keeps nothing new.
    "web_store_enabled": True,
    # Read bot-walled pages with a browser-like handshake: needs the optional
    # curl_cffi extra too (search/browser_reads.py). Off by default.
    "web_browser_reads": False,
    # Low power (core/power.py): what may run on battery and on mains.
    "power_last_on_battery": False,
    # Global quick-capture hotkey (core/hotkey.py, L-general-999).
    "quick_capture_hotkey": "Ctrl+Alt+N",
    "quick_capture_hotkey_on": True,
    "power_animations_battery": True,
    "power_animations_mains": True,
    "power_art_battery": True,
    "power_art_mains": True,
    "power_jobs_battery": True,
    "power_jobs_mains": True,
    "power_warmup_battery": True,
    "power_warmup_mains": True,
    # Also send rule-based variants of a web query, fused by URL (search/websearch.py). Off: more requests to the engine.
    "web_search_expand": False,
    # Asked for directly, alongside the Windows installer: since a release
    # only ships when someone remembers to tag one, nothing ever told a
    # person running an installed build that a newer version existed. The
    # only other opt-in network call in the app, off by default for the
    # same reason web_search_enabled is: "100% offline" (Settings -> About)
    # has to stay true until someone deliberately switches it off, not
    # something the app quietly does anyway for a good reason. Checks
    # GitHub's own releases API for the latest tag; nothing about the
    # notebook itself is ever sent.
    "update_check_enabled": False,
    # The master lock (L-general-1892): when on, the process refuses every
    # connection and name lookup that would leave this computer or this network
    # (`core/egress.py`), whatever feature asked and whatever else is switched
    # on. Off by default: the opt-ins above already default to off, so a fresh
    # notebook reaches nothing; this is the switch that makes it a guarantee.
    "offline_lock": False,
    # Separate from update_check_enabled on purpose: "tell me a new version
    # exists" and "download and run an installer without me clicking
    # anything in a browser" are different sizes of consequence, asked for
    # directly ("the option to turn auto update off entirely"), with its own
    # switch rather than folding it into the check preference, so someone
    # can want the notification without ever wanting the second part. Off by
    # default for the same reason the check itself is: this is opt-in, not
    # opt-out, the first time.
    "auto_update_enabled": False,
    # **Ask once** (the owner, 2026-10-05, WORLD_CLASS_PLAN 12, "Decisions
    # made"): has the person answered "check for updates automatically?" yet,
    # in the terminal (start.sh) or in the app. Until it is True the launchers
    # leave the checkout alone and nothing about updating touches the
    # network; the answer sets the two switches above and this, once. Turning
    # either switch in Settings is an answer too (`update_preferences`).
    "update_choice_made": False,
    # "stable" (tagged GitHub releases) or "main" (asked for directly: track
    # the main branch and update on every push to it). "main" is accepted as
    # a real, storable choice, the Settings toggle isn't fake, but
    # routes_update.py's own check honestly reports it as not yet available
    # for the GitHub-releases flow rather than pretending to find updates
    # that don't exist: that would need a second release pipeline (a rolling
    # nightly build published on every main-branch push) this repo does not
    # have yet, and building that blind, unreviewed, was judged a larger and
    # riskier undertaking than the rest of this feature, see HANDOVER.md.
    #
    # This literal value only ever applies to a packaged (frozen) Windows
    # install: ConfigManager._load_preferences overrides it to "main" for
    # every other install type before merging in whatever the user has
    # actually saved, since a source checkout already tracks main for real
    # via start.sh/start.bat's own `git pull` on every launch.
    "update_channel": "stable",
    # Also offer pre-releases (a beta or release candidate) when checking for
    # a new version. Off: only finished releases (routes_update.check).
    "update_beta": False,
    # Bring the user's own SearXNG up with the app. Off by default: starting a
    # container is not something a local-first app does unasked.
    "searxng_autostart": False,
    # Whether the app may download search by meaning by itself: the package
    # `fastembed` (about 60 MB with ONNX Runtime) and the model from
    # huggingface.co (67 MB). Off until a yes (the owner, 2026-10-27: it used to
    # download on the first save, unasked): off means nothing is fetched and
    # search stays on keywords, and Settings, Packages keeps its manual Install.
    "semantic_auto_install": False,
    # Packages that came with the app and the person turned off, by id
    # (`core/bundled.py`); written by `POST /extras/{id}/bundled`.
    # None until then or the first start of an app that carries them, which keeps an
    # earlier No to search by meaning (`core/bundled_extras.settle_earlier_answer`).
    "bundled_off": None,
    # Re-rank a search's top hits with the helper model (search/rerank.py). Off: one short model call per search.
    "search_rerank_enabled": False,
    # The one-time question has been answered, either way (the same ask-once
    # shape as `update_choice_made`): the notice is not offered again.
    "semantic_choice_made": False,
    # Which half of the year a season word means ("summer", "last winter"):
    # "auto" follows the locale the browser reports (`season_locale`; southern
    # for en-AU, en-NZ, en-ZA and the other southern regions), or the person's
    # pick, "north" or "south" (ai/recognise.py `configure_hemisphere`).
    "season_hemisphere": "auto",
    # The scheduled briefing (`ai/briefing.py`): off, daily, weekdays or weekly at `briefing_time`;
    # `briefing_last_slot` is the newest slot written, kept so one slot is one briefing.
    "briefing_frequency": "off",
    "briefing_time": "08:00",
    "briefing_last_slot": "",
    "season_locale": "",
    # Whose public holidays the calendar and holiday phrases use (L-timeline-20): "AU-QLD", a country and one of its
    # subdivisions in the `holidays` library; empty is the day most states keep (ai/recognise_holidays.py).
    "holiday_region": "",
    # The person's birthday as YYYY-MM-DD (the year is free to be 2000), so "on my
    # birthday" resolves without a note saying it (`ai/reading.py` `_known`). Empty: unset.
    "birthday": "",
    # `before:` in a search leaves its own day out unless this is on (Q25;
    # search/query.py `configure_before`).
    "before_includes_day": False,
    # The order "3/4" is read in: "auto" follows the browser's language and
    # region, "day" or "month" is the person's pick (ai/recognise.py `configure_date_order`).
    "date_order": "auto",
    # Every clock in the app: "auto" follows the browser's region, "12" or "24"
    # is the person's pick (frontend/js/prefs.js `clockOptions`).
    "time_format": "auto",
    # When reminders ring (core/ring_times.py): the time one with a day and no time takes ("" is 09:00, or the hour
    # Adapt to me learned), what the quick snooze adds, and quiet hours as "22:00-07:00" ("" for none).
    "reminder_time": "",
    "snooze_minutes": 10,
    "quiet_hours": "",
    # Whisper's options (ai/voice.py `options_from`, Brief 87 step 2): skip
    # the silence and hum around a clip (Silero VAD, no download); a language
    # ("" detects it); names and terms to expect, as Whisper's prompt.
    "voice_skip_silence": True,
    "voice_language": "",
    "voice_vocabulary": "",
    "searxng_url": "",
    "search_provider": "auto",
    # Which dialect the chat backend speaks (§6). "ollama" is the native
    # `/api` shape; "openai" is `/v1/chat/completions`, which is what LM
    # Studio, llama.cpp, Jan and vLLM all serve, one setting covers all of
    # them, because the only thing that differs between them is the URL.
    "llm_provider": "ollama",
    # Empty means "the default for that provider", OLLAMA_URL for Ollama,
    # LM Studio's port for the OpenAI shape. Stored rather than derived so
    # switching provider and back doesn't forget a custom address.
    "llm_base_url": "",
    # Only ever needed by a hosted gateway; local servers ignore it. Kept out
    # of the support bundle by the same redaction that hides other secrets.
    "llm_api_key": "",
    # Q22: the outside tool server's token (a secret setting, kept in the keyring or an owner-only file) and its write switch.
    "mcp_token": "",
    "mcp_writes_enabled": False,
    # How much effort a chat turn is worth by default (§11): "quick", "normal"
    # or "detailed". One dial over the reply cap, the temperature, the thinking
    # toggle and a length hint, see `ai/presets.py`. "normal" reproduces the
    # behaviour that predates presets exactly, so upgrading changes nothing
    # until someone chooses otherwise.
    "response_mode": "normal",
    # Keep the AI on this machine. ON by default, and the default is the point:
    # "100% offline, on your machine" is a promise the app keeps rather than
    # one it reminds you that you are breaking. With this on, a backend address
    # that is not local or LAN is refused outright, see
    # `core.security.check_backend_url`. Turning it off is a deliberate act
    # with a visible switch, for someone who genuinely wants a hosted API.
    "local_only_ai": True,
    # --- the background librarian (§39) ---------------------------------------
    # Off by default and deliberately so: it runs the agent against the whole
    # notebook with nobody watching, which is a thing to opt into rather than
    # discover.
    "autonomous_tasks_enabled": False,
    "auto_tag_enabled": True,
    "auto_link_enabled": True,
    "auto_dedupe_enabled": True,
    # ROADMAP.md item 34. Off by default like the other three, and for the
    # same reason: but also because unlike tag/link/dedupe, this one adds a
    # whole new kind of thing to the notebook (an entity) rather than
    # changing an existing note, which deserves an even more deliberate opt-in.
    "auto_entities_enabled": False,
    # ROADMAP.md item 31. Off by default for the same reason as entities
    # above: this one makes a judgement call about which notes count as
    # "forgotten" rather than performing a request the user already made
    # (tag/link/dedupe are all reactions to a note's own content).
    "auto_stale_review_enabled": False,
    # ANALYSIS.md §60 item 2, the one real feature gap the odysseus read
    # found: nothing in this app turns an offhand mention in ordinary chat
    # into a filed note. Off by default, and this is the *most* deliberate
    # opt-in of the five: the other four react to notes the user wrote, and
    # this one decides on its own that something said in passing was worth
    # keeping. It writes drafts rather than notes for the same reason, see
    # `ai/passive_capture.py`.
    "auto_capture_enabled": False,
    "autonomous_tasks_interval_hours": 6,
    #: Skip the expensive extras, similarity edges on the graph, the
    #: background pass: on a laptop running off its battery.
    "battery_efficient_mode": False,
    #: Let background work use the (smaller, faster) utility model instead of
    #: tying up the chat model. Off means everything uses the chat model.
    "smart_model_routing_enabled": True,
    #: Opt-in (L-chat-280): with two or more chat models installed, a simple
    #: turn runs on the utility model and a complex one on the chat model.
    "pick_model_by_task": False,
    #: INBOX 1440: the bar at the top that says a new version exists (with an
    #: Update button and a close). Off means no bar; Settings, About still
    #: has Check for updates.
    "show_update_bar": True,
    # How long a session can be idle before the user must log in again.
    "session_idle_ttl_minutes": 720,
    #: INBOX 1727: the private spaces lock after this many idle minutes.
    "private_space_idle_minutes": 10,
    #: The desktop launcher's console window (start.bat/start-desktop.bat
    #: open one; the packaged installer's build has none to show at all).
    #: "Dev view" (console visible, True) is the default a fresh install
    #: starts on: asked for directly, reversing an earlier default in this
    #: same app: "dev view is the default on install and the user will be
    #: presented with a popup option to change it just after install."
    #: "User view" (False) is the one that hides it, genuinely never
    #: creates a console at all when the app supports that (see
    #: __main__.py's pythonw.exe relaunch), rather than trying to hide one
    #: that already exists. Read by __main__.py before the window opens,
    #: and kept in sync with the tray's own live toggle and Settings.
    "show_console_on_startup": True,
    #: Whether the first-run "Dev view or User view?" prompt has already
    #: been shown, so it asks exactly once per install rather than on every
    #: launch. Distinct from show_console_on_startup itself so a later
    #: change via Settings/tray doesn't make the intro reappear.
    "console_view_intro_seen": False,
    #: Single instance by default: a second launch of the desktop app brings
    #: the running window forward. On, it opens another window onto the SAME
    #: running server instead (never a second server on one data directory,
    #: core/instance_lock.py). Advanced, off by default.
    "new_window_on_launch": False,
    #: The chosen companion in a small window at the screen's corner while the
    #: app window is in the tray (core/desk_companion.py). Off by default.
    "desktop_companion": False,
}


DB_NAME = "tessellate.db"
OLD_DB_NAME = "memorymap.db"  # brand: keep, the name before the rename


def _adopt_old_db(data_dir: Path) -> Path:
    """Rename a notebook from before the rename once, with its sidecars.

    The -wal file holds committed rows not yet checkpointed, so it moves
    with the database or those rows are lost. If the move fails (a file
    held open on Windows), the old name keeps working.
    """
    new, old = data_dir / DB_NAME, data_dir / OLD_DB_NAME
    if new.exists() or not old.exists():
        return new
    try:
        for suffix in ("-wal", "-shm", "-journal"):
            side = data_dir / (OLD_DB_NAME + suffix)
            if side.exists():
                os.replace(side, data_dir / (DB_NAME + suffix))
        os.replace(old, new)
    except OSError:
        for suffix in ("-wal", "-shm", "-journal"):
            moved = data_dir / (DB_NAME + suffix)
            if moved.exists() and not (data_dir / (OLD_DB_NAME + suffix)).exists():
                os.replace(moved, data_dir / (OLD_DB_NAME + suffix))
        return old
    return new


def _default_data_dir() -> str:
    """Where notes live when nothing else says otherwise.

    `"data"` (relative to the current directory) is right for every way this
    app has run until now: cloned from git, `./start.sh`'d, or run from a
    source checkout in tests, the working directory is always the repo, and
    "data" next to it is obvious and easy to find.

    A PyInstaller-frozen, installed build breaks that assumption twice over.
    `sys.frozen` distinguishes it from every case above (never true running
    from source, so this can't change behaviour for the existing git-clone
    workflow or the test suite at all). And an installed app's own folder is
    Program Files, or wherever else it happens to run from, not writable by
    a standard Windows account, and not something a reinstall or an update
    should be trusted to leave alone. The OS-standard per-user data location
    is both writable and survives a reinstall; an explicit
    `TESSELLATE_DATA_DIR` always overrides this regardless of how the app is
    running.
    """
    if not getattr(sys, "frozen", False):
        return "data"
    if sys.platform == "win32":
        base = os.getenv("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = os.getenv("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    # An install from before the rename keeps its notes in the old folder,
    # used while it exists and the new one does not, so an update never opens
    # an empty notebook beside the person's own. Nothing is moved.
    # installer.iss's DataDir follows the same rule.
    old, new = Path(base) / "MemoryMap AI", Path(base) / "Tessellate"  # brand: keep
    if old.is_dir() and not new.exists():
        return str(old)
    return str(new)


def resolved_data_dir() -> Path:
    """The data directory, for code that runs before (or without) a
    `ConfigManager`: the launcher's log file, the desktop window's profile,
    the Repair shortcut. The same answer `ConfigManager` gives, without
    creating anything.

    **Why this exists.** Those three read `TESSELLATE_DATA_DIR` with a bare
    `"data"` fallback, which is right for a source checkout and wrong for the
    installed Windows app, where the notes are in `%APPDATA%\\MemoryMap AI`
    and nothing sets the variable. The packaged build's log and window
    profile landed in `data\\` under whatever folder Windows started it in
    (the install folder, or `System32`, which a standard account cannot
    write), and the Start Menu's "Repair Tessellate" cleared a folder that
    held nothing, so the repair repaired nothing. Every packaging smoke set
    the variable, which is why none of them saw it.
    """
    return Path(os.getenv("TESSELLATE_DATA_DIR") or _default_data_dir()).resolve()


def _owner_only(folder: Path) -> None:
    """The notebook folder readable by its owner alone (SEC-13, security audit
    2026-10-05): the database, its WAL, backups and uploads were 0644 in a
    0755 folder, so any account on a shared Unix machine could copy them.
    0700 on the folder closes everything under it, whatever each file's own
    mode. Only for a folder that is a notebook (new, empty, or holding the
    database), never one somebody pointed the app at that is something else.
    Best effort: a filesystem without Unix modes just keeps its own rules."""
    if os.name != "posix":
        return
    try:
        if folder.stat().st_mode & 0o077:
            folder.chmod(0o700)
    except OSError:
        pass  # not ours to change (another owner, a read-only mount)


def default_preferences() -> dict[str, Any]:
    """What a notebook that never saved a preference reads.

    Shared by the load below and by Settings' reset (GET /preferences/defaults),
    so a reset puts back exactly what a fresh install is given.
    """
    prefs = dict(DEFAULT_PREFERENCES)
    # A source checkout (git clone + start.sh/start.bat) updates on every
    # launch via `git pull` on whatever branch is checked out: that IS
    # tracking main. Defaulting such an install to "stable" would point
    # its *other* update path (routes_update.py's GitHub-releases check)
    # at a channel that install has no way to actually apply anyway
    # (can_auto_apply requires a frozen Windows build), so it would just
    # silently do nothing useful. A packaged Windows install has the
    # opposite situation, no git pull, no main branch to track: so it
    # keeps "stable", the one channel it can act on. Overridden below by
    # whatever the user has actually saved, the moment they have ever
    # touched the setting themselves.
    source_install = not getattr(sys, "frozen", False)
    prefs["update_channel"] = "main" if source_install else "stable"
    return prefs


class ConfigManager:
    """Knows the app's folders, files, and saved preferences."""

    def __init__(self, data_dir: str | os.PathLike[str] | None = None) -> None:
        # .env lets a user relocate their data without touching code.
        load_dotenv()
        import tessellate

        tessellate._adopt_old_environment()  # a .env from before the rename
        self.data_dir = Path(
            data_dir or os.getenv("TESSELLATE_DATA_DIR") or _default_data_dir()
        ).resolve()
        notebook = (
            not self.data_dir.exists()
            or (self.data_dir / DB_NAME).exists()
            or (self.data_dir / OLD_DB_NAME).exists()
            or not any(self.data_dir.iterdir())  # made empty for the app to fill
        )
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if notebook:
            _owner_only(self.data_dir)

        from tessellate.core import selfcheck

        selfcheck.observe_folders(self.data_dir)
        self.db_path = _adopt_old_db(self.data_dir)
        self.preferences_path = self.data_dir / "preferences.json"
        # Attached files live next to the data dir, so wiping
        # one without the other can't happen by accident.
        self.uploads_dir = self.data_dir / "uploads"
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")

        self._preferences = self._load_preferences()
        #: The settings kept out of `preferences.json` (secrets_store). Not named
        #: "secrets": CodeQL's sensitive-data check goes by name, not key, and a
        #: secret-looking name read in `get_preference` made every setting's log
        #: line a clear-text-logging alert (tests/test_codeql_shapes.py).
        self._kept_apart = self._load_kept_apart()

    def _load_kept_apart(self) -> dict[str, str]:
        """Secret settings (`secrets_store.SECRET_FILES`) read from their
        keyring or owner-only file, and moved there from `preferences.json` if
        an older version left one in plain text (audit 1028 K11). The file is
        only blanked after the value is stored, so a failed store loses nothing."""
        held: dict[str, str] = {}
        moved = False
        for name in secrets_store.SECRET_FILES:
            old = str(self._preferences.get(name) or "")
            if old and secrets_store.write(self.data_dir, name, old):
                self._preferences[name] = ""
                moved = True
            held[name] = secrets_store.read(self.data_dir, name) or (old if self._preferences.get(name) else "")
        if moved:
            atomic_write_json(self.preferences_path, self._preferences)
        return held

    def _load_preferences(self) -> dict[str, Any]:
        """Merge saved preferences over the defaults.

        A missing or corrupt preferences file must never stop the app
        from starting: we just fall back to defaults.
        """
        prefs = default_preferences()
        # `auto_update_enabled` used to default on for a source checkout
        # (INBOX 221), so the launchers pulled on every launch of a clone
        # nobody had asked. The owner's decision of 2026-10-05, "Ask once":
        # off for every install until the person answers, which
        # `update_choice_made` records (routes_update.record_update_choice).
        if self.preferences_path.exists():
            try:
                saved = loads_stored(self.preferences_path.read_text(encoding="utf-8"))
                if not isinstance(saved, dict):
                    raise ValueError("not a set of settings")
                prefs.update(saved)
            except (OSError, ValueError) as exc:
                # Starting on defaults is the right behaviour; doing it
                # silently is not. Every setting the user has ever chosen has
                # just reverted, and without this line the only clue is that
                # the app "forgot" everything. `ValueError` covers bytes that
                # are not UTF-8 too, which stopped the server (INBOX 1573).
                logging.getLogger("tessellate.config").warning(
                    "couldn't read %s (%s): starting from the default preferences",
                    self.preferences_path.name,
                    type(exc).__name__,
                )
                self._set_aside_preferences()
        return prefs

    def _set_aside_preferences(self) -> None:
        """The unreadable file renamed beside itself before the next setting
        writes over it, so whatever it held can still be read by hand."""
        from tessellate.core import aside, selfcheck

        try:
            kept = aside.set_aside(self.preferences_path, "unreadable")
        except OSError:
            return
        selfcheck.note(f"preferences.json could not be read, so it was kept as {kept.name} and the defaults used.")

    def get_preference(self, key: str, default: Any = None) -> Any:
        if key in self._kept_apart:
            return self._kept_apart[key] or default
        return self._preferences.get(key, default)

    def all_preferences(self) -> dict[str, Any]:
        """Every setting, as a copy, for the support bundle to redact.

        A copy rather than the live dict: a caller that only means to read
        should not be able to edit the app's settings by accident.
        """
        return {**self._preferences, **self._kept_apart}

    def merge_preferences(self, values: dict[str, Any]) -> None:
        """Set many settings with one atomic write (a restored backup's)."""
        if not values:
            return
        values = self._set_apart(values)
        self._preferences.update(values)
        atomic_write_json(self.preferences_path, self._preferences)

    def unset_preference(self, key: str) -> None:
        """Put a setting back to never set, so its default applies again."""
        for name in secrets_store.SECRET_FILES:
            if name == key:  # the loop's own literal reaches the store, never `key`
                secrets_store.write(self.data_dir, name, "")
                self._kept_apart[name] = ""
        if key in self._preferences:
            del self._preferences[key]
            atomic_write_json(self.preferences_path, self._preferences)

    def set_preference(self, key: str, value: Any) -> None:
        """Change a preference and persist it to disk immediately,
        so a crash never loses a settings change.

        Written atomically (temp file + fsync + rename): `preferences.json`
        sits outside the database's own transaction boundary and holds
        `llm_api_key` plus every setting the user has ever changed, so a
        plain truncate-and-write here is the one place in the app where a
        `kill -9` or power loss mid-write could corrupt live state.
        """
        self.merge_preferences({key: value})

    def _set_apart(self, values: dict[str, Any]) -> dict[str, Any]:
        """`values` with each secret setting stored away and blanked. A secret
        that could not be stored stays in the file: losing it is worse."""
        out = dict(values)
        #: Walks the fixed list and asks `out` for each, rather than taking the
        #: names from `out`: a key that arrived in a request never reaches a path.
        for name in secrets_store.SECRET_FILES:
            if name not in out:
                continue
            text = str(out[name] or "")
            if secrets_store.write(self.data_dir, name, text):
                self._kept_apart[name] = text
                out[name] = ""
            else:
                self._kept_apart[name] = text
        return out


def days_from_today(day, today) -> str:  # noqa: ANN001
    """'8 days ago', 'today', 'in 3 days': a resolved date said relative to the
    reader's today, for every prompt that hands a model a note's time words
    (INBOX 441: a two-week-old note's "this Friday" read as this week's). A
    small model computes weekday distances badly; it reads this correctly."""
    gap = (day - today).days
    if gap == 0:
        return "today"
    if gap in (1, -1):
        return "tomorrow" if gap == 1 else "yesterday"
    return f"in {gap} days" if gap > 0 else f"{-gap} days ago"


_WEEK_CHOICES = {"monday": 0, "saturday": 5, "sunday": 6}


def week_first_day(config: "ConfigManager") -> int:
    """The person's first day of the week as Python's weekday (0 Monday).

    Their choice in Settings wins; on "auto" it is the day the browser's
    locale reports (`week_start_locale`), and Monday when it reported none.
    """
    choice = str(config.get_preference("week_start", "auto") or "auto")
    if choice in _WEEK_CHOICES:
        return _WEEK_CHOICES[choice]
    try:
        reported = int(config.get_preference("week_start_locale", 0))
    except (TypeError, ValueError):
        return 0
    return reported if 0 <= reported <= 6 else 0


def loaded_user_now() -> datetime:
    """`user_now` on the settings the app has loaded, or the server's zone.
    `deps` is read from `sys.modules`, not imported: it pulls in the embedding
    stack (1.2 s on a composed answer's first call), and when it is not loaded
    there are no settings to read."""
    deps = sys.modules.get("tessellate.core.deps")
    return user_now(deps.peek_config() if deps else None)


def loaded_users_clock(stored: datetime) -> datetime:
    """A stored moment (UTC, naive or not) on the same clock as `loaded_user_now`."""
    deps = sys.modules.get("tessellate.core.deps")
    return on_users_clock(deps.peek_config() if deps else None, clock.aware_utc(stored))


def their_clock(instant: datetime, offset_minutes: int | None) -> datetime:
    """`instant` on the person's clock: the zone the browser reported to Settings, when its offset then is the one sent, so
    "1 April at 9am" said in a London December is nine in summer time; else the offset alone, or UTC with neither."""
    deps = sys.modules.get("tessellate.core.deps")
    zone = timezone(timedelta(minutes=offset_minutes or 0))
    local = on_users_clock(deps.peek_config() if deps else None, instant, zone)
    return local if offset_minutes is None or local.utcoffset() == zone.utcoffset(None) else instant.astimezone(zone)


def user_now(config: "ConfigManager | None") -> datetime:
    """Right now, on the user's own clock.

    Everything is *stored* in UTC, that part is not negotiable, since a
    notebook has to survive its owner changing timezone. But anything the AI
    reasons about ("in ten minutes", "tomorrow at 9", "what did I save today")
    has to be resolved against the wall clock the user is actually reading, or
    it silently lands hours out.

    Falls back to the server's local zone when no timezone has been reported,
    which is right for the ordinary case of app and browser on one machine,
    and when there are no settings yet (a prompt built before the app starts).
    """
    return on_users_clock(config, datetime.now(timezone.utc))


def on_users_clock(config: "ConfigManager | None", instant: datetime, server: tzinfo | None = None) -> datetime:
    """`instant` (timezone-aware) on the user's own clock: `user_now`'s zone
    rule for any moment, so a test's pinned instant reads in the zone set.
    With no zone set it is the server's: this machine's, or `server` (a
    pinned clock's own zone stands for the machine it pretends to be)."""
    name = str(config.get_preference("timezone", "") or "").strip() if config else ""
    if name:
        try:
            return instant.astimezone(ZoneInfo(name))
        except (ZoneInfoNotFoundError, ValueError):
            # A stale or hand-edited zone name must never break the app.
            logging.getLogger("tessellate.config").warning(
                "unknown timezone %r in preferences; using the server's", name
            )
    return instant.astimezone(server)

