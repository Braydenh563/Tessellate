"""How well the local readers read: made pictures with known words, scored by character error.

    PYTHONPATH=src python scripts/ocr_bench.py [--out DIR] [--hand FONT.ttf ...]

Twelve pictures of six kinds (print, a photographed page, a receipt, a screenshot, handwriting, a
turned page) are drawn from the sentences below, with a fixed seed, then read by each engine this
computer has, through `core/ocr.extract_text`: the same path the app uses. The score is the edit
distance over the length of the true text, with runs of white space read as one space. Nothing is
fetched. Handwriting needs a handwriting font (`--hand`), else those rows are left out.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

PAGE = [
    "The quarterly review of the garden project",
    "Rainfall in March was 42 mm, a little under the average of 51 mm for the last ten years.",
    "The new beds along the south wall drained well, and the seedlings planted on 14 April were all",
    "alive two weeks later. We lost three of the older apple trees to canker; the cost of replacing",
    "them is about £185.50, which the committee agreed to at its meeting.",
    "Volunteers gave 126 hours between them. Thanks are due to everyone who carried compost up the",
    "hill, and to the school for the loan of its barrows. The gate will be locked from 6:30 pm.",
    "Next steps: order netting, mend the tap by the shed, and ask the council about the hedge.",
]
RECEIPT = [
    "CORNER GROCERY", "18 Mill Lane", "Tel 01632 960 145", "",
    "Milk 2L              1.65", "Brown bread          1.20", "Free range eggs x12  3.10",
    "Cheddar 400g         4.25", "Bananas 0.84kg       0.92", "",
    "TOTAL               11.12", "CARD                11.12", "", "22/03/2026 17:48  Till 3", "Thank you",
]
SCREEN = [
    "Settings", "General    Appearance    Notifications    Storage",
    "Check for updates when the app starts", "Keep backups for 30 days",
    "Your files are stored on this computer only.", "Last backup: yesterday at 21:07 (148 MB)", "Save changes    Cancel",
]
HAND = [
    "Ring the plumber before Friday", "buy oat milk, rice and lemons", "Sam's train gets in at 10:42",
    "ideas for the talk: maps, tides,", "how people find their way home",
]
LATIN = [
    "Die Brücke über den Fluß wurde 1987 gebaut.", "L'été dernier, nous avons mangé des crêpes à la plage.",
    "El niño pidió más piñones después de la cena.", "Łódź leży w środkowej części Polski.",
]


def _font(names: list[str], size: int):  # noqa: ANN202
    from PIL import ImageFont

    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise SystemExit(f"none of these fonts is here: {', '.join(names)}")


def draw(lines: list[str], font, *, ink=20, paper=250, margin=60, leading=1.5):  # noqa: ANN001, ANN201
    from PIL import Image, ImageDraw

    step = round(font.size * leading)
    width = round(max(font.getlength(line) for line in lines)) + 2 * margin
    image = Image.new("L", (width, step * len(lines) + 2 * margin), paper)
    pen = ImageDraw.Draw(image)
    for row, line in enumerate(lines):
        pen.text((margin, margin + row * step), line, fill=ink, font=font)
    return image


def photographed(image, seed: int, tilt: float = 0.05):  # noqa: ANN001, ANN201
    """A phone picture of a page: seen at an angle, lit from one side, soft, noisy, JPEG."""
    import numpy
    from PIL import Image, ImageFilter

    rng = numpy.random.default_rng(seed)
    w, h = image.size
    pad = round(0.08 * w)
    desk = Image.new("L", (w + 2 * pad, h + 2 * pad), 95)
    desk.paste(image, (pad, pad))
    w, h = desk.size
    quad = (w * tilt, h * tilt * 0.6, -w * tilt * 0.4, h * (1 + tilt * 0.3), w * (1 + tilt * 0.5), h, w * (1 - tilt * 0.6), -h * tilt * 0.4)
    warped = desk.transform((w, h), Image.Transform.QUAD, quad, Image.Resampling.BICUBIC, fillcolor=95)
    light = numpy.linspace(1.02, 0.55, w)[None, :] * numpy.linspace(1.0, 0.82, h)[:, None]
    grey = numpy.asarray(warped.filter(ImageFilter.GaussianBlur(0.9)), dtype=float) * light + rng.normal(0, 7, (h, w))
    return Image.fromarray(numpy.clip(grey, 0, 255).astype("uint8"))


def faded(image, seed: int):  # noqa: ANN001, ANN201
    """Thermal paper: grey ink with gaps, a slight turn."""
    import numpy
    from PIL import Image, ImageFilter

    rng = numpy.random.default_rng(seed)
    grey = numpy.asarray(image.filter(ImageFilter.GaussianBlur(0.6)), dtype=float)
    grey = 255 - (255 - grey) * rng.uniform(0.45, 0.85, (grey.shape[0], 1)) + rng.normal(0, 6, grey.shape)
    out = Image.fromarray(numpy.clip(grey, 0, 255).astype("uint8"))
    return out.rotate(1.5, Image.Resampling.BICUBIC, expand=True, fillcolor=240)


def pictures(hand_fonts: list[str]) -> list[tuple[str, object, list[str]]]:
    serif = ["LiberationSerif-Regular.ttf", "DejaVuSerif.ttf"]
    sans = ["LiberationSans-Regular.ttf", "DejaVuSans.ttf"]
    mono = ["LiberationMono-Regular.ttf", "DejaVuSansMono.ttf"]
    page = draw(PAGE, _font(serif, 30))
    ui = _font(sans, 14)
    rows = [
        ("print", page, PAGE),
        ("print, small", draw(PAGE, _font(serif, 15), margin=30), PAGE),
        ("print, accents", draw(LATIN, _font(serif, 30)), LATIN),
        ("photographed page", photographed(page, 1), PAGE),
        ("photographed, steep", photographed(page, 2, 0.11), PAGE),
        ("receipt", faded(draw(RECEIPT, _font(mono, 24), ink=30, margin=40, leading=1.35), 3), RECEIPT),
        ("screenshot", draw(SCREEN, ui, ink=40, paper=255, margin=24, leading=2.1), SCREEN),
        ("screenshot, dark", draw(SCREEN, ui, ink=220, paper=28, margin=24, leading=2.1), SCREEN),
        ("page turned 90", page.rotate(90, expand=True), PAGE),
        ("page upside down", page.rotate(180), PAGE),
        ("page turned 270", page.rotate(270, expand=True), PAGE),
        ("page askew 6", page.rotate(6, 3, expand=True, fillcolor=250), PAGE),
    ]
    for number, name in enumerate(hand_fonts):
        note = draw(HAND, _font([name], 46), ink=45, paper=244, leading=1.35)
        rows.append((f"handwriting, {Path(name).stem}", photographed(note, 10 + number, 0.03), HAND))
    return rows


def plain(text: str) -> str:
    text = text.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "，": ",", "：": ":", "（": "(", "）": ")"}))
    return re.sub(r"\s+", " ", text).strip()


def character_error(read: str, truth: str) -> float:
    read, truth = plain(read), plain(truth)
    row = list(range(len(read) + 1))
    for i, want in enumerate(truth, 1):
        before, row[0] = row[0], i
        for j, got in enumerate(read, 1):
            before, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, before + (want != got))
    return row[-1] / max(1, len(truth))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="keep the pictures and what was read here")
    parser.add_argument("--hand", nargs="*", default=[], help="handwriting font files")
    args = parser.parse_args()

    from tessellate.core import ocr

    readers = {"tesseract": ocr.tesseract_available() and ocr.packages_available(), "rapidocr": ocr.rapidocr_available()}
    names = [name for name, here in readers.items() if here]
    out = args.out or Path(tempfile.mkdtemp(prefix="ocr-bench-"))
    out.mkdir(parents=True, exist_ok=True)
    totals: dict[str, list[float]] = {name: [] for name in names}
    spent: dict[str, float] = dict.fromkeys(names, 0.0)
    print("| Picture | " + " | ".join(names) + " |\n| --- |" + " ---: |" * len(names))
    for label, image, truth in pictures(args.hand):
        path = out / (re.sub(r"\W+", "-", label) + ".png")
        image.save(path)
        cells, kept = [], {}
        for name in names:
            started = time.perf_counter()
            read = ocr.extract_text(path, name)
            spent[name] += time.perf_counter() - started
            totals[name].append(character_error(read, "\n".join(truth)))
            cells.append(f"{100 * totals[name][-1]:.1f}%")
            kept[name] = read
        path.with_suffix(".json").write_text(json.dumps(kept, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"| {label} | " + " | ".join(cells) + " |")
    print("| mean | " + " | ".join(f"{100 * sum(v) / len(v):.1f}%" for v in totals.values()) + " |")
    print("| seconds a picture | " + " | ".join(f"{spent[n] / len(totals[n]):.2f}" for n in names) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
