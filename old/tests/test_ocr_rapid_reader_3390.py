"""What `core/ocr_rapid.py` adds around RapidOCR (L-general-3390): nothing fetched while reading, the
page turned the right way up, the lines in reading order, and a language pack used when it reads best.
A fake stands in for the package, which no test environment installs."""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

from tessellate.core import ocr, ocr_packs, ocr_rapid
from tessellate.core.ocr_rapid import Page, Piece


def line(text: str, x: float, y: float, w: float | None = None, h: float = 20, score: float = 0.98) -> Piece:
    return Piece(x, y, x + (w if w is not None else 10 * len(text)), y + h, text, score)


def read(found: list[Piece], **kw) -> list[str]:
    return [ocr_rapid.line_text(row) for row in ocr_rapid.in_reading_order(found, **kw)]


# --- reading order ---


def test_a_receipts_item_and_its_price_are_one_line():
    found = [line("1.65", 300, 41), line("Milk 2L", 10, 40), line("TOTAL", 10, 70), line("1.65", 300, 69)]
    assert read(found) == ["Milk 2L 1.65", "TOTAL 1.65"]


def test_two_columns_are_read_one_after_the_other():
    left = [line(f"left line number {n}", 10, 40 + 30 * n) for n in range(4)]
    right = [line(f"right line number {n}", 400, 44 + 30 * n) for n in range(4)]
    heading = line("A heading over both of the columns on the page", 10, 5, 700)
    assert read([*right, heading, *left]) == [heading.text, *(p.text for p in left), *(p.text for p in right)]


def test_columns_that_do_not_sit_level_are_still_columns():
    left = [line(f"left line number {n}", 10, 40 + 30 * n) for n in range(4)]
    right = [line(f"right line number {n}", 400, 55 + 30 * n) for n in range(4)]
    assert read(left + right) == [p.text for p in (*left, *right)]


def test_a_sentence_the_detector_cut_in_two_is_one_line():
    assert read([line("the cost of the", 10, 10), line("new barrows", 180, 12)]) == ["the cost of the new barrows"]


def test_a_right_to_left_page_reads_from_the_right():
    assert read([line("b", 10, 10), line("a", 200, 10)], right_to_left=True) == ["a b"]


# --- lines written back to front ---


def test_a_line_from_the_right_to_left_model_is_turned_round_and_its_numbers_kept():
    assert ocr_rapid.forwards("18:45 ةعاسلا") == "الساعة 18:45"
    assert ocr_rapid.forwards("(ةعاسلا)") == "(الساعة)"


# --- where things are ---


@pytest.mark.parametrize(("turn", "want"), [
    (0, (10, 20, 60, 30)), (1, (170, 10, 180, 60)), (2, (140, 70, 190, 80)), (3, (20, 40, 30, 90)),
])
def test_a_box_on_the_turned_page_comes_back_to_the_picture(turn, want):
    assert Page(200, 100, (), turn).on_picture(10, 20, 60, 30) == want


