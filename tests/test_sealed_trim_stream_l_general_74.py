"""L-general-74: a sealed recording is trimmed from a stream that decrypts one
frame at a time, so no plain copy of the take is written to `data_dir/tmp`
(a kill mid-trim would leave one) and the whole take is never in memory."""

from __future__ import annotations

import io
import os
import tempfile

import pytest

from tessellate.core import deps, recording_trim, sealed_files
from tests.test_recording_trim_server_l632 import RATE, _frames, _tone

KEY = bytes(range(32))


@pytest.fixture()
def keyed(app_state, monkeypatch):
    monkeypatch.setattr(sealed_files, "_key", lambda: KEY)
    return deps.get_config().data_dir


def _no_temp_copy(monkeypatch):
    def refuse(*_a, **_k):
        raise AssertionError("a plain temp copy was made")

    monkeypatch.setattr(tempfile, "mkdtemp", refuse)


def test_reader_reads_seeks_and_spans_frames(keyed, tmp_path):
    data = os.urandom(sealed_files.FRAME * 2 + 777)
    path = tmp_path / "a.bin"
    sealed_files.append(path, data[: sealed_files.FRAME + 5], sealed=True)
    sealed_files.append(path, data[sealed_files.FRAME + 5 :], sealed=True)
    with sealed_files.open_reader(path) as fh:
        assert fh.read(10) == data[:10]
        fh.seek(sealed_files.FRAME - 3)
        assert fh.read(9) == data[sealed_files.FRAME - 3 : sealed_files.FRAME + 6]
        fh.seek(-4, io.SEEK_END)
        assert fh.read() == data[-4:]
        fh.seek(0)
        assert fh.read() == data


def test_reader_on_a_plain_file_is_the_file(tmp_path):
    path = tmp_path / "p.bin"
    path.write_bytes(b"plain bytes")
    with sealed_files.open_reader(path) as fh:
        assert fh.read() == b"plain bytes"


def test_a_sealed_wav_is_cut_without_a_plain_copy(keyed, tmp_path, monkeypatch):
    monkeypatch.setattr(recording_trim, "available", lambda: False)
    path = tmp_path / "s.wav"
    sealed_files.append(path, _tone(4), sealed=True)
    assert sealed_files.is_sealed(path)
    _no_temp_copy(monkeypatch)
    frames, rate = _frames(recording_trim.cut(path, 1000, 3000))
    assert rate == RATE and frames == 2 * RATE


def test_the_route_trims_a_sealed_take_without_a_plain_copy(client, session, keyed, monkeypatch):
    from tessellate.core import recordings
    from tessellate.core.database import Recording
    from tests.test_recording_trim_server_l632 import _saved

    monkeypatch.setattr(recording_trim, "available", lambda: False)
    rid = _saved(client, _tone(4))
    path = recordings.path_of(session.get(Recording, rid))
    assert sealed_files.seal(path)
    _no_temp_copy(monkeypatch)
    made = client.post(f"/recordings/{rid}/trim", json={"start_ms": 1000, "end_ms": 3000})
    assert made.status_code == 201, made.text
    assert abs(made.json()["duration_ms"] - 2000) <= 20


def test_a_cut_back_sealed_take_fails_as_damaged(keyed, tmp_path, monkeypatch):
    monkeypatch.setattr(recording_trim, "available", lambda: False)
    path = tmp_path / "s.wav"
    sealed_files.append(path, _tone(4), sealed=True)
    path.write_bytes(path.read_bytes()[:-40])
    with pytest.raises(sealed_files.SealedError):
        recording_trim.cut(path, 1000, 3000)
