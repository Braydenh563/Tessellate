"""Source text: what the two start scripts do with the answer is read, because start.bat runs only on Windows.

scripts/ready.py: what a start asks before it runs pip at all (L-general-8502)."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import venv
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PARTS, BROKEN, WINDOW = 1, 4, 8


def _dist(site: Path, name: str, version: str, requires: tuple[str, ...] = ()) -> Path:
    """A package as pip leaves it: its code, and the entry that lists it."""
    code = site / name / "__init__.py"
    code.parent.mkdir()
    code.write_text("", encoding="utf-8")
    entry = site / f"{name}-{version}.dist-info"
    entry.mkdir()
    needs = "".join(f"Requires-Dist: {line}\n" for line in requires)
    (entry / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n{needs}", encoding="utf-8")
    (entry / "RECORD").write_text(f"{name}/__init__.py,,\n{name}-{version}.dist-info/METADATA,,\n", encoding="utf-8")
    return entry


class Copy:
    """A small checkout with a venv of its own."""

    def __init__(self, root: Path) -> None:
        self.root = root
        (root / "scripts").mkdir(parents=True)
        (root / "src").mkdir()
        shutil.copy2(ROOT / "scripts" / "ready.py", root / "scripts")
        self.need("alpha>=2")
        (root / "pyproject.toml").write_text(
            '[project]\nname = "t"\n[project.optional-dependencies]\ndesktop = ["pywebview>=5"]\n', encoding="utf-8"
        )
        venv.create(root / ".venv", with_pip=False, symlinks=sys.platform != "win32")
        self.python = next(p for p in (root / ".venv/bin/python", root / ".venv/Scripts/python.exe") if p.exists())
        words = [str(self.python), "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"]
        self.site = Path(subprocess.run(words, capture_output=True, text=True, check=True).stdout.strip())
        import pip._vendor

        shutil.copytree(Path(pip._vendor.__file__).parent / "packaging", self.site / "pip" / "_vendor" / "packaging")

    def need(self, *lines: str) -> None:
        text = "# The app\n" + "\n".join(lines) + "\n\n# Tests\nonly-for-tests>=1\n"
        (self.root / "requirements.txt").write_text(text, encoding="utf-8")

    def ask(self, *args: str) -> tuple[int, str]:
        done = subprocess.run([str(self.python), "scripts/ready.py", *args], cwd=self.root, capture_output=True, text=True)
        assert not done.stderr, done.stderr
        return done.returncode, done.stdout.strip()


@pytest.fixture
def copy(tmp_path):
    pytest.importorskip("pip._vendor.packaging")
    return Copy(tmp_path / "app")


def test_a_complete_copy_needs_no_pip_and_the_test_tools_are_not_asked_for(copy):
    _dist(copy.site, "alpha", "2.1")
    assert copy.ask() == (0, "")


def test_a_changed_list_that_is_already_met_is_no_work(copy):
    """The file's time and text used to decide: an update that touched a comment meant a whole install."""
    _dist(copy.site, "alpha", "2.1")
    copy.ask("--installed")
    copy.need("alpha>=2.1  # why")
    assert copy.ask() == (0, "")


def test_a_missing_or_too_old_package_is_named(copy):
    assert copy.ask() == (PARTS, "Adding alpha")
    _dist(copy.site, "alpha", "1.9")
    assert copy.ask() == (PARTS, "Adding alpha")


def test_pip_is_given_the_app_s_lines_only(copy):
    """The first start installed the test tools too: 1.8 s of 17 from a warm cache (L-general-8502)."""
    copy.need('alpha>=2  # why', 'beta; python_version < "3"')
    listed = copy.root / ".venv" / ".mm_requirements.txt"
    assert copy.ask()[0] == PARTS
    assert listed.read_text(encoding="utf-8").splitlines() == ["alpha>=2", 'beta; python_version < "3"']


def test_what_a_package_needs_itself_counts_and_a_line_for_another_system_does_not(copy):
    _dist(copy.site, "alpha", "2.1", ("beta>=1", 'gamma>=1; sys_platform == "nowhere"', 'delta; extra == "more"'))
    assert copy.ask() == (PARTS, "Adding beta")
    copy.need("alpha[more]>=2")
    assert copy.ask() == (PARTS, "Adding beta, delta")


def test_many_missing_packages_are_counted_not_listed(copy):
    copy.need("a1", "a2", "a3", "a4")
    assert copy.ask() == (PARTS, "Adding 4 packages, this can take a few minutes")


def test_a_package_that_was_there_for_this_same_list_is_a_repair(copy):
    entry = _dist(copy.site, "alpha", "2.1")
    copy.ask("--installed")
    shutil.rmtree(copy.site / "alpha")
    assert copy.ask() == (PARTS | BROKEN, "Adding alpha")
    # pip reads the entry as "already there", so an entry whose code is gone goes with it.
    assert not entry.exists()


def test_a_start_that_could_not_load_the_app_has_every_package_looked_at_once(copy):
    _dist(copy.site, "alpha", "2.1")
    (copy.root / ".venv" / ".mm_failed").touch()
    assert copy.ask() == (PARTS | BROKEN, "Checking every package again")
    assert copy.ask() == (0, "")


def test_the_windows_own_packages_are_asked_for_only_with_the_window(copy):
    _dist(copy.site, "alpha", "2.1")
    assert copy.ask() == (0, "")
    assert copy.ask("--window") == (WINDOW, "")


def test_a_moved_folder_is_pointed_at_itself_with_no_build(copy):
    _dist(copy.site, "alpha", "2.1")
    old = copy.site / "__editable__.tessellate-1.pth"
    old.write_text("/somewhere/else/src\n", encoding="utf-8")
    assert copy.ask() == (0, "")
    assert Path(old.read_text(encoding="utf-8").strip()) == copy.root / "src"
    assert [f.name for f in copy.site.glob("*.pth") if "tessellate" in f.name] == [old.name]


def test_both_start_scripts_read_an_unanswered_question_as_parts_missing(copy):
    """Source text: Python ends with 2 when it cannot open the script and 1 on an error, and neither is "all there"."""
    (copy.root / "scripts" / "ready.py").unlink()
    done = subprocess.run([str(copy.python), "scripts/ready.py"], cwd=copy.root, capture_output=True)
    assert done.returncode & 3 and not done.returncode & (BROKEN | WINDOW)
    for name in ("start.sh", "start.bat"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert set(re.findall(r"MM_READY & (\d+)", text)) == {"3", str(BROKEN), str(WINDOW)}, name


def test_a_start_runs_pip_only_behind_the_answer(copy):
    """Source text: pip's own update, a build of this folder and pip for the window ran on starts that needed none."""
    for name in ("start.sh", "start.bat"):
        code = [ln for ln in (ROOT / name).read_text(encoding="utf-8").splitlines() if not re.match(r"\s*(#|REM)", ln)]
        pips = [ln.strip() for ln in code if re.search(r"-m pip install", ln)]
        assert pips and all("--disable-pip-version-check" in ln for ln in pips), (name, pips)
        assert not [ln for ln in pips if "--upgrade pip" in ln or re.search(r"install -e", ln)], (name, pips)