def test_the_turn_matches_what_numpy_turns():
    numpy = pytest.importorskip("numpy")
    picture = numpy.zeros((100, 200))
    picture[30:40, 120:150] = 1
    for turn in range(4):
        ys, xs = numpy.nonzero(numpy.rot90(picture, turn))
        box = Page(200, 100, (), turn).on_picture(xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
        assert box == (120, 30, 150, 40), turn


def test_a_lines_words_take_their_part_of_it_and_start_on_the_right_when_it_does():
    piece = line("Read chapter 7", 0, 0, 140, 10)
    got = ocr_rapid.words(Page(200, 100, ()), piece)
    assert [w["text"] for w in got] == ["Read", "chapter", "7"]
    assert got[0]["x"] == 0 and got[-1]["x"] + got[-1]["w"] == pytest.approx(0.7, abs=0.01)
    back = ocr_rapid.words(Page(200, 100, (), right_to_left=True), piece)
    assert back[0]["x"] > back[1]["x"] > back[2]["x"] == 0


# --- turns and packs ---


class _Picture:
    """Answers by `(pack, turn)`; anything not named is noise."""

    path = Path("page.png")

    def __init__(self, answers):
        self.answers, self.asked = answers, []

    def read(self, reader, turn):
        self.asked.append((reader, turn))
        return self.answers.get((reader, turn), [line("noise", 0, 0, score=0.4)])


@pytest.fixture
def packs(monkeypatch):
    here = [ocr_packs.BY_KEY[key] for key in ("cyrillic", "japanese")]
    monkeypatch.setattr(ocr_rapid, "packs_here", lambda: here)
    monkeypatch.setattr(ocr_rapid, "reader", lambda key="": key)
    return here


def best(answers):
    picture = _Picture(answers)
    turn, pack, found = ocr_rapid._best_read(picture, "", answers[("", 0)])
    return turn, pack.key if pack else "", [p.text for p in found], picture.asked


def test_an_upright_page_is_read_once(packs):
    assert best({("", 0): [line("fine", 0, 0)]}) == (0, "", ["fine"], [])


def test_a_page_on_its_side_is_turned(packs):
    side = [line("x", 0, 0, 20, 200, 0.9)]
    assert best({("", 0): side, ("", 3): [line("turned", 0, 0)]})[:3] == (3, "", ["turned"])


def test_a_page_upside_down_is_turned(packs):
    assert best({("", 0): [line("umop", 0, 0, score=0.6)], ("", 2): [line("down", 0, 0)]})[:3] == (2, "", ["down"])


def test_another_script_beats_an_upside_down_guess(packs):
    """A page of Hindi scored 0.3 upright and 0.5 the wrong way up, and was turned over."""
    got = best({
        ("", 0): [line("?", 0, 0, score=0.3)], ("", 2): [line("Ik l", 0, 0, score=0.6)],
        ("cyrillic", 0): [line("Сегодня", 0, 0, score=0.99)],
    })
    assert got[:3] == (0, "cyrillic", ["Сегодня"])


def test_the_surest_pack_wins_not_the_first(packs):
    got = best({
        ("", 0): [line("Ce", 0, 0, score=0.86)], ("cyrillic", 0): [line("half", 0, 0, score=0.93)],
        ("japanese", 0): [line("best", 0, 0, score=0.99)],
    })
    assert got[:3] == (0, "japanese", ["best"])


def test_a_damaged_pack_costs_its_language_and_not_the_read(packs, monkeypatch):
    def broken(key=""):
        raise FileNotFoundError("text.onnx")

    monkeypatch.setattr(ocr_rapid, "reader", broken)
    first = [line("still here", 0, 0, score=0.85)]
    assert ocr_rapid._best_read(_Picture({}), "", first) == (0, None, first)


def test_every_pack_is_tried_the_way_the_page_came_before_any_turned_over(packs):
    """When the time runs out it is the unlikely tries that are left."""
    *_, asked = best({("", 0): [line("?", 0, 0, score=0.3)]})
    assert asked == [("", 2), ("cyrillic", 0), ("japanese", 0), ("cyrillic", 2), ("japanese", 2)]


def test_the_looking_stops_at_its_budget_however_many_packs_are_here(monkeypatch):
    """Nine packs and two ways up were 19 more reads against the reading process's own limit."""
    monkeypatch.setattr(ocr_rapid, "packs_here", lambda: list(ocr_packs.PACKS))
    monkeypatch.setattr(ocr_rapid, "reader", lambda key="": key)
    now = [0.0]
    monkeypatch.setattr(ocr_rapid, "_clock", lambda: now[0])

    class Slow(_Picture):
        def read(self, reader, turn):
            now[0] += 25.0
            return super().read(reader, turn)

    picture = Slow({("cyrillic", 0): [line("kept", 0, 0, score=0.93)]})
    _, pack, _ = ocr_rapid._best_read(picture, "", [line("?", 0, 0, score=0.3)])
    assert len(picture.asked) == 3 and pack.key == "cyrillic"  # reads begin at 0, 25 and 50 seconds
    assert ocr_rapid._LOOK_SECONDS + 2 * 25.0 < ocr.OCR_TIMEOUT_SECONDS


# --- nothing fetched while reading ---


@pytest.fixture
def package(monkeypatch, tmp_path):
    """A `rapidocr` package folder with no models in it, which records how it was started."""
    started = []

    class RapidOCR:
        def __init__(self, params=None):
            started.append(params)

        def __call__(self, picture, **kw):
            return None

    module = types.ModuleType("rapidocr")
    module.RapidOCR, module.__file__, module.started = RapidOCR, str(tmp_path / "rapidocr" / "__init__.py"), started
    monkeypatch.setitem(sys.modules, "rapidocr", module)
    monkeypatch.setattr(ocr_rapid.bundled, "folder", lambda pin_id: None)
    monkeypatch.setattr(ocr_rapid, "_load_failed", False)
    ocr_rapid.reader.cache_clear()
    yield module
    ocr_rapid.reader.cache_clear()


def test_a_missing_model_is_an_error_and_never_a_download(package, tmp_path):
    """The package fetches a model it was not given a path to; so it is never started without one."""
    with pytest.raises(FileNotFoundError, match="never downloads"):
        ocr_rapid.reader()
    assert package.started == []
    picture = tmp_path / "p.png"
    picture.write_bytes(b"x")
    assert ocr.extract_text(picture, "rapidocr") is None


def test_every_model_it_starts_with_is_named_and_there(package, tmp_path):
    models = tmp_path / "rapidocr" / "models"
    models.mkdir(parents=True)
    for name in ocr_rapid._PACKAGE_MODELS:
        (models / name).write_bytes(b"model")
    ocr_rapid.reader()
    params = package.started[0]
    assert params["Global.use_cls"] is False
    for key in ("Det.model_path", "Rec.model_path"):
        assert Path(params[key]).is_file(), key


def test_a_pack_reads_with_its_own_characters(package, tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    pytest.importorskip("yaml")
    models, pack = tmp_path / "rapidocr" / "models", tmp_path / "pack"
    for folder in (models, pack):
        folder.mkdir(parents=True)
    for name in ocr_rapid._PACKAGE_MODELS:
        (models / name).write_bytes(b"model")
    (pack / ocr_packs.MODEL_FILE).write_bytes(b"model")
    (pack / ocr_packs.CHARACTERS_FILE).write_text("PostProcess:\n  character_dict:\n  - а\n  - '1'\n", encoding="utf-8")
    monkeypatch.setattr(ocr_rapid.extra_downloads, "folder", lambda extra: pack)
    seen = []
    monkeypatch.setattr(ocr_rapid, "_load_text_model", lambda made: seen.append(
        Path(package.started[0]["Rec.rec_keys_path"]).read_text(encoding="utf-8")))
    ocr_rapid.reader("cyrillic")
    assert seen == ["а\n1"]
    assert package.started[0]["Rec.model_path"] == str(pack / ocr_packs.MODEL_FILE)
    assert not Path(package.started[0]["Rec.rec_keys_path"]).exists()


# --- what the reading process is told ---


def test_the_saved_language_is_settled_before_the_picture_goes_to_the_other_process(monkeypatch):
    """The process that opens the picture has no settings: a language looked up there was always "no choice",
    so every read after `parse_guard` came in ignored the one saved in Settings."""
    told = []
    monkeypatch.setattr(ocr, "engine", lambda choice="": "tesseract")
    monkeypatch.setattr(ocr, "effective_language", lambda: "deu")
    monkeypatch.setattr(ocr, "_read_text", lambda path, *settled: told.append(settled) or "")
    monkeypatch.setattr(ocr, "_read_regions", lambda path, *settled: told.append(settled))
    for entry in (ocr.extract_text, ocr.extract_region_text, ocr.extract_regions):
        entry(Path("p.png"))
    assert [settled[:2] for settled in told] == [("tesseract", "deu")] * 3


# --- the table of packs ---


def test_a_languages_code_is_read_only_with_its_pack():
    assert ocr_packs.reads("eng+deu", set())
    assert not ocr_packs.reads("eng+rus", set()) and ocr_packs.reads("eng+rus", {"cyrillic"})
    assert not ocr_packs.reads("vie", set(ocr_packs.BY_KEY))  # no pack has its letters: Tesseract keeps it


def test_every_pack_is_pinned_and_no_code_is_in_two():
    codes = [code for pack in ocr_packs.PACKS for code in pack.codes]
    assert len(codes) == len(set(codes)) and not set(codes) & ocr_packs.READ_WITHOUT_A_PACK
    for pack in ocr_packs.PACKS:
        assert len(pack.revision) == 40 and all(len(sha) == 64 and size > 0 for sha, size in pack.files)
        assert pack.url("inference.onnx").startswith("https://huggingface.co/PaddlePaddle/")
