"""RapidOCR, the reader of pictures that needs nothing else installed.

PaddleOCR's models on ONNX Runtime. The Windows app carries the engine and the two small models
(`core/bundled.py`); a source install gets the package from Packages, with its own models inside.
Another language is a pack the person asks for (`core/ocr_packs.py`).

**Nothing is fetched while reading.** The package downloads a model whose path it was not given, so
every path is always given, and a missing file is an error here rather than a download there.

The picture is given as it is: enlarging small text and turning a dark ground light, which the older
models wanted (L703), only added errors to these (7 to 18 px letters, light and dark: 0.9 against 0 to
12% more).

What this adds around the package, each measured with `scripts/ocr_bench.py`:

- a page lying on its side or upside down is found from the shape of its lines and how sure the
  reader is, read the right way up, and its boxes put back on the picture as it came;
- the lines in reading order: a row of a receipt is one line, two columns are read one after the
  other;
- a page the reader is unsure of is tried with the language packs that are here, the surest wins.
"""

from __future__ import annotations

import functools
import importlib
import importlib.util
import logging
import re
import tempfile
import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from tessellate.core import bundled, extra_downloads, ocr_packs

logger = logging.getLogger("tessellate.ocr")

#: Two package names have shipped the same `RapidOCR` class: `rapidocr` (2.x and later, the one the
#: extra installs) and `rapidocr_onnxruntime` (1.x, still read where somebody has it).
MODULES = ("rapidocr", "rapidocr_onnxruntime")

#: The detector's settings from its own `inference.yml`; the package's defaults are for an older one
#: and lost faint lines (mean error over the upright pictures 1.23% against 1.03%).
_DETECTOR = {"Det.thresh": 0.2, "Det.box_thresh": 0.4, "Det.unclip_ratio": 1.4, "Det.max_candidates": 3000}
#: The models inside the `rapidocr` package, for an install that did not come with the app.
_PACKAGE_MODELS = ("PP-OCRv6_det_small.onnx", "PP-OCRv6_rec_small.onnx")

#: A line the reader is less sure of than this is noise (the package's own default). It is kept until
#: the page has been judged: a page in a script the model cannot read is one where every line is this bad.
MIN_SCORE = 0.5
#: The right way up reads at 0.96 to 0.99 and the wrong way at 0.50 to 0.75.
_UPSIDE_DOWN_BELOW = 0.8
#: A model reads a script it does not know at 0.88 or less (one pack, Japanese, reads Russian at 0.93 and
#: Korean at 0.94) and its own at 0.96 or more: a read this sure ends the looking.
_SURE = 0.95
_CLEARLY_BETTER = 0.03
#: How long one page may be looked at again (turned, other languages): no further try begins after it. Well
#: inside the reading process's limit (`ocr.OCR_TIMEOUT_SECONDS`), past which the whole read is lost.
_LOOK_SECONDS = 60.0
_clock = time.monotonic

#: A line taller than this multiple of the page's median is read as a heading: a hint for the region
#: list only, nothing downstream depends on it.
REGION_HEADING_RATIO = 1.45


@dataclass(frozen=True)
class Piece:
    """One run of text the detector boxed, in the pixels of the page the right way up."""

    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    score: float

    @property
    def height(self) -> float:
        return self.y1 - self.y0


@dataclass(frozen=True)
class Page:
    """What was read: rows of pieces in reading order, and how to put a box back on the picture."""

    width: float
    height: float
    rows: tuple[tuple[Piece, ...], ...]
    #: Quarter turns anticlockwise that put the picture the right way up.
    turn: int = 0
    right_to_left: bool = False

    def on_picture(self, x0: float, y0: float, x1: float, y1: float) -> tuple[float, float, float, float]:
        if self.turn == 1:
            return self.width - y1, x0, self.width - y0, x1
        if self.turn == 2:
            return self.width - x1, self.height - y1, self.width - x0, self.height - y0
        if self.turn == 3:
            return y0, self.height - x1, y1, self.height - x0
        return x0, y0, x1, y1


