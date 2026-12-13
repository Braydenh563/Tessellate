"""L-general-74: a sealed recording is trimmed from a seekable plain view of it,
frame by frame, with no plaintext temp copy (and so nothing left behind by a kill)."""

from __future__ import annotations

import array
import io
import math
import os
import wave

import pytest

from tessellate.core import deps, recording_trim, sealed_files

KEY = bytes(range(32))
RATE = 8000


@pytest.fixture()
def keyed(app_state, monkeypatch):
    monkeypatch.setattr(sealed_files, "_key", lambda: KEY)
    return deps.get_config().data_dir


def _wav(seconds: float) -> bytes:
    samples = array.array("h", (int(12000 * math.sin(i / 20)) for i in range(int(RATE * seconds))))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(samples.tobytes())
    return buf.getvalue()


def test_opened_reads_and_seeks_a_sealed_file_across_frames(keyed, monkeypatch):
    monkeypatch.setattr(sealed_files, "FRAME", 1000)
    data = os.urandom(3500)
    path = keyed / "a.bin"
    sealed_files.append(path, data, sealed=True)
    with sealed_files.opened(path) as fh:
        assert fh.read(10) == data[:10]
        fh.seek(990)
        assert fh.read(30) == data[990:1020]
        fh.seek(-100, os.SEEK_END)
        assert fh.read() == data[-100:]
        assert fh.tell() == len(data)
        fh.seek(0)
        assert fh.read() == data


def test_opened_gives_a_plain_file_as_it_is(keyed):
    path = keyed / "p.bin"
    path.write_bytes(b"plain bytes")
    with sealed_files.opened(path) as fh:
        assert fh.read() == b"plain bytes"


def test_a_sealed_trim_makes_no_temp_copy(keyed, monkeypatch):
    path = keyed / "t.wav"
    sealed_files.append(path, _wav(4), sealed=True)
    made: list[str] = []
    real = sealed_files.tempfile.mkdtemp
    monkeypatch.setattr(sealed_files.tempfile, "mkdtemp", lambda *a, **k: made.append("x") or real(*a, **k))
    with sealed_files.opened(path) as fh:
        out = recording_trim.cut(fh, 1000, 3000)
    assert not made
    with wave.open(io.BytesIO(out)) as w:
        assert abs(w.getnframes() - 2 * RATE) <= 160


def test_cut_without_pyav_cuts_a_wav_read_from_a_stream(monkeypatch):
    monkeypatch.setattr(recording_trim, "available", lambda: False)
    out = recording_trim.cut(io.BytesIO(_wav(4)), 500, 1500)
    with wave.open(io.BytesIO(out)) as w:
        assert w.getnframes() == RATE


def test_cut_without_pyav_refuses_a_stream_that_is_not_a_wav(monkeypatch):
    monkeypatch.setattr(recording_trim, "available", lambda: False)
    with pytest.raises(recording_trim.TrimError):
        recording_trim.cut(io.BytesIO(b"OggS" + bytes(100)), 0, 1000)
