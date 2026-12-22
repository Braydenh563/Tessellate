"""What the bundled models answer, written to a file: the "before" half of the quality
tests (`test_bundled_model_evals_2907.py`), measured with the engine pinned before.

Two releases of ONNX Runtime cannot be loaded in one process, and the new one reading
the old files agrees with itself whatever it changed. So the weekly check runs this
with the old engine installed, then installs the new one and compares with the file:

    PYTHONPATH=src python -m tests._bundled_evals --files <folder> --speech <clip.wav> --out before.json
"""

from __future__ import annotations

import argparse
import json
import math
import wave
from importlib import metadata
from pathlib import Path

from tessellate.ai import vad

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


def texts() -> list[str]:
    return [text for pair in NOTES for text in pair]


def embedder(folder: str):  # noqa: ANN201
    import fastembed

    path = Path(folder) / "meaning"
    model = fastembed.TextEmbedding("BAAI/bge-small-en-v1.5", specific_model_path=str(path), local_files_only=True)
    return lambda wanted: [[float(x) for x in vector] for vector in model.embed(list(wanted))]


def samples_of(clip_path: str):  # noqa: ANN201
    import numpy as np

    with wave.open(str(clip_path)) as clip:
        assert (clip.getframerate(), clip.getnchannels(), clip.getsampwidth()) == (vad.RATE, 1, 2)
        return np.frombuffer(clip.readframes(clip.getnframes()), dtype=np.int16).astype(np.float32) / 32768


def heard(folder: str, samples) -> list[bool]:  # noqa: ANN001
    """Which 32 ms windows the model in `folder` calls speech."""
    usual, vad.model_path = vad.model_path, lambda: Path(folder) / "speech" / vad.MODEL_FILE
    try:
        return [probability >= vad.THRESHOLD for probability in vad.probabilities(samples)]
    finally:
        vad.model_path = usual


def engine() -> dict[str, str]:
    return {name: metadata.version(name) for name in ("fastembed", "onnxruntime", "tokenizers")}


def measured(files: str, speech: str | None) -> dict:
    return {
        "engine": engine(),
        "vectors": dict(zip(texts(), embedder(files)(texts()), strict=True)),
        "speech": heard(files, samples_of(speech)) if speech else None,
    }


def write(out: Path, files: str, speech: str | None) -> None:
    out.write_text(json.dumps(measured(files, speech)), encoding="utf-8")


def read(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def cos(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True)) / math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))


def least_alike(new: dict[str, list[float]], before: dict[str, list[float]]) -> float:
    if set(new) != set(before):
        raise ValueError("The two measurements are of different texts; measure both again.")
    return min(cos(new[text], before[text]) for text in new)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Write what the bundled models answer with the engine installed now.")
    parser.add_argument("--files", required=True, help="a folder packaging/fetch_bundled.py filled")
    parser.add_argument("--speech", required=True, help="a 16 kHz mono WAV of someone talking")
    parser.add_argument("--out", required=True, type=Path)
    given = parser.parse_args()
    write(given.out, given.files, given.speech)
    print("Measured with", ", ".join(f"{name} {version}" for name, version in engine().items()))
