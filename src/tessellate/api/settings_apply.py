"""A preference validated and written, with the side effects its key carries.

The leaf under Settings: `routes_settings` (PUT /preferences, a restored zip) and the AI's own
acts and tools (`ai/app_acts`, `ai/tools/notebook_actions`) all write a preference through
`_apply_preference`, so they cannot disagree. It lives apart from the routes so those callers need
not import the route module, which imports them back (an import cycle through `ai.tools` and
`ai.commands`). The one validator that needs the tool registry, `skills`, is registered here by
`routes_settings` (`register_validator`) rather than imported."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from tessellate.api.routes_categories import CATEGORY_PALETTE_KEYS
from tessellate.core import backup, deps
from tessellate.core.validation_copy import preference_label, preference_value
from tessellate.entry import manager

#: Validators that live above this module, by preference key.
_REGISTERED: dict[str, Callable] = {}


def register_validator(key: str, check: Callable) -> None:
    """Let a module above this one validate `key` (the skills list needs the tool registry)."""
    _REGISTERED[key] = check


#: Quick access holds eight tiles at most (the row is five across at the
#: desktop width; more would wrap). The request model's own cap is looser so a
#: stale client sending nine is cleaned here rather than failing the whole
#: save, which is the same reason `_validated_context_windows` cleans.
QUICK_ACCESS_MAX = 8


def _validated_quick_access(value: object) -> list[str]:
    """Strings only, trimmed, no repeats, short, and at most `QUICK_ACCESS_MAX`.

    Whether an id still names anything is the frontend's question (a command
    can be renamed away by a later version, and the tile then simply is not
    drawn); the server only keeps the stored list from becoming a blob.
    """
    if not isinstance(value, list):
        return []
    cleaned: list[str] = []
    for item in value:
        key = item.strip() if isinstance(item, str) else ""
        if key and len(key) <= 80 and key not in cleaned:
            cleaned.append(key)
    return cleaned[:QUICK_ACCESS_MAX]


#: The keys a tile's highlight may be: the category swatches (one palette for
#: every colour a person picks), the theme's accent, and an explicit "none"
#: (which is how the first tile turns its default accent off).
QUICK_TINT_KEYS = frozenset(("accent", "none")) | frozenset(CATEGORY_PALETTE_KEYS)


def _validated_quick_tints(value: object) -> dict[str, str]:
    """Known keys only, short ids, and a bounded map.

    The value ends up in a CSS custom property (`--quick-tint`, through a
    lookup in the frontend), so nothing but a palette key is ever stored. The
    frontend prunes ids that left the row; the cap only keeps a stale map from
    growing without end.
    """
    if not isinstance(value, dict):
        return {}
    cleaned: dict[str, str] = {}
    for raw_id, tint in value.items():
        tile = raw_id.strip() if isinstance(raw_id, str) else ""
        if tile and len(tile) <= 80 and isinstance(tint, str) and tint in QUICK_TINT_KEYS:
            cleaned[tile] = tint
        if len(cleaned) >= 32:
            break
    return cleaned


#: The dashboard hero's look (dash-hero.js `LOOK`): each choice and the values
#: that are not its default. Anything else is dropped: the values become data
#: attributes on the hero.
_HERO_LOOK = {
    "style": ("tiles", "dial"),
    "face": ("atkinson", "mono"),
    "size": ("s", "m", "l", "xl"),
    "weight": ("regular",),
    "colour": ("accent", "muted"),
    "place": ("left", "below"),
    "date": ("long", "short", "numeric", "none"),
    "seconds": ("on",),
}


def _validated_hero_look(value: object) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {key: value[key] for key, allowed in _HERO_LOOK.items() if value.get(key) in allowed}


#: Preferences the autonomous loop reads at the top of each pass. Changing
#: any of these should take effect on the loop's next tick, not its next
#: *scheduled* tick, which could be hours away, so writing one of these
#: wakes the loop early instead of leaving it asleep on a stale value.
_AUTONOMOUS_PREFS = frozenset(
    {
        "autonomous_tasks_enabled",
        "battery_efficient_mode",
        "autonomous_tasks_interval_hours",
        "auto_tag_enabled",
        "auto_link_enabled",
        "auto_dedupe_enabled",
        "auto_stale_review_enabled",
        "auto_capture_enabled",
    }
)


#: Preference keys that never reach the audit log (Library → Activity).
#: Reported directly: "idk what the go is with all the 'Edited your
#: settings' stuff", a click that toggles a status-bar icon or drags a
#: corner-rounding slider produced the exact same "Edited your settings"
#: row as changing the model backend or the auto-lock timeout, so the one
#: feed meant to answer "what did I actually do" was mostly cosmetic noise
#: with the real changes buried in it. `ui_state` alone is most of that
#: noise: it is the interface's *entire* look (theme, palette, corners,
#: zoom, shadow, glass, motion, see its own docstring above) behind one
#: key, so every appearance tweak wrote a row. The rest here are one-shot
#: internal bookkeeping (`*_intro_seen`, `tray_hide_explained`) or the two
#: status-bar toggles (§ this session): never a change a person would
#: describe as "something I did", only as "how it looks/behaves".
#: `set_preference` still runs for all of them; only the audit row is
#: skipped, so nothing about what is saved or restored changes.
_QUIET_PREFERENCE_KEYS = frozenset(
    {
        "ui_state",
        "status_bar_hidden",
        "status_bar_clock",
        "console_view_intro_seen",
        "tray_hide_explained",
        "word_tune",
    }
)


#: The audit log is kept for ever and shown in Activity, so a setting's words
#: go into it only when they are a short plain value. A name, a profile, a
#: dictionary of the person's words, a whole skill or persona were each copied
#: in full at every save (the profile was the one exception).
_PERSONAL_PREFERENCE_KEYS = frozenset({"user_profile", "display_name"})


def _preference_detail(key: str, value: object) -> str:
    #: A short list of short words (disabled_tools=['find_contradictions']) is
    #: a setting, not the person's words, and Activity is where it is checked.
    short_list = (
        isinstance(value, list)
        and len(value) <= 12
        and all(isinstance(v, str) and len(v) <= 40 for v in value)
        and key not in {"writing_dictionary", "link_offer_ignored", "skills", "personas"}
    )
    plain = short_list or isinstance(value, (bool, int, float)) or (isinstance(value, str) and len(value) <= 80)
    if key in _PERSONAL_PREFERENCE_KEYS or not plain:
        return f"{preference_label(key)}: changed"
    return f"{preference_label(key)}: {preference_value(value)}"


#: One window per model, cleaned at the door.
#:
#: Written by hand into a number box, so it is exactly the kind of value that
#: arrives as "", "auto", "16k", a negative, or a number somebody meant as
#: megabytes. Anything that is not a positive integer is stored as `None`,
#: which is this setting's own spelling of "auto", rather than rejected: a
#: single bad box must not fail the whole Settings save and lose the other
#: fields the same PUT carries.
#:
#: The upper bound is a sanity rail rather than a policy. A window is tokens,
#: and two million is past every model that exists; a number above it is a typo
#: or a paste, and honouring it would have the app build a prompt it then spends
#: a minute failing to send.
_MAX_SETTABLE_CONTEXT = 2_000_000


def _validated_context_windows(value: object) -> dict[str, int | None]:
    if not isinstance(value, dict):
        return {}
    cleaned: dict[str, int | None] = {}
    for name, window in value.items():
        key = str(name).strip()
        #: A model name is a short identifier; a long one is not a model, and
        #: the preferences file is not a place to let one accumulate.
        if not key or len(key) > 200:
            continue
        try:
            wanted = int(window)
        #: OverflowError: JSON's `1e999` is infinity, which has no int.
        except (TypeError, ValueError, OverflowError):
            cleaned[key] = None
            continue
        cleaned[key] = wanted if 0 < wanted <= _MAX_SETTABLE_CONTEXT else None
    return cleaned


def _validated_currency_rates(value: object) -> dict:
    """A dated table of positive rates by three-letter code; a bad date or no usable rate is the empty (built-in) table."""
    if not isinstance(value, dict) or not isinstance(value.get("rates"), dict):
        return {}
    try:
        when = date.fromisoformat(str(value.get("date")))
    except ValueError:
        return {}
    from tessellate.ai import currency_rates

    rates: dict[str, float] = {}
    for code, rate in value["rates"].items():
        key = str(code).strip().upper()
        try:
            number = float(rate)
        except (TypeError, ValueError, OverflowError):
            continue
        #: Only codes the recogniser can name: a rate for any other could never be asked for.
        if key in currency_rates.RATES and key != "USD" and 0 < number < 1e9:
            rates[key] = number
    return {"date": when.isoformat(), "rates": rates} if rates else {}


def _validated_birthday(value):  # noqa: ANN001, ANN202
    """A day that exists (not 2026-02-30), or "" for none."""
    from datetime import date

    text = str(value or "")
    if text:
        try:
            date.fromisoformat(text)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Not a date.") from exc
    return text


def _validated_preference(key: str, value):  # noqa: ANN001, ANN202
    """The value as it is stored. A skill saved from the editor goes through
    exactly what `save_skill` goes through, so a skill the AI can write is a
    skill the UI can write, and neither can store one that won't run."""
    check = {
        "custom_templates": _validated_templates,
        "export_save_dir": _validated_export_dir,
        "backup_copy_dir": _validated_backup_copy_dir,
        "dashboard_quick_access": _validated_quick_access,
        "dashboard_quick_tints": _validated_quick_tints,
        "dashboard_hero": _validated_hero_look,
        "model_context_windows": _validated_context_windows,
        "currency_rates": _validated_currency_rates,
        "birthday": _validated_birthday,
    }.get(key) or _REGISTERED.get(key)
    return check(value) if check else value


