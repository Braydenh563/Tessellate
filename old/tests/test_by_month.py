"""CHANGELOG.md and HISTORY.md are cut by month (L-general-3710): nothing is lost, and each stays one month long."""

from __future__ import annotations

from collections import Counter

import pytest

from scripts import by_month

LOG = """# Changelog

## [Unreleased]

- New.

## [0.8.0] - 2026-12-13

- December.

## [0.7.0] - 2026-11-05

- November.

## Development history

Undated.
"""
BUILT = """# Built

## A pass, 2026-12-20

One.

## Moved from the LEDGER
- [x] **L-chat-3** `chat` open, S: c. From x, 2026-12-21. Built: y
- [x] **L-chat-2** `chat` open, S: b. From x, 2026-11-02, due 2031-01-01. Built: y
- [x] **L-chat-1** `chat` open, S: a. From x. Built: y

## A pass, 2026-10-04

Two.
"""


def _kind(tmp_path, text):
    path = tmp_path / "RECORD.md"
    path.write_text(text, encoding="utf-8")
    return path, tmp_path / "months", "Record"


def test_each_older_release_goes_to_its_month_and_the_whole_reads_the_same(tmp_path):
    """Runs the split on a sample; the files read are the ones it wrote."""
    kind = _kind(tmp_path, LOG)
    assert [f.name for f in by_month.cut(kind)] == ["2026-11.md"]
    assert "0.8.0" in kind[0].read_text(encoding="utf-8") and "0.7.0" not in kind[0].read_text(encoding="utf-8")
    assert by_month.whole(kind) == LOG
    assert by_month.cut(kind) == []


def test_closed_rows_go_one_by_one_and_a_row_with_no_date_follows_the_one_before(tmp_path):
    """Runs the split on a sample; the files read are the ones it wrote."""
    kind = _kind(tmp_path, BUILT)
    by_month.cut(kind)
    kept = kind[0].read_text(encoding="utf-8")
    november = (kind[1] / "2026-11.md").read_text(encoding="utf-8")
    assert "L-chat-3" in kept and "L-chat-2" not in kept
    assert "L-chat-2" in november and "L-chat-1" in november and by_month.ROWS_HEAD in november
    assert not Counter(BUILT.split("\n")) - Counter(by_month.whole(kind).split("\n"))


def test_a_section_a_merge_brought_back_is_not_filed_twice(tmp_path):
    kind = _kind(tmp_path, LOG)
    by_month.cut(kind)
    kind[0].write_text(LOG, encoding="utf-8")
    by_month.cut(kind)
    assert by_month.whole(kind) == LOG


@pytest.mark.parametrize("kind", [by_month.CHANGELOG, by_month.HISTORY], ids=["changelog", "history"])
def test_the_records_hold_two_months_at_most(kind):
    """The month that ended is cut by `python scripts/by_month.py`; one may wait, two may not. A merge that brought the
    old months back shows here too."""
    _, older = by_month.split(kind[0].read_text(encoding="utf-8"))
    assert len(older) <= 1, f"{kind[0].name} still holds {sorted(older)}: run python scripts/by_month.py"


def test_a_link_still_points_at_its_file_from_the_months_own(tmp_path):
    """Runs the split on a sample; the files read are the ones it wrote."""
    (tmp_path / "PLAN.md").write_text("x", encoding="utf-8")
    log = LOG.replace("- November.", "- [Plan](PLAN.md#a), [site](https://a.b/PLAN.md), `[words](url)`.")
    kind = _kind(tmp_path, log)
    by_month.cut(kind)
    assert "[Plan](../PLAN.md#a), [site](https://a.b/PLAN.md), `[words](url)`" in (kind[1] / "2026-11.md").read_text(encoding="utf-8")
    assert by_month.whole(kind) == log
