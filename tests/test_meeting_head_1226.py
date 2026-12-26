"""A meeting sheet opened from the Dashboard is headed by the meeting's own title, not "Meeting"."""

from tests._live_server import run_node


def test_the_sheet_is_headed_by_the_meetings_title_with_no_note_list_read(tmp_path):
    out = run_node(tmp_path, "_meeting_head_live.js")
    assert out == {"heading": "Harbour planning", "properties": True}, out