def search_by_meaning_switched(on: bool) -> None:
    """On: load the model and fill the notes with no vector, as one background
    job. Off: free the model; the vectors stay for when it is on again."""
    service = deps.get_embeddings()
    if not on:
        service.drop_model()
        return
    service.reset_failure_state()
    from tessellate.ai import embeddings
    from tessellate.core import jobs

    jobs.enqueue("embed-warm", embeddings.warm_then_backfill, service, deps.get_db().session, name="search by meaning")


def _apply_runtime_preference(key: str, value) -> None:
    """The model, search and egress side effects of one preference key."""
    if key == "semantic_auto_install":
        # The ask-once question is settled only by a write that says so
        # (`answered`, routes_settings.update_preferences, L-world-class-943).
        if value:
            # A yes starts the download now, as a visible task, rather than
            # at the next save: reset the "not allowed" state, embed once,
            # then fill the notes saved while the question was open.
            search_by_meaning_switched(True)
    if key == "warm_search_model_at_launch" and value:
        # Switched on mid-session: load it now rather than at the next
        # launch. Idempotent, so a model already warm costs nothing.
        from tessellate.ai import embeddings

        embeddings.start_warmup(deps.get_embeddings(), deps.get_db().session)
    if key == "offline_lock":
        from tessellate.core import egress

        egress.set_offline_lock(bool(value))
        #: By name, not an import: `app.startup` loaded it, and an import here closes a 12-module cycle through the tool table.
        mcp_tools = sys.modules.get("tessellate.ai.mcp_tools")
        if mcp_tools is not None:
            mcp_tools.sync()


