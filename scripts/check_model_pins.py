"""Look upstream for a newer bundled model or engine (LEDGER 2900).

    python scripts/check_model_pins.py look --out found     (needs the network)

Run weekly and by hand by `.github/workflows/model-pins.yml`. It asks Hugging Face
for the search model's commit, GitHub's tags for the speech model's release and PyPI
for ONNX Runtime and fastembed, then writes the new pins into
`src/tessellate/data/bundled_pins.json` with their hashes, and the pull request's
text into `--out`. Nothing is adopted here: the workflow runs the quality tests on
the result and only then opens a pull request, which a person merges.

**What it will not decide.** A model with a new licence, or whose files moved, is a
problem for a person, not a proposal. A newer model of the same family (a "BGE
Small v2") is named in the pull request and never switched to, because that means
indexing every note again.

**Waiting.** ONNX Runtime and fastembed are code, so a release waits the project's
30 days (CONTRIBUTING.md, Dependencies). A model file is proposed at once: the owner
asked for the latest, it is pinned by hash and it is data the engine reads.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from packaging.version import InvalidVersion, Version

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "packaging")]
import fetch_bundled  # noqa: E402

from tessellate.core import extras  # noqa: E402

PINS = ROOT / "src" / "tessellate" / "data" / "bundled_pins.json"
WAIT = timedelta(days=30)
ENGINES = ("onnxruntime", "fastembed")
#: Pinned models no test in the workflow reads with: a newer one is a person's, who measures it first.
UNTRIED = ("ocr-lines", "ocr-text")
#: The family a successor would come from, and what kind of model counts: BAAI
#: also publishes rerankers under the same name, which are not a search model.
FAMILY = {"bge-small": "bge"}
SEARCH_KINDS = {"feature-extraction", "sentence-similarity"}
#: Upstream names go into a pull request: a plain "owner/name" or nothing.
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}/[A-Za-z0-9][A-Za-z0-9._-]{0,95}")
_TAG = re.compile(r"v\d+(?:\.\d+)*")
_COMMIT = re.compile(r"[0-9a-f]{40}")
#: More than any file here that is read whole (the speech model is 2.2 MB).
_LIMIT = 20 * 1024 * 1024

Read = Callable[[str], bytes]
Tags = Callable[[str], dict[str, str]]


#: The pull request's standing paragraphs (`Found.body`).
_TESTED = (
    "The quality tests passed on these files before this was opened: a question finds the note that answers it, "
    "the new model reads a sentence the way the old one did (so nobody's notes need indexing again), and speech "
    "is found where it was found before."
)
_MERGING = (
    "Merging publishes the new pins: installers built from here carry them, and Check for a newer version in "
    "Settings, Packages offers the model to people who press it."
)
_SEEN = (
    "Nothing here switches to it. Another model means the app has to index every note again on every computer, so "
    "it needs its own change. Merging this only records that it was seen, so next week's check does not repeat it."
)


class Problem(Exception):
    """Something a person has to look at; said in the run, never proposed."""


@dataclass
class Found:
    pins: dict
    moved: list[str] = field(default_factory=list)
    successors: list[str] = field(default_factory=list)
    upgrades: list[str] = field(default_factory=list)
    waiting: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    names: list[str] = field(default_factory=list)

    @property
    def propose(self) -> bool:
        return bool(self.moved or self.successors)

    @property
    def title(self) -> str:
        return "Bundled models: " + (", ".join(self.names) or "a newer model to look at")

    @property
    def branch(self) -> str:
        """One branch per find, whatever the week: a proposal someone closed is
        not opened again, and an open one is not opened twice."""
        models = [(m["id"], m["revision"], m["successors_seen"]) for m in self.pins["models"]]
        engine = [self.pins["runtime"][name] for name in ENGINES]
        return "model-pins/" + hashlib.sha256(json.dumps([models, engine]).encode()).hexdigest()[:12]

    @property
    def body(self) -> str:
        parts = ["The weekly check of what the installers carry (`.github/workflows/model-pins.yml`) found this upstream.", ""]
        if self.moved:
            parts += ["## What moves", "", *(f"- {line}" for line in self.moved), ""]
            parts += [
                _TESTED,
                "",
                _MERGING,
                "",
            ]
        if self.successors:
            parts += ["## A newer model of the same family, for a person to decide", "", *(f"- {line}" for line in self.successors), ""]
            parts += [
                _SEEN,
                "",
            ]
        if self.waiting:
            parts += ["## Still waiting", "", *(f"- {line}" for line in self.waiting), ""]
        if self.problems:
            parts += ["## Needs a person", "", *(f"- {line}" for line in self.problems), ""]
        if self.moved:
            parts += ["Before merging, give `docs/THIRD_PARTY.md` the new versions and run `python scripts/build_credits.py`.", ""]
        parts += ["GitHub does not start the other checks on a pull request a workflow opened. Close and reopen it to run them."]
        return "\n".join(parts) + "\n"


def _read(url: str) -> bytes:
    with fetch_bundled._open(url) as response:
        data = response.read(_LIMIT + 1)
    if len(data) > _LIMIT:
        raise Problem(f"{urllib.parse.urlsplit(url).hostname} sent more than expected")
    return data


def _tags(source: str) -> dict[str, str]:
    """A repository's tags and the commit each stands on (`^{}` is the commit an
    annotated tag points at). Git rather than the API: no token and no limit."""
    done = subprocess.run(["git", "ls-remote", "--tags", f"https://github.com/{source}"], capture_output=True, text=True, timeout=60, check=True)  # noqa: S603, S607
    rows = [line.split("\trefs/tags/") for line in done.stdout.splitlines()]
    found = {name: commit for commit, name in rows if not name.endswith("^{}")}
    return found | {name[:-3]: commit for commit, name in rows if name.endswith("^{}")}


def _measure(data: bytes, _path: str) -> tuple[int, str]:
    return len(data), hashlib.sha256(data).hexdigest()


def _file_url(model: dict, revision: str, path: str) -> str:
    return fetch_bundled.HOSTS[model["host"]].format(source=model["source"], revision=revision, path=path)


def _hub_newer(model: dict, read: Read) -> tuple[str, str, list[dict]] | None:
    said = json.loads(read(f"https://huggingface.co/api/models/{model['source']}?blobs=true"))
    revision = str(said.get("sha") or "")
    if not _COMMIT.fullmatch(revision):
        raise Problem("Hugging Face named no commit")
    if revision == model["revision"]:
        return None
    licence = str((said.get("cardData") or {}).get("license") or "none")
    if licence.lower() != model["licence"].lower():
        raise Problem(f"its licence now reads {re.sub(r'[^A-Za-z0-9 ._-]', '', licence)[:40]}, not {model['licence']}")
    there = {row.get("rfilename"): row for row in said.get("siblings") or []}
    files = []
    for item in model["files"]:
        row = there.get(item["path"])
        if row is None:
            raise Problem(f"{item['path']} is no longer in the repository")
        large = row.get("lfs") or {}
        size, sha256 = (large["size"], large["sha256"]) if large else _measure(read(_file_url(model, revision, item["path"])), item["path"])
        files.append({**item, "size": size, "sha256": sha256})
    return revision, model["version"], files


def _tag_newer(model: dict, read: Read, tags: Tags) -> tuple[str, str, list[dict]] | None:
    named = {tag: commit for tag, commit in tags(model["source"]).items() if _TAG.fullmatch(tag) and _COMMIT.fullmatch(commit)}
    latest = max(named, key=Version, default=model["version"])
    if Version(latest) <= Version(model["version"]):
        return None
    revision = named[latest]
    if "MIT License" not in read(_file_url(model, revision, "LICENSE"))[:200].decode("utf-8", "replace"):
        raise Problem(f"the licence of {latest} no longer reads MIT")
    files = []
    for item in model["files"]:
        size, sha256 = _measure(read(_file_url(model, revision, item["path"])), item["path"])
        files.append({**item, "size": size, "sha256": sha256})
    return revision, latest, files


def _model(model: dict, found: Found, today: date, read: Read, tags: Tags) -> None:
    newer = _hub_newer(model, read) if model["host"] == "huggingface" else _tag_newer(model, read, tags)
    #: A new commit that only touched the model card is not a new model.
    if newer is None or newer[2] == model["files"]:
        return
    revision, version, files = newer
    if model["id"] in UNTRIED:
        raise Problem(f"newer files at {revision[:7]}; read the pictures of scripts/ocr_bench.py with them, then move the pin by hand")
    changed = [new["name"] for new, old in zip(files, model["files"], strict=True) if new != old]
    found.moved.append(
        f"{model['label']}: {model['version']} at {model['revision'][:7]} to {version} at {revision[:7]} "
        f"([{model['source']}]({_page(model, revision)})), licence {model['licence']}, "
        f"{sum(f['size'] for f in files) / 1e6:.1f} MB. Changed: {', '.join(changed)}."
    )
    found.names.append(f"{model['label']} {version}" if version != model["version"] else model["label"])
    model.update(revision=revision, version=version, files=files, pinned_on=today.isoformat())


def _page(model: dict, revision: str) -> str:
    host = "https://huggingface.co" if model["host"] == "huggingface" else "https://github.com"
    return f"{host}/{model['source']}/tree/{revision}"


def _successors(model: dict, since: str, found: Found, read: Read) -> None:
    family = FAMILY.get(model["id"])
    if family is None:
        return  # the speech model's next version is a tag in the same repository
    for owner in dict.fromkeys((model["made_by"].split("/")[0], model["source"].split("/")[0])):
        query = urllib.parse.urlencode({"author": owner, "search": family, "sort": "createdAt", "direction": -1, "limit": 100})
        for row in json.loads(read(f"https://huggingface.co/api/models?{query}")):
            name, made = str(row.get("id") or ""), str(row.get("createdAt") or "")[:10]
            if made < since or name in model["successors_seen"] or not _NAME.fullmatch(name):
                continue
            if row.get("pipeline_tag") in SEARCH_KINDS:
                model["successors_seen"].append(name)
                found.successors.append(f"[{name}](https://huggingface.co/{name}), published {date.fromisoformat(made).isoformat()}")


def _allowed() -> dict[str, Requirement]:
    """What requirements.txt and `EXTRA_BOUNDS` let each engine be."""
    lines = [*(ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines(), *extras.EXTRA_BOUNDS]
    found: dict[str, Requirement] = {}
    for line in lines:
        try:
            wanted = Requirement(line.split("#")[0].strip())
        except InvalidRequirement:
            continue
        found.setdefault(wanted.name.lower(), wanted)
    return found


def _releases(name: str, read: Read) -> dict[Version, date]:
    out = {}
    for text, files in json.loads(read(f"https://pypi.org/pypi/{name}/json"))["releases"].items():
        try:
            version = Version(text)
        except InvalidVersion:
            continue
        days = [datetime.fromisoformat(f["upload_time_iso_8601"]).date() for f in files if not f.get("yanked")]
        if days and not version.is_prerelease:
            out[version] = min(days)
    return out


def _engine(name: str, found: Found, today: date, read: Read, wait: timedelta) -> None:
    pinned = found.pins["runtime"][name]
    newer = {v: day for v, day in _releases(name, read).items() if v > Version(pinned)}
    young = {v: day for v, day in newer.items() if day + wait > today}
    if young:
        latest = max(young)
        found.waiting.append(
            f"{name} {latest} came out on {young[latest]} and waits until {young[latest] + wait} (CONTRIBUTING.md, Dependencies)."
        )
    ready = sorted(set(newer) - set(young))
    allowed = _allowed()[name]
    fits = [v for v in ready if allowed.specifier.contains(v)]
    if ready and ready[-1] not in fits:
        raise_to = f"{name} {ready[-1]} is outside what requirements.txt and EXTRA_BOUNDS allow ({allowed.specifier}); widen them by hand first."
        found.problems.append(raise_to)
    if fits:
        found.upgrades.append(f"{name}=={fits[-1]}")
        found.names.append(f"{name} {fits[-1]}")
        found.moved.append(f"{name}: {pinned} to {fits[-1]}, released {newer[fits[-1]]}, in every lock that holds it.")
        found.pins["runtime"].update({name: str(fits[-1]), "pinned_on": today.isoformat()})


def look(pins: dict, *, today: date, read: Read, tags: Tags, skip_wait: bool = False) -> Found:
    """What is newer upstream. Each upstream is asked on its own, so one that does
    not answer is said and does not hide the rest."""
    found = Found(pins)

    def ask(label: str, step: Callable[[], None]) -> None:
        try:
            step()
        except Problem as exc:
            found.problems.append(f"{label}: {exc}.")
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            found.problems.append(f"{label}: could not be checked ({type(exc).__name__}).")

    for model in pins["models"]:
        since = model["pinned_on"]
        ask(model["label"], lambda m=model: _model(m, found, today, read, tags))
        ask(model["label"], lambda m=model, s=since: _successors(m, s, found, read))
    for name in ENGINES:
        ask(name, lambda n=name: _engine(n, found, today, read, timedelta(0) if skip_wait else WAIT))
    return found


def written(pins: dict) -> str:
    """The pins file's own layout, one line a file, so a pull request shows the
    hash that moved."""
    def line(value: object) -> str:
        return json.dumps(value, ensure_ascii=False)

    models = []
    for model in pins["models"]:
        rows = [f"      {line(key)}: {line(value)}," for key, value in model.items() if key != "files"]
        files = ",\n".join(f"        {line(item)}" for item in model["files"])
        models.append("    {\n" + "\n".join(rows) + '\n      "files": [\n' + files + "\n      ]\n    }")
    return (
        f'{{\n  "format": {line(pins["format"])},\n  "models": [\n' + ",\n".join(models)
        + f'\n  ],\n  "runtime": {line(pins["runtime"])}\n}}\n'
    )


def main(argv: list[str] | None = None, *, today: date | None = None, read: Read = _read, tags: Tags = _tags) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["look"])
    parser.add_argument("--pins", type=Path, default=PINS)
    parser.add_argument("--out", type=Path, required=True, help="a folder for the pull request's text")
    parser.add_argument("--outputs", type=Path, help="GitHub's step outputs file")
    parser.add_argument("--skip-wait", action="store_true", help="propose an engine release younger than 30 days")
    args = parser.parse_args(argv)
    pins = json.loads(args.pins.read_text(encoding="utf-8"))
    found = look(copy.deepcopy(pins), today=today or datetime.now(timezone.utc).date(), read=read, tags=tags, skip_wait=args.skip_wait)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "body.md").write_text(found.body, encoding="utf-8")
    (args.out / "title.txt").write_text(found.title + "\n", encoding="utf-8")
    if found.propose:
        args.pins.write_text(written(found.pins), encoding="utf-8")
    said = [*found.moved, *found.successors, *found.waiting, *found.problems]
    print("\n".join(said) or "Everything the installers carry is the newest upstream.")
    if args.outputs:
        rows = {"propose": str(found.propose).lower(), "branch": found.branch, "upgrades": " ".join(found.upgrades), "problems": len(found.problems)}
        with args.outputs.open("a", encoding="utf-8") as handle:
            handle.writelines(f"{key}={value}\n" for key, value in rows.items())
    return 0


if __name__ == "__main__":
    sys.exit(main())
