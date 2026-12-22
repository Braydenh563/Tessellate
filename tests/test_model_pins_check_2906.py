"""Source text: a workflow file runs only on GitHub, so its guards are read here; the check
it runs (`scripts/check_model_pins.py`) is called, on canned upstream answers and a fixed day.

The weekly look for a newer bundled model or engine (LEDGER 2900). The owner: "if a new
version of thopse models release I want the lates version"; and never a silent change."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from tessellate.core import bundled
from tests import _bundled_evals

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_model_pins as check  # noqa: E402
import lock_extras  # noqa: E402

TODAY = date(2027, 2, 1)
NEW = "b" * 40
VAD_NEW = "c" * 40


def _pins() -> dict:
    return json.loads(bundled.PINS_FILE.read_text(encoding="utf-8"))


class Upstream:
    """The four upstreams as they stood when the pins were made; a test moves one."""

    def __init__(self, pins: dict) -> None:
        bge, vad = pins["models"][:2]
        self.pictures = {m["source"]: {"sha": m["revision"], "cardData": {"license": "apache-2.0"}, "siblings": [
            {"rfilename": f["path"], "size": f["size"], "lfs": {"sha256": f["sha256"], "size": f["size"]}} for f in m["files"]
        ]} for m in pins["models"][2:]}
        self.hub = {"sha": bge["revision"], "cardData": {"license": "mit"}, "siblings": [
            {"rfilename": f["path"], "size": f["size"], **({"lfs": {"sha256": f["sha256"], "size": f["size"]}} if f["size"] > 10**6 else {})}
            for f in bge["files"]
        ]}
        self.family: list[dict] = [
            {"id": bge["made_by"], "createdAt": "2023-09-12T05:20:55.000Z", "pipeline_tag": "feature-extraction"},
            {"id": bge["source"], "createdAt": "2024-01-15T06:19:25.000Z", "pipeline_tag": None},
        ]
        self.tags_now = {"v6.2.3": "d" * 40, vad["version"]: vad["revision"], "v7.0-rc1": "e" * 40}
        self.files: dict[str, bytes] = {}
        self.packages = {name: {pins["runtime"][name]: "2026-11-13T11:05:56Z"} for name in ("onnxruntime", "fastembed")}
        self.asked: list[str] = []

    def tags(self, source: str) -> dict[str, str]:
        assert source == "snakers4/silero-vad"
        return dict(self.tags_now)

    def read(self, url: str) -> bytes:
        self.asked.append(url)
        if "/api/models/PaddlePaddle/" in url:
            return json.dumps(self.pictures[urlsplit(url).path.removeprefix("/api/models/")]).encode()
        if "/api/models/" in url:
            return json.dumps(self.hub).encode()
        if "/api/models?" in url:
            owner = re.search(r"author=(\w+)", url)[1]
            return json.dumps([m for m in self.family if m["id"].startswith(owner + "/")]).encode()
        if urlsplit(url).hostname == "pypi.org":
            name = url.split("/")[4]
            releases = {v: [{"upload_time_iso_8601": at, "yanked": False}] for v, at in self.packages[name].items()}
            return json.dumps({"releases": releases}).encode()
        return self.files[url]


@pytest.fixture
def pins() -> dict:
    return _pins()


@pytest.fixture
def up(pins) -> Upstream:
    return Upstream(pins)


def _look(pins: dict, up: Upstream, **kwargs):
    return check.look(copy.deepcopy(pins), today=TODAY, read=up.read, tags=up.tags, **kwargs)


def _move_bge(up: Upstream, *, model: str = "f" * 64) -> dict[str, bytes]:
    """A newer commit whose model and config both changed."""
    up.hub["sha"] = NEW
    texts = {}
    for row in up.hub["siblings"]:
        if "lfs" in row:
            row["lfs"]["sha256"] = model
        else:
            texts[row["rfilename"]] = f"new {row['rfilename']}".encode()
            row["size"] = len(texts[row["rfilename"]])
            up.files[f"https://huggingface.co/Qdrant/bge-small-en-v1.5-onnx-Q/resolve/{NEW}/{row['rfilename']}"] = texts[row["rfilename"]]
    return texts


def _move_vad(up: Upstream, tag: str = "v6.4", licence: bytes = b"MIT License\n") -> bytes:
    up.tags_now[tag] = VAD_NEW
    base = f"https://raw.githubusercontent.com/snakers4/silero-vad/{VAD_NEW}/"
    up.files[base + "LICENSE"] = licence
    up.files[base + "src/silero_vad/data/silero_vad.onnx"] = b"a newer speech model"
    return b"a newer speech model"


def test_nothing_newer_changes_nothing(pins, up):
    found = _look(pins, up)
    assert not found.propose and not found.problems and found.pins == pins


def test_a_newer_model_commit_is_pinned_with_its_hashes_and_the_day(pins, up):
    texts = _move_bge(up)
    found = _look(pins, up)
    pin = bundled.parse_pins(found.pins)["bge-small"]
    assert found.propose and pin.revision == NEW and pin.pinned_on == "2027-02-01"
    assert pin.file("model_optimized.onnx").sha256 == "f" * 64
    config = pin.file("config.json")
    assert (config.size, config.sha256) == (len(texts["config.json"]), hashlib.sha256(texts["config.json"]).hexdigest())
    #: The other model is left exactly as it was.
    assert found.pins["models"][1] == pins["models"][1]
    assert bundled.same_origin(pin, bundled.pins()["bge-small"]) and bundled.same_files(pin, bundled.pins()["bge-small"])


def test_a_newer_picture_reader_is_a_persons_to_try_and_never_proposed(pins, up):
    """No test in the workflow reads a picture, so it cannot say the new files read as well."""
    for answer in up.pictures.values():
        answer["sha"], answer["siblings"][0]["lfs"]["sha256"] = NEW, "f" * 64
    found = _look(pins, up)
    assert not found.propose and found.pins == pins
    assert len(found.problems) == 2 and all("scripts/ocr_bench.py" in problem for problem in found.problems)


def test_a_commit_that_changes_none_of_the_files_is_not_a_new_version(pins, up, monkeypatch):
    up.hub["sha"] = NEW
    unchanged = {f["path"]: f for f in pins["models"][0]["files"]}
    monkeypatch.setattr(check, "_measure", lambda data, path: (unchanged[path]["size"], unchanged[path]["sha256"]))
    for path in unchanged:
        up.files[f"https://huggingface.co/Qdrant/bge-small-en-v1.5-onnx-Q/resolve/{NEW}/{path}"] = b""
    found = _look(pins, up)
    assert not found.propose and found.pins == pins


def test_a_newer_speech_release_is_pinned_from_its_tag(pins, up):
    data = _move_vad(up)
    found = _look(pins, up)
    pin = bundled.parse_pins(found.pins)["silero-vad"]
    assert (pin.version, pin.revision) == ("v6.4", VAD_NEW)
    assert (pin.files[0].size, pin.files[0].sha256) == (len(data), hashlib.sha256(data).hexdigest())


def test_a_release_candidate_and_an_older_tag_are_not_newer(pins, up):
    up.tags_now["v5.9"] = "9" * 40
    assert not _look(pins, up).propose


def test_versions_are_read_as_numbers(pins, up):
    _move_vad(up, "v6.10")
    up.tags_now["v6.9"] = "9" * 40
    assert bundled.parse_pins(_look(pins, up).pins)["silero-vad"].version == "v6.10"


@pytest.mark.parametrize("which", ["hub", "speech"])
def test_a_changed_licence_is_a_problem_not_a_proposal(pins, up, which):
    if which == "hub":
        _move_bge(up)
        up.hub["cardData"]["license"] = "cc-by-nc-4.0"
    else:
        _move_vad(up, licence=b"Business Source License 1.1\n")
    found = _look(pins, up)
    assert not found.propose and found.pins == pins
    assert "licence" in found.problems[0]


def test_a_model_whose_files_moved_is_a_problem_not_a_proposal(pins, up):
    _move_bge(up)
    up.hub["siblings"] = [row for row in up.hub["siblings"] if row["rfilename"] != "tokenizer.json"]
    found = _look(pins, up)
    assert not found.propose and "tokenizer.json" in found.problems[0]


def test_one_upstream_that_does_not_answer_does_not_hide_the_other(pins, up):
    _move_vad(up)
    real = up.read

    def read(url):
        if "/api/models/" in url:
            raise OSError("timed out")
        return real(url)

    found = check.look(pins, today=TODAY, read=read, tags=up.tags)
    assert found.propose and "BGE Small" in found.problems[0]


# --- a successor is a person's decision ---------------------------------------------


def test_a_newer_model_of_the_family_is_reported_and_never_switched_to(pins, up):
    up.family.append({"id": "BAAI/bge-small-en-v2", "createdAt": "2027-01-20T00:00:00.000Z", "pipeline_tag": "sentence-similarity"})
    found = _look(pins, up)
    pin = found.pins["models"][0]
    assert found.propose and pin["revision"] == pins["models"][0]["revision"]
    assert pin["successors_seen"] == ["BAAI/bge-small-en-v2"]
    assert "BAAI/bge-small-en-v2" in found.body and "index every note again" in found.body
    #: Once merged it is said, and not said again next week.
    again = check.look(found.pins, today=TODAY, read=up.read, tags=up.tags)
    assert not again.propose


def test_a_reranker_or_an_older_sibling_is_not_a_successor(pins, up):
    up.family += [
        {"id": "BAAI/bge-reranker-v3", "createdAt": "2027-01-20T00:00:00.000Z", "pipeline_tag": "text-classification"},
        {"id": "BAAI/bge-m3", "createdAt": "2024-01-27T17:07:29.000Z", "pipeline_tag": "sentence-similarity"},
    ]
    assert not _look(pins, up).propose


def test_an_odd_name_from_upstream_never_reaches_the_pull_request(pins, up):
    up.family.append({"id": "BAAI/bge](https://evil.example) @someone", "createdAt": "2027-01-20T00:00:00.000Z", "pipeline_tag": "sentence-similarity"})
    found = _look(pins, up)
    assert "evil" not in found.body and not found.propose


# --- the engine ---------------------------------------------------------------------


def test_a_newer_engine_waits_the_thirty_days_the_project_waits(pins, up):
    up.packages["onnxruntime"]["1.33.0"] = "2027-01-20T10:00:00Z"
    found = _look(pins, up)
    assert not found.propose and not found.upgrades
    assert "onnxruntime 1.33.0" in found.waiting[0] and "2027-02-19" in found.waiting[0]
    now = _look(pins, up, skip_wait=True)
    assert now.upgrades == ["onnxruntime==1.33.0"]


def test_an_engine_release_past_the_wait_is_proposed_while_a_younger_one_waits(pins, up):
    up.packages["onnxruntime"] |= {"1.33.0": "2026-12-20T10:00:00Z", "1.33.1": "2027-01-25T10:00:00Z", "1.34.0rc1": "2026-12-01T10:00:00Z"}
    found = _look(pins, up)
    assert found.propose and found.upgrades == ["onnxruntime==1.33.0"]
    assert found.pins["runtime"]["onnxruntime"] == "1.33.0"
    assert found.pins["runtime"]["pinned_on"] == "2027-02-01"
    assert "1.33.1" in found.waiting[0]


def test_an_engine_release_the_app_does_not_allow_yet_is_a_problem(pins, up):
    up.packages["fastembed"]["0.11.0"] = "2026-12-20T10:00:00Z"
    found = _look(pins, up)
    assert not found.propose and "fastembed 0.11.0" in found.problems[0] and "requirements.txt" in found.problems[0]


# --- what the pull request says ------------------------------------------------------


def test_the_pull_request_names_what_moved_and_what_merging_does(pins, up):
    _move_bge(up)
    _move_vad(up)
    found = _look(pins, up)
    assert pins["models"][0]["revision"][:7] in found.body and NEW[:7] in found.body
    assert "v6.3" in found.body and "v6.4" in found.body
    assert "docs/THIRD_PARTY.md" in found.body
    assert found.title == "Bundled models: BGE Small (English), Silero VAD v6.4"
    assert "\u2014" not in found.body


def test_the_same_find_is_one_branch_whatever_the_week(pins, up):
    _move_vad(up)
    first = _look(pins, up)
    later = check.look(copy.deepcopy(pins), today=date(2027, 2, 8), read=up.read, tags=up.tags)
    assert first.branch == later.branch and re.fullmatch(r"model-pins/[0-9a-f]{12}", first.branch)
    _move_bge(up)
    assert _look(pins, up).branch != first.branch


def test_the_command_writes_the_pins_the_text_and_the_outputs(tmp_path, pins, up):
    _move_vad(up)
    file, out, outputs = tmp_path / "pins.json", tmp_path / "found", tmp_path / "outputs"
    file.write_text(json.dumps(pins), encoding="utf-8")
    check.main(["look", "--pins", str(file), "--out", str(out), "--outputs", str(outputs)], today=TODAY, read=up.read, tags=up.tags)
    assert bundled.parse_pins(json.loads(file.read_text(encoding="utf-8")))["silero-vad"].version == "v6.4"
    assert "Silero VAD" in (out / "body.md").read_text(encoding="utf-8")
    said = dict(line.split("=", 1) for line in outputs.read_text(encoding="utf-8").splitlines())
    assert said["propose"] == "true" and said["upgrades"] == "" and said["problems"] == "0"
    assert said["branch"].startswith("model-pins/")


def test_the_pins_file_keeps_its_one_line_files(tmp_path, pins):
    """A pull request shows the hash that moved, not a reflowed file."""
    assert check.written(pins) == bundled.PINS_FILE.read_text(encoding="utf-8")


# --- the locks ----------------------------------------------------------------------


def test_only_the_locks_that_hold_the_engine_are_redone(tmp_path):
    for name, text in {"semantic": "onnxruntime==1.32.0 \\\nfastembed==0.10.0 \\\n", "vad": "onnxruntime==1.32.0 \\\n", "desktop": "pywebview==6 \\\n"}.items():
        (tmp_path / f"{name}.txt").write_text(text, encoding="utf-8")
    assert lock_extras.holding(["onnxruntime==1.33.0"], tmp_path) == {"semantic", "vad"}
    assert lock_extras.holding(["fastembed==0.11.0"], tmp_path) == {"semantic"}


def test_a_rerun_drops_the_soupsieve_entry_with_open_advisories():
    lock = (
        "six==1.17.0 \\\n    --hash=sha256:aa\n    # via html\n"
        "soupsieve==2.8 ; python_full_version < '3.11.5' \\\n    --hash=sha256:bb \\\n    --hash=sha256:cc\n    # via beautifulsoup4\n"
        "soupsieve==4.1.5 ; python_full_version >= '3.11.5' \\\n    --hash=sha256:dd\n    # via beautifulsoup4\n"
    )
    kept = lock_extras.without_old_soupsieve(lock)
    assert "2.8" not in kept and "sha256:bb" not in kept and "sha256:cc" not in kept
    assert kept.startswith("six==1.17.0") and "sha256:dd" in kept and kept.count("# via beautifulsoup4") == 1


# --- the workflow -------------------------------------------------------------------


def _workflow() -> str:
    return (ROOT / ".github/workflows/model-pins.yml").read_text(encoding="utf-8")


def _job(name: str) -> str:
    text = _workflow()
    after = text[text.index(f"\n  {name}:\n") + 1 :]
    following = re.search(r"\n  [a-z-]+:\n", after[3:])
    return after[: following.start() + 3] if following else after


def test_the_workflow_runs_weekly_and_by_hand():
    text = _workflow()
    assert re.search(r'cron: "\d+ \d+ \* \* [0-6]"', text) and "workflow_dispatch:" in text
    assert "\npermissions:\n  contents: read\n" in text


def test_the_job_that_runs_new_code_cannot_write_and_the_one_that_writes_runs_none():
    tries, proposes = _job("try"), _job("propose")
    assert "write" not in tries and "GH_TOKEN" not in tries and "pip install" in tries
    assert "contents: write" in proposes and "pull-requests: write" in proposes
    assert "pip install" not in proposes and "python" not in proposes.replace("python-version", "")


def test_a_pull_request_needs_the_quality_tests_to_have_passed():
    tries, proposes = _job("try"), _job("propose")
    assert "tests/test_bundled_model_evals_2907.py" in tries and "tests/test_composer_cosine_evals.py" in tries
    #: The proposal is uploaded before the tests, and `needs` stops on a failed one.
    assert "continue-on-error" not in tries
    assert "needs: try" in proposes and "always()" not in proposes and "failure()" not in proposes


def _in_order(text: str, *marks: str) -> None:
    places = [text.index(mark) for mark in marks]
    assert places == sorted(places), dict(zip(marks, places, strict=True))


def test_what_was_true_before_is_measured_with_the_engine_pinned_before():
    """The new engine reading the old files would agree with itself, whatever it changed."""
    tries = _job("try")
    _in_order(
        tries,
        "pip install --require-hashes --no-deps -r requirements/extras/semantic.txt",
        "pip install -r requirements.txt",
        "python -m tests._bundled_evals",
        "lock_extras.py --upgrade",
        "Install the engine being tried",
        "tests/test_bundled_model_evals_2907.py",
    )
    assert tries.count("pip install --require-hashes --no-deps -r requirements/extras/semantic.txt") == 2


def test_the_proposal_is_handed_over_before_a_release_nobody_read_is_installed():
    tries = _job("try")
    _in_order(tries, "lock_extras.py --upgrade", "tests/test_bundled_pins_2900.py", "upload-artifact", "Install the engine being tried")
    after = tries[tries.index("Install the engine being tried") :]
    assert "GITHUB_OUTPUT" not in after and "proposal" not in after


def test_no_cache_outlives_the_job_that_runs_a_new_release():
    assert "cache:" not in _workflow()


# --- the comparison (tests/_bundled_evals.py) ---------------------------------------


def _measure(monkeypatch, tmp_path, name: str, vector) -> Path:  # noqa: ANN001
    monkeypatch.setattr(_bundled_evals, "embedder", lambda folder: lambda texts: [vector(i) for i, _ in enumerate(texts)])
    monkeypatch.setattr(_bundled_evals, "heard", lambda folder, samples: [True, False])
    monkeypatch.setattr(_bundled_evals, "samples_of", lambda path: [0.0])
    monkeypatch.setattr(_bundled_evals, "engine", lambda: {"onnxruntime": name})
    out = tmp_path / f"{name}.json"
    _bundled_evals.write(out, "files", "speech.wav")
    return out


def test_an_engine_that_changes_the_vectors_is_seen_beside_the_written_ones(monkeypatch, tmp_path):
    before = _bundled_evals.read(_measure(monkeypatch, tmp_path, "1.0", lambda i: [1.0, i / 100]))
    same = _bundled_evals.read(_measure(monkeypatch, tmp_path, "1.1", lambda i: [1.0, i / 100]))
    moved = _bundled_evals.read(_measure(monkeypatch, tmp_path, "2.0", lambda i: [i / 100, 1.0]))
    assert _bundled_evals.least_alike(same["vectors"], before["vectors"]) == pytest.approx(1)
    assert _bundled_evals.least_alike(moved["vectors"], before["vectors"]) < _bundled_evals.SAME_VECTOR
    assert before["engine"] == {"onnxruntime": "1.0"} and before["speech"] == [True, False]


def test_vectors_written_for_other_texts_are_not_compared(monkeypatch, tmp_path):
    before = _bundled_evals.read(_measure(monkeypatch, tmp_path, "1.0", lambda i: [1.0, 0.0]))["vectors"]
    with pytest.raises(ValueError):
        _bundled_evals.least_alike(before, {"another text": [1.0, 0.0]})


def test_the_proposing_job_takes_only_the_pins_and_the_locks():
    proposes = _job("propose")
    assert "src/tessellate/data/bundled_pins.json requirements/extras" in proposes
    assert "gh pr create" in proposes and "gh pr merge" not in proposes