class LoadFailed(RuntimeError):
    """The models, or what runs them, would not load: every read would fail the same way."""


#: Set by the app's own process when a read came back `LoadFailed` (reads run in a child process,
#: whose own memory the app never sees). A look at the files cannot tell: a damaged model can be
#: the right size.
_load_failed = False


def load_failed() -> None:
    global _load_failed
    _load_failed = True


def forget_load_failure() -> None:
    """After an install: the files may be whole now, so the next read tries again."""
    global _load_failed
    _load_failed = False
    reader.cache_clear()


def available() -> bool:
    """Whether RapidOCR can read here (a look, not an import): installed, not turned off in Packages,
    with the models it came with and what runs them (RapidOCR 3 does not bring ONNX Runtime itself),
    and not already found unable to load them."""
    if _load_failed or bundled.switched_off("rapidocr") or bundled.damaged("rapidocr"):
        return False
    return any(_here(name) for name in MODULES) and _here("onnxruntime")


def _here(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def missing() -> tuple[str, str, str]:
    """Why `available` says no: the reason, what to do about it, and that as one word."""
    if bundled.switched_off("rapidocr"):
        return "RapidOCR is turned off.", "Turn it on in Settings, Packages", "turn_on"
    if bundled.damaged("rapidocr") or (_load_failed and bundled.extra_bundled("rapidocr")):
        return "The RapidOCR files that came with the app are missing or damaged.", "Install Tessellate again", "repair"
    if _load_failed:
        return "RapidOCR's files are missing or damaged.", "Reinstall it in Settings, Packages", "repair"
    return "RapidOCR isn't installed.", "Install it in Settings, Packages", "install"


def packs_here() -> list[ocr_packs.Pack]:
    """The language packs on disk, in the table's order; none under the 1.x package, which cannot use them."""
    if not _here(MODULES[0]) and _here(MODULES[1]):
        return []
    return [pack for pack in ocr_packs.PACKS if extra_downloads.is_installed(pack)]


def _characters(source: Path) -> Path:
    """The model's character list as the plain file the package reads, one a line."""
    import yaml  # noqa: PLC0415  # the package's own dependency, imported where it is used

    listed = yaml.safe_load(source.read_text(encoding="utf-8"))["PostProcess"]["character_dict"]
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False, newline="\n") as handle:
        handle.write("\n".join(str(item) for item in listed))
    return Path(handle.name)


def _paths(module, pack: ocr_packs.Pack | None) -> tuple[Path, Path, Path | None]:  # noqa: ANN001
    """(line finder, text reader, character list or None when it is inside the reader)."""
    found, read = bundled.folder(bundled.OCR_LINES_MODEL), bundled.folder(bundled.OCR_TEXT_MODEL)
    own = Path(getattr(module, "__file__", None) or "").parent / "models"
    lines = found / "lines.onnx" if found else own / _PACKAGE_MODELS[0]
    if pack is not None:
        home = extra_downloads.folder(pack)
        text, characters = home / ocr_packs.MODEL_FILE, home / ocr_packs.CHARACTERS_FILE
    elif found and read:
        text, characters = read / ocr_packs.MODEL_FILE, read / ocr_packs.CHARACTERS_FILE
    else:
        lines, text, characters = own / _PACKAGE_MODELS[0], own / _PACKAGE_MODELS[1], None
    for path in (lines, text, characters):
        if path is not None and not path.is_file():
            raise FileNotFoundError(f"{path.name} is missing, and a read never downloads it")
    return lines, text, characters


