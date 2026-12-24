"""Which file names are pictures, and what can be done with each kind, written once.

Three questions that look alike and are not: is this file a picture at all,
will a browser draw it, and can a reader (Tesseract, a vision model) open it.
A reader imports the one it asks; `frontend/js/att-chip.js` holds the first for
the page. `tests/test_one_source.py` fails another list, in Python or JavaScript.
"""

from __future__ import annotations

#: What Tesseract, Pillow and a vision model open directly. Not a PDF: that needs its pages drawn first.
READABLE = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"})
#: What every browser draws in an `<img>`.
DRAWN = READABLE | {".avif", ".ico", ".svg"}
#: What `/media` keeps and serves: a picture, a PDF, or a video a document plays.
MEDIA = DRAWN | {".pdf", ".mp4", ".webm"}
#: Any picture, by its name: with what a scanner (`.tif`), a phone (`.heic`) and some Windows tools (`.jfif`) write.
PICTURES = DRAWN | {".tif", ".tiff", ".heic", ".heif", ".jfif", ".apng"}
#: `PICTURES` as one regular expression alternation, without the dot.
PICTURE_ALT = "|".join(sorted(suffix[1:] for suffix in PICTURES))
