"""A deterministic stand-in for a meaning model, for L-chat-719 (not a real one).

Words that mean the same thing share an axis ("gym" and "squats" are one
concept with no shared word), so a note can match a question by meaning alone.
Numbers measured with it say how the composer uses a meaning match, never how
good a real embedder is: there is no model in CI."""

from __future__ import annotations

import re

import numpy as np

from tests.fakes import FakeEmbeddingService

CONCEPTS: list[tuple[str, ...]] = [
    ("fitness", "gym", "workout", "lifting", "squats", "treadmill", "exercise", "deadlift", "reps", "cardio"),
    ("car", "vehicle", "sedan", "tyres", "tyre", "mechanic", "engine", "garage", "mot"),
    ("holiday", "trip", "flight", "flights", "hotel", "passport", "lisbon", "luggage", "vacation"),
    ("money", "savings", "deposit", "budget", "salary", "aside", "mortgage", "pounds"),
    ("dog", "vet", "puppy", "booster", "buster", "walkies", "kennel"),
    ("cook", "recipe", "recipes", "stew", "dinner", "garlic", "cumin", "lentil", "kitchen"),
    ("heating", "boiler", "plumber", "radiator", "pressure", "thermostat"),
    ("exam", "lecture", "chemistry", "revision", "semester", "paper", "syllabus"),
    ("music", "playlist", "songs", "album", "guitar"),
    ("film", "movie", "show", "season", "cinema"),
    ("books", "paperbacks", "shelf", "novel", "library"),
    ("history", "voyages", "essay", "captain", "explorer"),
]
_AXIS = {word: i for i, group in enumerate(CONCEPTS) for word in group}
DIM = len(CONCEPTS) + 1
NOISE = 0.3
_PLAIN = {"what", "when", "where", "which", "about", "with", "this", "that", "have", "from", "does", "need", "should", "going", "doing", "there", "their", "tonight"}


def vector(text: str) -> np.ndarray:
    out = np.zeros(DIM, dtype="float32")
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        axis = _AXIS.get(word)
        if axis is not None:
            out[axis] += 1.0
        elif len(word) > 3 and word not in _PLAIN:
            out[-1] += NOISE  # a word of no concept thins the ones that are
    if not out.any():
        out[-1] = 1.0
    return out / float(np.linalg.norm(out))


def cosine(a: str, b: str) -> float:
    return float(vector(a) @ vector(b))


class ProxyEmbeddingService(FakeEmbeddingService):
    """The suite's fake embedder with the concept vectors above."""

    def backend_id(self) -> str:
        return "fake:concepts-v1"

    def embed_text(self, text: str) -> np.ndarray | None:
        return vector(text) if self.available else None