@functools.lru_cache(maxsize=4)
def reader(pack_key: str = ""):  # noqa: ANN201
    """One RapidOCR a process and language: loading the models takes about a second, which a reader
    built for each page would pay every time."""
    for name in MODULES:
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue
        if name != "rapidocr":
            return module.RapidOCR()
        lines, text, characters = _paths(module, ocr_packs.BY_KEY.get(pack_key))
        params = {
            "Global.log_level": "error", "Global.use_cls": False, "Global.text_score": 0.0,
            "Det.model_path": str(lines), "Rec.model_path": str(text), **_DETECTOR,
        }
        if characters is None:
            return module.RapidOCR(params=params)
        listed = _characters(characters)
        try:
            made = module.RapidOCR(params={**params, "Rec.rec_keys_path": str(listed)})
            _load_text_model(made)
        finally:
            listed.unlink(missing_ok=True)
        return made
    raise ImportError("no RapidOCR package is installed")


def _load_text_model(made) -> None:  # noqa: ANN001
    """The package opens the character list at the first read; this is that read, on blank paper, so
    the temporary file can go. It keeps what a call set for the next one, so the second call turns the
    line finder back on."""
    import numpy  # noqa: PLC0415  # the package's own dependency

    blank = numpy.full((48, 96, 3), 255, dtype="uint8")
    made(blank, use_det=False)
    made(blank, use_det=True)


def _rows_of(out) -> list[tuple[object, str, float]]:  # noqa: ANN001
    """`(box, text, score)` from either result shape: 1.x returns `(list, times)`, later ones an object."""
    if isinstance(out, tuple):
        out = out[0]
    if out is None:
        return []
    if not hasattr(out, "txts"):
        return [(row[0], row[1], row[2]) for row in out if len(row) >= 3]
    boxes, texts, scores = out.boxes, list(out.txts or []), out.scores
    return list(zip([] if boxes is None else boxes, texts, [1.0] * len(texts) if scores is None else scores))


def pieces(out) -> list[Piece]:  # noqa: ANN001
    """One call's result. A line boxed and not read stays, at
    score 0: it is evidence that the model does not know the script."""
    found = []
    for box, text, score in _rows_of(out):
        try:
            xs, ys = [float(x) for x, _ in box], [float(y) for _, y in box]
        except (TypeError, ValueError):
            continue
        text = str(text).strip()
        found.append(Piece(min(xs), min(ys), max(xs), max(ys), text, float(score) if text else 0.0))
    return found


def sureness(found: list[Piece]) -> float:
    """How sure the reader is of a page, 0 to 1: each line counts for its length."""
    lengths = [max(p.x1 - p.x0, p.height) / max(1.0, min(p.x1 - p.x0, p.height)) for p in found]
    return sum(p.score * n for p, n in zip(found, lengths)) / sum(lengths) if found else 0.0


def _on_its_side(found: list[Piece]) -> bool:
    long = [piece for piece in found if max(piece.x1 - piece.x0, piece.height) > 2 * min(piece.x1 - piece.x0, piece.height)]
    return len(long) >= 1 and sum(piece.height > piece.x1 - piece.x0 for piece in long) > 0.6 * len(long)


class _Turner:
    """Reads one picture at any quarter turn, decoding it once and only when a turn is wanted."""

    def __init__(self, path: Path) -> None:
        self.path = path

    @functools.cached_property
    def array(self):  # noqa: ANN202
        """The picture as a person sees it (a phone's sideways flag applied), blue first as the package expects."""
        import numpy  # noqa: PLC0415  # the package's own dependencies
        from PIL import Image, ImageOps  # noqa: PLC0415

        with Image.open(self.path) as image:
            seen = ImageOps.exif_transpose(image).convert("RGBA")
            return numpy.asarray(Image.alpha_composite(Image.new("RGBA", seen.size, "white"), seen))[:, :, 2::-1]

    def read(self, read, turn: int) -> list[Piece]:  # noqa: ANN001
        import numpy  # noqa: PLC0415

        return pieces(read(str(self.path) if not turn else numpy.ascontiguousarray(numpy.rot90(self.array, turn))))


