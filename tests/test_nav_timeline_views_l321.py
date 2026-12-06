"""Source text: Back and Forward are browser history, which pytest cannot drive, so these read the source that pushes the entries.

Timeline views are places Back and Forward walk (L-ui-modernisation-321).

Measured with a sweep over every top tab, Notes and Library sub-tab: all
recorded an entry except the Timeline's Feed, Table and Calendar buttons.
Now each records `view:<mode>`, restores it, and reads "Timeline: Calendar".
"""

from tests._app_js import all_js_text as app_js_text


def test_view_buttons_record_and_history_restores():
    js = app_js_text()
    click = js[js.index("function onTimelineViewPress(") :][:900]
    assert 'recordTabVisit("timeline", `view:${mode}`)' in click
    restore = js[js.index("async function openHistoryEntry(") :][:7000]
    assert 'entry.tab === "timeline" && /^view:(feed|table|calendar)$/' in restore
    assert 'prefs.set("timeline-view", entry.section.slice("view:".length))' in restore


def test_label_names_the_view():
    js = app_js_text()
    label = js[js.index("function entryLabel(") :][:2200]
    assert 'entry.section.startsWith("view:")' in label
