"""Build src/tessellate/data/likeness.bin: which English words are used alike, for `ai/composer_words_alike.py` (L-chat-8402).

    python scripts/build_likeness.py <folder>

`folder` holds `model.safetensors` and `vocab.txt` of potion-base-2M (MIT, https://huggingface.co/minishlab/potion-base-2M).
Only its table of words is taken: 64 numbers a word, a byte each. No model is shipped or run.

Layout: b"ALIKE1", the length of the words in four bytes, the words (zlib, one a line), then the rows of the table.
"""

from __future__ import annotations

import json
import re
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

TARGET = Path(__file__).resolve().parents[1] / "src" / "tessellate" / "data" / "likeness.bin"


def main(folder: Path) -> None:
    held = (folder / "model.safetensors").read_bytes()
    size = struct.unpack("<Q", held[:8])[0]
    about = json.loads(held[8 : 8 + size])["embeddings"]
    start, end = about["data_offsets"]
    rows = np.frombuffer(held[8 + size + start : 8 + size + end], dtype=np.float32).reshape(about["shape"])
    words = (folder / "vocab.txt").read_text(encoding="utf-8").splitlines()
    kept = [i for i, word in enumerate(words) if re.fullmatch(r"(?:##)?[a-z]+", word)]
    small = np.clip(np.round(rows[kept] / np.quantile(np.abs(rows[kept]), 0.9995) * 127), -127, 127).astype(np.int8)
    said = zlib.compress("\n".join(words[i] for i in kept).encode(), 9)
    TARGET.write_bytes(b"ALIKE1" + struct.pack(">I", len(said)) + said + small.tobytes())
    print(len(kept), "words", TARGET.stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