def _attempts(found: list[Piece]) -> tuple[tuple[int, ...], bool]:
    """`(quarter turns worth trying, whether the way it came can still win)` from what the first read says
    of the page."""
    if _on_its_side(found):
        return (1, 3), False
    return ((0, 2), True) if sureness(found) < _UPSIDE_DOWN_BELOW else ((0,), True)


def _tries(turns: tuple[int, ...]) -> Iterator[tuple[ocr_packs.Pack | None, int]]:
    """What to read again, likeliest first: the usual model turned, then every pack one way up before
    any the other."""
    yield from ((None, turn) for turn in turns if turn)  # turn 0 is the read there already is
    packs = packs_here()
    yield from ((pack, turn) for turn in turns for pack in packs)


def _best_read(picture: _Turner, usual, found: list[Piece]) -> tuple[int, ocr_packs.Pack | None, list[Piece]]:  # noqa: ANN001
    """`(turn, language pack, lines)` of the surest read. The page is turned, and the packs that are here
    tried, only when the first read says something is wrong: a page upside down and one in a script the
    model does not know look the same to it, so the turns and the packs are weighed together."""
    if not found:
        return 0, None, found
    turns, upright = _attempts(found)
    best = (0, None, found)
    #: Something else has to be clearly surer than the page as it came.
    beat = sureness(found) + _CLEARLY_BETTER if upright else -1.0
    until, damaged = _clock() + _LOOK_SECONDS, set()
    for pack, turn in _tries(turns):
        if beat >= _SURE or _clock() >= until:
            break
        if pack in damaged:
            continue
        try:
            tried = picture.read(reader(pack.key) if pack else usual, turn)
        except Exception:  # noqa: BLE001  # a damaged pack costs its language, never the read
            logger.warning("reading %s again failed", picture.path.name, exc_info=True)
            damaged.add(pack)
            continue
        sure = -1.0 if not tried or _on_its_side(tried) else sureness(tried)
        if sure > beat:
            best, beat = (turn, pack, tried), sure
    return best


#: What stays in its own order inside a line written back to front: numbers, times, Latin words.
_LEFT_TO_RIGHT = re.compile(r"[A-Za-z0-9]+(?:[.,:/%+-]+[A-Za-z0-9]+)*%?|.", re.DOTALL)
_MIRRORED = str.maketrans("()[]{}<>«»", ")(][}{><»«")


def forwards(text: str) -> str:
    """A line the right-to-left model wrote back to front, in the order it is said."""
    return "".join(reversed([part.translate(_MIRRORED) if len(part) == 1 else part for part in _LEFT_TO_RIGHT.findall(text)]))


def read_page(path: Path) -> Page | None:
    """Everything on one picture, or None when RapidOCR cannot open or read it. `LoadFailed` when
    it cannot start at all, which is not this picture's fault."""
    picture = _Turner(path)
    try:
        usual = reader()
    except MemoryError:
        raise
    except Exception as exc:
        logger.warning("RapidOCR could not load", exc_info=True)
        raise LoadFailed(str(exc)) from None
    try:
        found = picture.read(usual, 0)
    except Exception:
        logger.warning("RapidOCR failed for %s", path.name, exc_info=True)
        return None
    turn, pack, found = _best_read(picture, usual, found)
    kept = [piece for piece in found if piece.text and piece.score >= MIN_SCORE]
    backwards = pack is not None and pack.right_to_left
    if backwards:
        kept = [replace(piece, text=forwards(piece.text)) for piece in kept]
    width, height = _size(path, found)
    return Page(width, height, tuple(in_reading_order(kept, backwards)), turn, backwards)


def _size(path: Path, found: list[Piece]) -> tuple[float, float]:
    """The picture's pixel size as it is seen, or the furthest corner a line reached."""
    try:
        from PIL import Image, ImageOps  # noqa: PLC0415

        with Image.open(path) as image:
            width, height = ImageOps.exif_transpose(image).size
            return float(width), float(height)
    except Exception:  # noqa: BLE001  # Pillow missing or the file unreadable: the boxes still say something
        logger.debug("no picture size for %s", path.name, exc_info=True)
        return max((p.x1 for p in found), default=0.0), max((p.y1 for p in found), default=0.0)


