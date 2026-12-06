"""L-ui-modernisation-342: Start and open recorder starts; the key step scales; a recovered take is measured."""

from __future__ import annotations

from tests._app_js import frontend_text

REC = frontend_text("meetings-recordings.js")
MEET = frontend_text("meetings.js")


def test_start_and_open_recorder_starts_recording():
    assert "meetingRecordInto(made.id, true)" in MEET
    body = MEET.split("function meetingRecordInto(entryId, start = false) {")[1].split("\n  }\n")[0]
    assert "if (start && !meetingRecorder) toggleMeetingRecording();" in body


def test_wave_key_step_is_a_tenth_of_a_short_clip():
    wave = REC.split("function recordingWave(rec, audio, time) {")[1].split("\n  }\n")[0]
    assert "Math.max(1, Math.min(5, Math.round((total() || 10) / 10)))" in wave
    assert "ArrowRight: jump" in wave and "ArrowRight: 5" not in wave


def test_recovered_take_gets_peaks_from_its_audio():
    wave = REC.split("function recordingWave(rec, audio, time) {")[1].split("\n  }\n")[0]
    assert "if (!rec.peaks.length && audio.src) recordingMeasurePeaks(audio.src)" in wave
    assert "async function recordingMeasurePeaks(src) {" in REC
