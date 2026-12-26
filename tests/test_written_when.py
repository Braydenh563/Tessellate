"""Source text: only for how the page wires the dates (a browser is needed to press them); the days themselves are run.

When each part of a document was written (`entry/written_when.py`, `GET /documents/{id}/written`), from the versions
it keeps: a line keeps its day however far it moves, and a reworded one says both days."""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from pathlib import Path

from tessellate.entry.written_when import parts
from tests._clock import least_cpu

ROOT = Path(__file__).resolve().parent.parent
DAYS = [datetime(2026, 1, 1) + timedelta(days=30 * i) for i in range(6)]


def said(versions: list[str], *, by: tuple[str, ...] = (), whole: bool = True) -> dict[str, tuple[int, int, str]]:
    """`versions`, each written on its own day: every line of the last with (first, last) as places in DAYS."""
    rows = [(text, DAYS[i + 1], by[i] if by else "edit") for i, text in enumerate(versions[:-1])]
    now = versions[-1].splitlines()
    found = parts(rows, versions[-1], DAYS[0], whole=whole)
    return {now[n]: (DAYS.index(p.origin.first), DAYS.index(p.origin.last), p.origin.by) for p in found for n in range(p.line, p.to + 1) if now[n]}


def test_a_document_never_changed_is_all_of_its_first_day():
    assert said(["# Plan\n\nDig the bed."]) == {"# Plan": (0, 0, "edit"), "Dig the bed.": (0, 0, "edit")}


def test_a_line_added_later_has_its_own_day_and_the_rest_keep_theirs():
    found = said(["# Plan\n\nDig the bed.", "# Plan\n\nDig the bed.\n\nSow the beans in May."])
    assert found["Dig the bed."] == (0, 0, "edit") and found["Sow the beans in May."] == (1, 1, "edit")


def test_a_reworded_line_says_both_days_and_who_changed_it():
    found = said(["The kiln takes nine hours to cool.", "The kiln takes eleven hours to cool down."], by=("ai",))
    assert found["The kiln takes eleven hours to cool down."] == (0, 1, "ai")


def test_moved_ticked_indented_and_put_back_lines_are_as_old_as_they_were():
    found = said([
        "- [ ] Order the clay\n- [ ] Ring Ines\n\nA note on glazes.",
        "- [x] Order the clay",
        "A note on glazes.\n\n  - [x] Ring Ines\n- [x] Order the clay",
    ])
    assert set(found.values()) == {(0, 0, "edit")}


def test_a_replaced_line_is_a_new_one():
    assert said(["Slugs ate the lettuce.", "Copper tape round every bed."])["Copper tape round every bed."] == (1, 1, "edit")


def test_versions_let_go_leave_the_oldest_words_as_by_then():
    found = parts([("One line here.", DAYS[2], "edit")], "One line here.\nAnother since.", DAYS[1], whole=False)
    assert [p.origin.before for p in found] == [True, False]


def test_a_long_document_with_every_version_kept_is_read_quickly():
    r = random.Random(3)
    words = "clay glaze kiln cone wax slip bisque ash iron cobalt rim foot wall throw trim dry fire cool shelf cone".split()
    lines = [" ".join(r.choices(words, k=14)) + f" {i}." for i in range(3000)]
    rows = []
    for i in range(40):
        rows.append(("\n\n".join(lines), DAYS[0] + timedelta(days=i), "edit"))
        for _ in range(60):
            lines[r.randrange(len(lines))] = " ".join(r.choices(words, k=14)) + f" {i}."
    took, _ = least_cpu(lambda: parts(rows, "\n\n".join(lines), DAYS[0]), under=2)
    assert took.took < 2


# --- the route ---------------------------------------------------------------------------


def test_the_route_reads_the_versions_kept(client):
    made = client.post("/documents", json={"title": "Allotment", "content": "# Allotment\n\nThe bed by the fence."}).json()
    client.put(f"/documents/{made['id']}", json={"content": "# Allotment\n\nThe bed by the fence.\n\nBeans went in today."})
    said_now = client.get(f"/documents/{made['id']}/written").json()
    assert said_now["versions"] == 1
    assert [(p["line"], p["to"]) for p in said_now["parts"]] == [(0, 2), (4, 4)]
    assert not any(p["before"] for p in said_now["parts"])


def test_a_document_that_is_not_there_is_a_404(client):
    answer = client.get("/documents/9999/written")
    assert answer.status_code == 404


# --- the page ------------------------------------------------------------------------------


def _js(name: str) -> str:
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


def test_the_history_offers_the_dates_only_where_there_are_words_and_days():
    history = _js("documents-history.js")
    assert 'lazyScript("/js/documents-written.js")' in history
    assert 'docHistoryDates.classList.toggle("hidden", docFileType().ext !== "md" || !entries.length)' in history


def test_a_pressed_date_opens_the_history_at_that_sitting_and_gets_the_focus_back():
    written = _js("documents-written.js")
    assert "openDocHistory({ at: said.last })" in written
    assert 'addEventListener("close", () => el.isConnected && el.focus({ preventScroll: true }), { once: true })' in written


def test_a_redrawn_page_gets_its_dates_back_and_wakes_no_observer_of_its_own():
    assert "window.docWrittenDates?.redrawn(preview)" in _js("documents-preview.js").split("function renderDocPreview(")[1].split("\n  }\n")[0]
    written = _js("documents-written.js")
    assert "watchDocGutter(el)" in written and "Observer(" not in written and "requestAnimationFrame" not in written


def test_the_dates_never_print():
    css = (ROOT / "frontend" / "css" / "doc-written-lazy.css").read_text(encoding="utf-8")
    printed = css.split("@media print")[1]
    assert ".doc-written-mark" in printed and ".doc-written-head" in printed and "display: none" in printed


def test_a_version_leads_to_its_day_and_an_empty_range_leads_to_the_rest():
    menu = _js("documents-history.js").split("function docHistoryRowMenu")[1].split("return kebabMenu")[0]
    assert 'timelineCalendarCall("timelineCalendarOn", timelineBucketKey(parseServerTime(entry.created_at), "day"))' in menu
    says = _js("timeline.js").split("function timelineEmptySays")[1].split("\n}\n")[0]
    assert 'range.value !== "0" && allEntries.length > 0' in says and "data-timeline-all" in says
    assert "data-timeline-all" in (ROOT / "frontend" / "surfaces" / "timeline.html").read_text(encoding="utf-8")