# --- reading order ------------------------------------------------------------


def _in_rows(found: list[Piece]) -> list[list[Piece]]:
    """Pieces that sit beside each other, top row first: the middle of each falls inside the row's."""
    rows: list[list[Piece]] = []
    for piece in sorted(found, key=lambda p: (p.y0 + p.y1) / 2):
        middle = (piece.y0 + piece.y1) / 2
        last = rows[-1] if rows else None
        if last and abs(middle - sum((p.y0 + p.y1) / 2 for p in last) / len(last)) < 0.5 * min(piece.height, last[0].height):
            last.append(piece)
        else:
            rows.append([piece])
    return [sorted(row, key=lambda p: p.x0) for row in rows]


#: Two columns of prose, not a receipt's names and prices: this many rows, each side this many letters long.
_COLUMN_ROWS, _COLUMN_LETTERS = 3, 12


def _gutter(row: list[Piece], left: float, right: float) -> tuple[float, float] | None:
    """The part of `left`..`right` this row leaves empty with text on both sides or one, or None."""
    for piece in row:
        if piece.x0 <= left and piece.x1 >= right:
            return None
        if piece.x1 > left and piece.x0 < right:
            if (piece.x0 + piece.x1) / 2 < (left + right) / 2:
                left = piece.x1
            else:
                right = piece.x0
    return (left, right) if right - left > 0.5 * min(p.height for p in row) else None


