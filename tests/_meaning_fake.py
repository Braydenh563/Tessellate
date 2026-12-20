"""A fake embedder with a few concept axes, for tests that need meaning matches (L-chat-698, 718, 719).

`FakeEmbeddingService` knows three topics and nothing else. This one reads a text as a sum of
per-word weights over named axes, so a test can say "this note is near golf" or "this one is
near uni" and make a meaning match a note shares no word with. No torch, no download.
"""

from __future__ import annotations

import re

import numpy as np

from tests.fakes import FakeEmbeddingService

AXES = ("sport", "study", "tech", "shop")

#: word -> (axis, weight); a word may feed one axis only, which keeps the vectors readable.
WORDS: dict[str, tuple[str, float]] = {
    "golf": ("sport", 1.0), "holes": ("sport", 0.6), "driver": ("sport", 0.5), "putter": ("sport", 0.5),
    "lecture": ("study", 0.8), "lectures": ("study", 0.8), "semester": ("study", 1.0), "uni": ("study", 1.0),
    "university": ("study", 1.0), "classes": ("study", 1.0), "class": ("study", 1.0), "subjects": ("study", 0.8),
    "timetable": ("study", 0.8), "tuesday": ("study", 0.3),
    "registry": ("tech", 1.0), "windows": ("tech", 0.8), "hotkeys": ("tech", 0.8), "snipdeck": ("tech", 1.0),
    "playtest": ("tech", 0.8), "reg": ("tech", 0.8),
    "milk": ("shop", 1.0), "eggs": ("shop", 1.0), "rice": ("shop", 1.0),
}


class MeaningEmbeddings(FakeEmbeddingService):
    """Vectors over `AXES`; `bleed` makes one concept lean on another (a meaning neighbour)."""

    def __init__(self, bleed: dict[str, dict[str, float]] | None = None) -> None:
        super().__init__(available=True)
        self.bleed = bleed or {}

    def backend_id(self) -> str:
        return "fake:meaning-axes-v1"

    def embed_text(self, text: str) -> np.ndarray | None:
        vector = np.zeros(len(AXES) + 1, dtype="float32")
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            if word in WORDS:
                axis, weight = WORDS[word]
                vector[AXES.index(axis)] += weight
                for other, share in self.bleed.get(axis, {}).items():
                    vector[AXES.index(other)] += weight * share
        if not vector.any():
            vector[-1] = 1.0
        return vector / float(np.linalg.norm(vector))