def _heard(config, values: dict) -> dict:  # noqa: ANN001
    """The writes to make: word weights learned while Adapt to me is off are dropped."""
    if config.get_preference("adapt_to_me", True):
        return values
    return {k: v for k, v in values.items() if k != "word_tune"}


def _trim_word_said(config, weights: dict | None) -> None:  # noqa: ANN001
    """A word that faded out of the weights takes what was said of it (`ai/adapt_writing`). A forget-all keeps
    it, so that its Undo, which saves the old weights, gets the reasons back too."""
    said = config.get_preference("word_said", {}) or {}
    if weights and not said.keys() <= weights.keys():
        config.set_preference("word_said", {word: how for word, how in said.items() if word in weights})


def _apply_preference(config, session: Session, key: str, value) -> None:
    """One validated preference written, with the side effects its key carries."""
    value = _validated_preference(key, value)
    config.set_preference(key, value)
    if key == "word_tune":
        _trim_word_said(config, value)
    if key in ("season_hemisphere", "season_locale"):
        from tessellate.ai import recognise

        recognise.configure_hemisphere(
            config.get_preference("season_hemisphere", "auto"), config.get_preference("season_locale", "")
        )
    if key in ("briefing_frequency", "briefing_time"):
        from tessellate.ai import briefing

        if key == "briefing_frequency":
            #: A new choice arms from now: switching it on at three o'clock writes nothing for this morning.
            config.set_preference("briefing_last_slot", "")
        briefing.configure(config)
    if key == "currency_rates":
        from tessellate.ai import currency_rates

        currency_rates.configure_rates(value)
    if key == "holiday_region":
        from tessellate.ai import recognise_holidays

        recognise_holidays.configure_holiday_region(str(value or ""))
    if key == "date_order":
        from tessellate.ai import recognise

        recognise.configure_date_order(str(value))
    if key == "time_format":
        from tessellate.ai import clock_words

        clock_words.configure_time_format(str(value))
    if key == "before_includes_day":
        from tessellate.search import query as search_query

        search_query.configure_before(bool(value))
    _apply_runtime_preference(key, value)
    if key in _QUIET_PREFERENCE_KEYS:
        return
    manager.log_action(session, "edited", "preferences", detail=_preference_detail(key, value))