def _columns(rows: list[list[Piece]]) -> tuple[int, float] | None:
    """How many of the rows from the first one share an empty strip between two columns, and where it is."""
    #: Two rows, since the lines of two columns need not sit level.
    first = sorted(rows[0] + (rows[1] if len(rows) > 1 else []), key=lambda p: p.x0)
    for a, b in zip(first, first[1:]):
        if b.x0 - a.x1 < a.height:
            continue
        strip, count = (a.x1, b.x0), 0
        for row in rows:
            narrower = _gutter(row, *strip)
            if narrower is None:
                break
            strip, count = narrower, count + 1
        middle = sum(strip) / 2
        sides = [[len(p.text) for row in rows[:count] for p in row if (p.x0 < middle) == left] for left in (True, False)]
        if all(len(side) >= _COLUMN_ROWS and sorted(side)[len(side) // 2] >= _COLUMN_LETTERS for side in sides):
            return count, middle
    return None


def in_reading_order(found: list[Piece], right_to_left: bool = False) -> list[tuple[Piece, ...]]:
    """The page's lines as a person reads them. Pieces on one row are one line (a receipt's item and
    its price, a sentence the detector cut in two) unless the rows are two columns of prose, which are
    read one after the other."""
    rows, out = _in_rows(found), []
    while rows:
        split = _columns(rows)
        if split is None:
            out.append(tuple(reversed(rows[0]) if right_to_left else rows[0]))
            rows = rows[1:]
            continue
        count, middle = split
        block = [piece for row in rows[:count] for piece in row]
        sides = [[p for p in block if p.x0 < middle], [p for p in block if p.x0 >= middle]]
        for side in reversed(sides) if right_to_left else sides:
            out += in_reading_order(side, right_to_left)
        rows = rows[count:]
    return out


# --- what the app asks for ----------------------------------------------------


def line_text(row: tuple[Piece, ...]) -> str:
    return " ".join(piece.text for piece in row)


def text(path: Path) -> str | None:
    """The page's words: "" for a picture with none, None when it could not be read."""
    page = read_page(path)
    return None if page is None else "\n".join(line_text(row) for row in page.rows).strip()


def word_box(
    text: str, left: float, top: float, w: float, h: float, width: float, height: float, confidence: float | None = None
) -> dict:
    """One word where it sits, as fractions of the picture: what the workspace's Live Text layer
    positions over the page (WORLD_CLASS_PLAN 28.4 row 7), so a drag across the picture selects the
    words themselves. `confidence` is the reader's own (a line's, from RapidOCR)."""
    return {
        "text": text,
        "x": round(left / width, 5),
        "y": round(top / height, 5),
        "w": round(w / width, 5),
        "h": round(h / height, 5),
        "confidence": None if confidence is None else round(confidence, 1),
    }


def words(page: Page, piece: Piece) -> list[dict]:
    """RapidOCR boxes lines, not words: each word gets the slice of its line its characters take, which
    is close for the proportional text of a page and keeps a selection in reading order."""
    said = piece.text.split()
    letters = sum(map(len, said)) + len(said) - 1
    if not said:
        return []
    out, at, per = [], 0.0, (piece.x1 - piece.x0) / letters
    for word in said:
        start, end = piece.x0 + at, piece.x0 + at + per * len(word)
        if page.right_to_left:
            start, end = piece.x1 - at - per * len(word), piece.x1 - at
        x0, y0, x1, y1 = page.on_picture(start, piece.y0, end, piece.y1)
        out.append(word_box(word, x0, y0, x1 - x0, y1 - y0, page.width, page.height, 100 * piece.score))
        at += per * (len(word) + 1)
    return out


def _paragraphs(page: Page) -> list[list[Piece]]:
    """Lines joined while each starts within about half a line of the last one's foot and overlaps it
    sideways: a paragraph is one region, and a new column or a gap starts another. Each entry is a line
    as one piece."""
    blocks: list[list[Piece]] = []
    for row in page.rows:
        line = Piece(*_around(row), line_text(row), sum(p.score for p in row) / len(row))
        if blocks and _goes_on(blocks[-1], line):
            blocks[-1].append(line)
        else:
            blocks.append([line])
    return blocks


def _around(found: Sequence[Piece]) -> tuple[float, float, float, float]:
    """The box round every piece."""
    return min(p.x0 for p in found), min(p.y0 for p in found), max(p.x1 for p in found), max(p.y1 for p in found)


def _goes_on(block: list[Piece], line: Piece) -> bool:
    """Whether `line` is the paragraph's next: close under its last, much the same size, and over or under it."""
    last = block[-1]
    small, tall = sorted((line.height, last.height))
    left, _top, right, _foot = _around(block)
    close = -0.5 * tall <= line.y0 - last.y1 <= 0.6 * tall
    return close and tall < REGION_HEADING_RATIO * small and line.x0 < right and line.x1 > left


def _middle(values: list[float]) -> float:
    return sorted(values)[len(values) // 2] if values else 0.0


def _region(page: Page, block: list[Piece], usual: float) -> dict:
    x0, y0, x1, y1 = page.on_picture(*_around(block))
    box = word_box("", x0, y0, x1 - x0, y1 - y0, page.width, page.height)
    large = usual and _middle([p.height for p in block]) >= usual * REGION_HEADING_RATIO
    return {
        "kind": "heading" if large else "text",
        "text": "\n".join(line.text for line in block),
        "confidence": round(100 * sum(line.score for line in block) / len(block), 1),
        "box": {side: box[side] for side in ("x", "y", "w", "h")},
    }


def regions(path: Path) -> dict | None:
    """`ocr.extract_regions`' shape: one entry a paragraph, with the box it takes on the picture."""
    page = read_page(path)
    if page is None or not page.width or not page.height:
        return None
    usual = _middle([max(p.height for p in row) for row in page.rows])
    out, rows = [], iter(page.rows)
    for block in _paragraphs(page):
        said = [word for _ in block for piece in next(rows) for word in words(page, piece)]
        out.append({"index": len(out), **_region(page, block, usual), "words": said})
    return {
        "width": int(page.width),
        "height": int(page.height),
        "regions": out,
        #: The local reader's stable id, whichever engine read (`ocr.ENGINE_NAMES`).
        "source": "tesseract",
        "engine": "rapidocr",
    }
