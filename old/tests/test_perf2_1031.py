"""perf-1031 findings 1 and 2 (perf2-1031): work the person cannot see is skipped.
Each test names the cost it keeps out; the numbers are in CHANGELOG.md."""

from tests._app_js import frontend_text


def _body(text: str, start: str, end: str) -> str:
    i = text.index(start)
    return text[i : text.index(end, i)]


def test_a_list_nobody_can_see_is_not_repainted_as_pages_arrive():
    # Behind the Dashboard on a reload the Notes list was rebuilt 6 to 10 times
    # (1.4 s of main thread at 4x). The progress paint, the spaces answer and the
    # map index answer ask `renderEntriesWhenShown`; the reveal draws it once.
    notes = frontend_text("notes-list.js")
    assert 'renderEntriesWhenShown(list === "append");' in _body(notes, "function paintEntriesProgress(", "function renderEntriesWhenShown")
    gate = _body(notes, "function renderEntriesWhenShown(", "const ENTRIES_PROGRESS_LIST_MAX")
    assert 'classList.contains("hidden")' in gate and 'dataset.stale = "1"' in gate
    assert "renderEntriesWhenShown();" in _body(frontend_text("notes-list-late.js"), "ensureMapChipsFor.landed = ", "\n};\n")
    assert "renderEntriesWhenShown()" in frontend_text("spaces-find.js")
    reveal = _body(frontend_text("navigation.js"), "function revealTab(name)", "window.nameMarkBuddyTabChanged")
    assert 'if (name === "notes" && $("entry-list").dataset.stale) renderEntries();' in reveal


def test_a_real_render_clears_the_owed_paint():
    notes = frontend_text("notes-list.js")
    assert "delete list.dataset.stale;" in _body(notes, "function renderEntries(", "closeNotePageIfGone();")


def test_a_hidden_gutter_costs_a_key_nothing():
    # `renderDocGutter` walks every `.doc-gutter` in the page before it reads one
    # (394 ms over 61 keys at 4x in a 14k-node page): the listeners look at their
    # own gutter first.
    js = frontend_text("documents.js")
    mount = _body(js, "const paint = () => {", 'textarea.addEventListener("scroll"')
    assert mount.index('gutter.classList.contains("hidden")') < mount.index("renderDocGutter(textarea)")
    assert 'textarea.addEventListener("input", paint);' in mount
    assert 'for (const type of ["focus", "blur", "keyup", "mouseup"]) textarea.addEventListener(type, paint);' in mount


def test_a_long_list_repaints_only_on_its_first_and_last_page():
    # 2,000 notes repainted the whole list about eight times as pages arrived
    # (5.7 s blocked at 4x, the last frame 910 ms). Past 600 rows a page in
    # between refreshes the status bar only; the first and last page still paint.
    notes = frontend_text("notes-list.js")
    assert "const ENTRIES_PROGRESS_LIST_MAX = 600;" in notes
    schedule = _body(notes, "function scheduleEntriesProgress()", "async function loadEntries")
    # perf3-1031: past the max a middle page appends its rows or waits (the
    # window takes new rows, `noteListGrownBy`); it still never rebuilds.
    assert "allEntries.length <= ENTRIES_PROGRESS_LIST_MAX" in schedule
    paint = _body(notes, "function paintEntriesProgress(", "function renderEntriesWhenShown")
    assert "renderStatusBar();" in paint and 'if (list) renderEntriesWhenShown(list === "append");' in paint
    loop = _body(notes, "const lastPage = offset >= total", "renderSidebar();")
    assert "if (first || lastPage) paintEntriesProgress();" in loop


def test_orphans_are_counted_against_the_link_ends_not_per_note(client):
    # `GET /statistics` took 2.2 s at 2,000 notes (6 to 9 s at 5,000), 1.9 s of it in
    # the orphans count: an EXISTS with an IN-subquery that re-ran the link join
    # for every note. The ends are read once; the figures must not move.
    import json
    from datetime import datetime, timezone

    from sqlalchemy import event

    from tessellate.ai import stats_page, stats_period
    from tessellate.core import deps
    from tessellate.core.database import Entry, EntryLink

    with deps.get_db().session() as session:
        notes = []
        for text in ("a one", "b two", "c three", "d four", "e five", "f six", "g seven"):
            entry = Entry(content=text, tags=json.dumps([]))
            session.add(entry)
            session.flush()
            notes.append(entry)
        a, b, c, d, e, f, g = notes
        d.archived_at = datetime(2026, 10, 1, tzinfo=timezone.utc)  # not counted: no end
        e.deleted_at = datetime(2026, 10, 1, tzinfo=timezone.utc)  # binned: no end
        f.is_private = True  # private: no end
        session.add_all(
            [
                EntryLink(source_entry_id=a.id, target_entry_id=b.id),  # a to b: both linked
                EntryLink(source_entry_id=c.id, target_entry_id=c.id),  # a note linked to itself
                EntryLink(source_entry_id=g.id, target_entry_id=e.id),  # to a binned note: not a link
                EntryLink(source_entry_id=f.id, target_entry_id=g.id),  # from a private note: not a link
                EntryLink(source_entry_id=d.id, target_entry_id=a.id),  # from an archived note: not a link
            ]
        )
        session.commit()
        seen: list[str] = []

        def record(conn, cursor, statement, params, context, many):
            seen.append(statement)

        engine = session.get_bind()
        event.listen(engine, "before_cursor_execute", record)
        try:
            now = datetime(2026, 10, 14, 15, tzinfo=timezone.utc)
            page = stats_page.page(session, now, stats_period.named("all", now.date()))
        finally:
            event.remove(engine, "before_cursor_execute", record)
    figures = {one["key"]: one["value"] for one in page["headline"] + [f for section in page["sections"] for f in section["figures"]]}
    # Counted notes: a, b, c and g; a link is between two of them (the archived one's is not counted since 2026-12-22).
    assert figures["links"] == 2  # a-b, c-c
    assert figures["unlinked"] == 1  # g alone
    assert not [s for s in seen if "count(entries.id)" in s and "EXISTS" in s.upper()]


def test_search_reasons_are_drawn_into_the_rows_on_screen():
    # Each settled note search rebuilt the list a second time only to add the
    # "why this result" lines (180 ms a rebuild at 4x, 2,000 notes). Without a
    # typo correction the reasons now go into the rows already there; with one,
    # the listed notes change, so that case still redraws. The function sits in
    # the lazy notes-lazy.js (its stand-in is in lazy-entries.js) so the boot
    # scripts do not grow.
    lazy = frontend_text("notes-lazy.js")
    refresh = _body(lazy, "async function refreshNoteSearchWhy()", "function paintSearchWhy()")
    assert "if (noteSearchCorrectionShown || (noteSearchCorrection && noRows)) renderEntries.again();" in refresh
    assert "else paintSearchWhy();" in refresh
    assert refresh.rstrip().endswith("}")
    paint = lazy[lazy.index("function paintSearchWhy()") :]
    assert ":not(.row-shell)" in paint and "whyThisResultChip(" in paint and '"entry-why"' in paint
    assert '":scope > .entry-meta"' in paint and ".after(line)" in paint
    assert "refreshNoteSearchWhy" in frontend_text("lazy-entries.js")
    assert "async function refreshNoteSearchWhy" not in frontend_text("notes-list-late.js")  # whyThisResultChip moved there (L-general-153)