def _wake_autonomous(config, changed_keys: set) -> None:
    """Wake the librarian after one of its settings changed; stop a pass that was switched off."""
    if not changed_keys & _AUTONOMOUS_PREFS:
        return
    from tessellate.ai import autonomous

    #: **Switching it off stops the pass that is running, not only the next
    #: one.** Reported: "autonomous background agent tasks need to be fixed
    #: as I have accidentally turned them on multiple times and then I cant
    #: quit them, and then I turn battery saver mode on to try and stop
    #: them". Both are true of the code as it was: `wake()` only shortens
    #: the *sleep* between passes, and the enabled/battery checks run at the
    #: top of a pass, so a pass already walking the notebook read neither
    #: until it finished, which for a large notebook is many minutes of an
    #: agent the user has just told to stop.
    #:
    #: `request_stop()` sets the same flag the Quit button in the tasks
    #: panel sets, and `_run_optimization` checks it between every step, so
    #: the pass ends at its next checkpoint. Only on the way *off*: turning
    #: the librarian on, or changing its interval, should not kill a pass
    #: that is midway through being useful.
    turned_off = "autonomous_tasks_enabled" in changed_keys and not config.get_preference(
        "autonomous_tasks_enabled", False
    )
    battery_on = "battery_efficient_mode" in changed_keys and config.get_preference(
        "battery_efficient_mode", False
    )
    if turned_off or battery_on:
        autonomous.request_stop()
    autonomous.wake()


def _validated_templates(raw: list[dict]) -> list[dict]:
    """Every saved template, name-checked, or a 422 naming the collision.

    Two items cannot share a name. Rejecting (rather than de-duping, the way
    `addSkill` on the frontend quietly does for skills) was the deliberate
    choice here: silently dropping a *different* saved template because its
    name was reused would be a surprise deletion of someone's own text,
    which a skill's shorter prompt doesn't risk in the same way. A name that
    is a built-in's is not a collision: it is how a built-in is edited
    (`template_acts.BUILTIN_TEMPLATE_NAMES`), and there can be one such edit per
    built-in for the same reason there can be one template per name.
    """
    seen: set[str] = set()
    out = []
    for item in raw:
        name = (item.get("name") or "").strip()
        if name in seen:
            raise HTTPException(
                status_code=422,
                detail=f"“{name}” is already used by another template.",
            )
        seen.add(name)
        out.append(item)
    return out


def _validated_export_dir(raw: str) -> str:
    """An absolute, existing, writable directory, or a 422 saying which
    check failed. Empty string always passes (resets to the default,
    `data_dir/exports`). Checked here, at save time, rather than at export
    time: a bad path caught now is a rejected preference; caught later it's
    a lost file, discovered only when the next export silently goes nowhere
    the user can find.
    """
    value = raw.strip()
    if not value:
        return ""
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise HTTPException(status_code=422, detail="Use a full path, not a relative one.")
    if not path.is_dir():
        raise HTTPException(status_code=422, detail=f"{path} isn't a folder that exists.")
    if not os.access(path, os.W_OK):
        raise HTTPException(status_code=422, detail=f"{path} isn't writable.")
    return str(path)


def _validated_backup_copy_dir(raw: str) -> str:
    """The second place a backup is copied to: the export folder's checks
    (absolute, exists, writable; empty clears it), and not the app's own
    backups folder, which would copy each file onto itself."""
    value = _validated_export_dir(raw)
    if value:
        own = os.path.realpath(backup.backups_dir(deps.get_config().data_dir))
        if os.path.realpath(value) == own:
            raise HTTPException(status_code=422, detail="That is already where backups are kept. Choose another folder.")
    return value

