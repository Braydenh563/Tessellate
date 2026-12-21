"""The four learned stores (L-general-2321..2323, L-chat-2238): fixed clock, simulated use."""

from datetime import datetime, timedelta

import pytest

from tessellate.ai import adapt_answers, adapt_capture, adapt_home, adapt_pacing, adapt_store

T0 = datetime(2026, 12, 21, 9, 0)
STORES = (adapt_pacing, adapt_capture, adapt_home, adapt_answers)


@pytest.mark.parametrize("mod", STORES)
def test_each_store_exposes_list_edit_remove_reset(mod):
    for name in ("list_items", "edit", "remove", "reset"):
        assert callable(getattr(mod, name))


def test_pacing_learns_per_kind_and_decays(tmp_path):
    for _ in range(4):
        adapt_pacing.record(tmp_path, "link", "dismiss", T0)
    assert adapt_pacing.rate(tmp_path, "link", T0) < 0.6
    assert adapt_pacing.rate(tmp_path, "tag", T0) == 1.0
    assert adapt_pacing.rate(tmp_path, "link", T0 + timedelta(days=120)) > 0.9
    before = adapt_pacing.rate(tmp_path, "link", T0)
    adapt_pacing.record(tmp_path, "link", "more", T0)
    assert adapt_pacing.rate(tmp_path, "link", T0) > before


def test_pacing_quiet_hours_and_edit_remove_reset(tmp_path):
    late = T0.replace(hour=22)
    for _ in range(4):
        adapt_pacing.record(tmp_path, "link", "dismiss", late)
    assert adapt_pacing.quiet_hours(tmp_path, late) == [22]
    assert adapt_pacing.is_quiet(tmp_path, late) and not adapt_pacing.is_quiet(tmp_path, T0)
    adapt_pacing.edit(tmp_path, "link", 1.5, T0)
    assert adapt_pacing.rate(tmp_path, "link", T0) == 1.5
    adapt_pacing.remove(tmp_path, "quiet-hours")
    assert adapt_pacing.quiet_hours(tmp_path, late) == []
    adapt_pacing.remove(tmp_path, "link")
    assert adapt_pacing.rate(tmp_path, "link", T0) == 1.0
    adapt_pacing.reset(tmp_path)
    assert adapt_pacing.list_items(tmp_path, T0) == []


def test_capture_guess_needs_evidence_and_respects_removal_and_exclusion(tmp_path):
    assert adapt_capture.guess(tmp_path, T0) == {"category": None, "tags": []}
    for _ in range(3):
        adapt_capture.record_filed(tmp_path, "Work", ["standup"], T0)
    g = adapt_capture.guess(tmp_path, T0)
    assert g["category"]["value"] == "Work" and g["category"]["why"]
    assert [t["value"] for t in g["tags"]] == ["standup"]
    assert adapt_capture.guess(tmp_path, T0, excluded={"Work"})["category"] is None
    adapt_capture.record_removed(tmp_path, "tag", "standup", T0)
    assert adapt_capture.guess(tmp_path, T0)["tags"] == []
    adapt_capture.remove(tmp_path, "category:Work", T0)
    assert adapt_capture.guess(tmp_path, T0)["category"] is None


def test_capture_edit_and_reset(tmp_path):
    for _ in range(3):
        adapt_capture.record_filed(tmp_path, "Work", [], T0)
    adapt_capture.edit(tmp_path, "category:Work", "Job", T0)
    assert adapt_capture.guess(tmp_path, T0)["category"]["value"] == "Job"
    adapt_capture.reset(tmp_path)
    assert adapt_capture.list_items(tmp_path, T0) == []


def test_home_orders_by_use_and_lock_holds_place(tmp_path):
    cur = ["a", "b", "c"]
    for _ in range(5):
        adapt_home.record_use(tmp_path, "widget", "c", T0)
    assert adapt_home.widget_order(tmp_path, cur, T0) == ["c", "a", "b"]
    adapt_home.lock(tmp_path, "a", 0)
    assert adapt_home.widget_order(tmp_path, cur, T0) == ["a", "c", "b"]
    adapt_home.remove(tmp_path, "lock:a")
    assert adapt_home.widget_order(tmp_path, cur, T0)[0] == "c"
    adapt_home.reset(tmp_path)
    assert adapt_home.widget_order(tmp_path, cur, T0) == cur


def test_home_default_tab_needs_a_clear_lead(tmp_path):
    for _ in range(3):
        adapt_home.record_use(tmp_path, "tab", "graph", T0)
    assert adapt_home.default_tab(tmp_path, T0, ["notes", "graph"], "notes") == "graph"
    for _ in range(2):
        adapt_home.record_use(tmp_path, "tab", "notes", T0)
    assert adapt_home.default_tab(tmp_path, T0, ["notes", "graph"], "notes") == "notes"


def test_answers_move_after_three_alike_say_once_and_undo(tmp_path):
    adapt_answers.record_ask(tmp_path, "shorter", T0)
    adapt_answers.record_ask(tmp_path, "longer", T0)
    assert adapt_answers.default_style(tmp_path) is None
    for _ in range(2):
        adapt_answers.record_ask(tmp_path, "shorter", T0)
    r = adapt_answers.record_ask(tmp_path, "shorter", T0)
    assert adapt_answers.default_style(tmp_path) == "shorter" and r["moved"] == "shorter"
    assert adapt_answers.undo(tmp_path) is None
    outs = [adapt_answers.record_ask(tmp_path, "plainer", T0) for _ in range(3)]
    assert outs[-1]["moved"] == "plainer" and outs[-1]["say"] is None  # told once already


def test_answers_say_once_first_time(tmp_path):
    outs = [adapt_answers.record_ask(tmp_path, "longer", T0) for _ in range(3)]
    assert outs[-1]["say"] and "longer" in outs[-1]["say"]


def test_reminder_times_from_acts_and_snoozes(tmp_path):
    for _ in range(3):
        adapt_answers.record_reminder(tmp_path, "done", T0)
    assert adapt_answers.suggest_hours(tmp_path, T0) == [9]
    for _ in range(2):
        adapt_answers.record_reminder(tmp_path, "snooze", T0)
    assert adapt_answers.suggest_hours(tmp_path, T0) == []


@pytest.mark.parametrize(
    "mod,call",
    [
        (adapt_pacing, lambda m, d: m.record(d, "k", "dismiss", T0)),
        (adapt_capture, lambda m, d: m.record_filed(d, "Work", [], T0)),
        (adapt_home, lambda m, d: m.record_use(d, "tab", "x", T0)),
        (adapt_answers, lambda m, d: m.record_ask(d, "shorter", T0)),
    ],
)
def test_global_switch_off_writes_nothing(tmp_path, mod, call):
    adapt_store.set_on(tmp_path, False)
    call(mod, tmp_path)
    assert not (tmp_path / "adapt" / f"{mod.NAME}.json").exists()


def test_private_notes_never_feed(tmp_path):
    assert not adapt_capture.record_filed(tmp_path, "Secret", ["x"], T0, private=True)
    assert not adapt_pacing.record(tmp_path, "k", "accept", T0, private=True)
