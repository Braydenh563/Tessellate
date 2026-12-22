"""The bundled models' quality, on the real files (LEDGER 2900): the gate the weekly
check (`.github/workflows/model-pins.yml`) puts a newer version through before it
opens a pull request.

Runs only with `TESSELLATE_EVALS_BUNDLED` naming the new files (a folder
`packaging/fetch_bundled.py` filled) and `TESSELLATE_EVALS_BEFORE` the ones pinned
now; both may be the same folder. `TESSELLATE_EVALS_SPEECH` names a 16 kHz mono WAV
of someone talking. Never in the ordinary suite, the same opt-in seam as the other
real-embedder evals: a test there loads no model.

Measured 2026-12-22 on the pinned files: 20 of 24 questions have their note first and 23
in the first three (the search adds keywords to this), and the model hears 1,414 of the
1,875 windows of the speech project's own test clip as speech.
"""

from __future__ import annotations

import math
import os
import wave
from pathlib import Path

import pytest

from tessellate.ai import vad

NEW, BEFORE = os.environ.get("TESSELLATE_EVALS_BUNDLED"), os.environ.get("TESSELLATE_EVALS_BEFORE")
SPEECH = os.environ.get("TESSELLATE_EVALS_SPEECH")
pytestmark = [
    pytest.mark.evals,
    pytest.mark.skipif(not (NEW and BEFORE), reason="name TESSELLATE_EVALS_BUNDLED and TESSELLATE_EVALS_BEFORE to run"),
]

#: A note, and a question that shares as few of its words as a person's would.
NOTES = [
    ("The boiler pressure keeps dropping to 0.8.", "why is the central heating losing water"),
    ("Take a gel every 40 minutes after the first hour.", "how do I eat during a marathon"),
    ("Lisbon to Porto on the Alfa Pendular takes 2h50.", "how long is the train journey in Portugal"),
    ("Loaf 6: 78% hydration, 20 hour cold proof.", "my best sourdough bread recipe"),
    ("Cut sign-up from nine fields to four.", "make registration simpler for new users"),
    ("Foam roll the IT band after every long run.", "stop my knee hurting when jogging"),
    ("Leaderless replication and read repair.", "databases without a primary server"),
    ("Dentist on Thursday, ask about the crown.", "teeth appointment"),
    ("Mum's birthday: she mentioned a garden bench.", "gift ideas for my mother"),
    ("Renew the passport before June, photos are in the drawer.", "travel documents expiring"),
    ("The landlord agreed to repaint the hallway.", "what did the owner of the flat promise"),
    ("Oat milk, eggs, coriander, two lemons.", "groceries to buy"),
    ("Interview with Dana went well, strong on testing.", "how was the job candidate"),
    ("The cat needs her booster in March.", "pet vaccination"),
    ("Tyres are down to 3 mm, get a quote.", "car maintenance to do"),
    ("Prune the apple tree while it is dormant.", "winter gardening jobs"),
    ("Sam is allergic to penicillin.", "medicines to avoid"),
    ("Switched the energy tariff, saving about 14 a month.", "cutting the electricity bill"),
    ("Practise the chorus slowly, the F chord still buzzes.", "learning guitar"),
    ("The flight lands at 23:40, book a taxi.", "arriving late at the airport"),
    ("Password resets fail when the email has a plus sign.", "bug with logging in"),
    ("Slept badly again, no screens after ten.", "tips for insomnia"),
    ("The novel drags in the middle but the ending lands.", "what did I think of that book"),
    ("Invoice 114 is two weeks overdue.", "clients who have not paid"),
]
#: Under this a person's saved vectors and new ones would no longer be neighbours,
#: and the app would have to index every note again.
SAME_VECTOR = 0.99


def _embedder(folder: str):  # noqa: ANN202
    import fastembed

    path = Path(folder) / "meaning"
    model = fastembed.TextEmbedding("BAAI/bge-small-en-v1.5", specific_model_path=str(path), local_files_only=True)
    return lambda texts: [[float(x) for x in vector] for vector in model.embed(list(texts))]


@pytest.fixture(scope="module")
def vectors():
    texts = [text for pair in NOTES for text in pair]
    return {name: dict(zip(texts, _embedder(folder)(texts), strict=True)) for name, folder in (("new", NEW), ("before", BEFORE))}


def _cos(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True)) / math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))


def _found(vectors: dict[str, list[float]], within: int) -> int:
    """How many questions have their note in the first `within` places."""
    notes = [note for note, _ in NOTES]
    return sum(
        note in sorted(notes, key=lambda other: -_cos(vectors[question], vectors[other]))[:within] for note, question in NOTES
    )


def test_a_question_in_other_words_finds_its_note(vectors):
    for within, least in ((1, 20), (3, 23)):
        new, before = _found(vectors["new"], within), _found(vectors["before"], within)
        print(f"in the first {within}: {new} of {len(NOTES)}, before {before}")
        assert new >= max(before, least)


def test_saved_notes_need_no_new_index(vectors):
    worst = min(_cos(vectors["new"][text], vectors["before"][text]) for text in vectors["new"])
    print(f"least alike: {worst:.4f}")
    assert worst >= SAME_VECTOR


# --- speech detection ---------------------------------------------------------------


def _heard(monkeypatch, folder: str, samples) -> list[bool]:  # noqa: ANN001
    monkeypatch.setattr(vad, "model_path", lambda: Path(folder) / "speech" / vad.MODEL_FILE)
    return [probability >= vad.THRESHOLD for probability in vad.probabilities(samples)]


@pytest.mark.skipif(not SPEECH, reason="name TESSELLATE_EVALS_SPEECH to run")
def test_speech_is_heard_where_it_was_heard_before(monkeypatch):
    import numpy as np

    with wave.open(SPEECH) as clip:
        assert (clip.getframerate(), clip.getnchannels(), clip.getsampwidth()) == (vad.RATE, 1, 2)
        samples = np.frombuffer(clip.readframes(clip.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    new, before = _heard(monkeypatch, NEW, samples), _heard(monkeypatch, BEFORE, samples)
    same = sum(a == b for a, b in zip(new, before, strict=True)) / len(new)
    print(f"speech: {sum(new)} of {len(new)} windows, {same:.1%} as before")
    assert any(new) and not all(new) and same >= 0.95


def test_silence_and_noise_are_not_speech(monkeypatch):
    import numpy as np

    noise = np.random.default_rng(7).normal(0, 0.05, vad.RATE * 4).astype(np.float32)
    assert not any(_heard(monkeypatch, NEW, np.zeros(vad.RATE * 4, dtype=np.float32)))
    assert sum(_heard(monkeypatch, NEW, noise)) <= 2
