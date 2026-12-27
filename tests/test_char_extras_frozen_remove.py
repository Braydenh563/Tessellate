"""Characterisation of extras._remove_from_frozen_target (complexity seed L-world-class-916): a packaged build's
own folder holds wheels with a RECORD each; only the named projects' listed files go, only inside the folder."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from tessellate.core import extras


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    monkeypatch.setattr(extras, "_state", extras.InstallState())


def _dist(root: Path, name: str, files: list[str], extra_record: tuple[str, ...] = ()) -> None:
    info = root / f"{name.replace('-', '_')}-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\n", encoding="utf-8")
    for rel in files:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    rows = [*files, *extra_record, f"{info.name}/METADATA", f"{info.name}/RECORD"]
    (info / "RECORD").write_text("".join(f"{r},,\n" for r in rows), encoding="utf-8")


def _extra(*packages: str):
    return SimpleNamespace(packages=packages, former=(), label="PDF pages")


def test_the_named_project_goes_and_others_stay(tmp_path):
    target = tmp_path / "site"
    target.mkdir()
    _dist(target, "pdf-pages", ["pdfpages/__init__.py", "pdfpages/sub/mod.py"])
    (target / "pdfpages" / "__pycache__").mkdir()
    (target / "pdfpages" / "__pycache__" / "x.pyc").write_text("c", encoding="utf-8")
    _dist(target, "other", ["other/__init__.py"])
    extras._remove_from_frozen_target(_extra("pdf_pages[all]>=1.0"), target)
    assert not (target / "pdfpages").exists() and not list(target.glob("pdf_pages-*"))
    assert (target / "other" / "__init__.py").exists() and list(target.glob("other-*"))
    st = extras._state
    assert st.log == ["Removed pdf-pages"]
    assert (st.outcome, st.step) == ("completed", "PDF pages removed: restart Tessellate to free it.")


def test_a_record_naming_a_file_outside_the_folder_leaves_it_alone(tmp_path):
    target = tmp_path / "site"
    target.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("keep", encoding="utf-8")
    _dist(target, "pdfpages", ["pdfpages/a.py"], extra_record=("../outside.txt", "missing.py"))
    extras._remove_from_frozen_target(_extra("pdfpages"), target)
    with outside.open(encoding="utf-8") as kept:
        assert kept.read() == "keep"
    assert not (target / "pdfpages").exists()


def test_a_folder_with_a_file_no_record_lists_is_kept(tmp_path):
    target = tmp_path / "site"
    target.mkdir()
    _dist(target, "pdfpages", ["pdfpages/a.py"])
    (target / "pdfpages" / "data.bin").write_text("user", encoding="utf-8")
    extras._remove_from_frozen_target(_extra("pdfpages"), target)
    assert (target / "pdfpages" / "data.bin").exists() and not (target / "pdfpages" / "a.py").exists()


def test_a_file_in_use_is_named_and_the_run_fails(tmp_path, monkeypatch):
    target = tmp_path / "site"
    target.mkdir()
    _dist(target, "pdfpages", ["pdfpages/a.py", "pdfpages/b.py"])
    real = Path.unlink

    def unlink(self, *a, **k):
        if self.name == "b.py":
            raise PermissionError("open")
        return real(self, *a, **k)

    monkeypatch.setattr(Path, "unlink", unlink)
    monkeypatch.setattr(extras, "_IN_USE_WAIT", 0.0)
    extras._remove_from_frozen_target(_extra("pdfpages"), target)
    st = extras._state
    assert st.log == ["Removed pdfpages", "In use: " + str(Path("pdfpages") / "b.py")]
    assert st.outcome == "failed"
    assert st.step == (
        "Some of PDF pages is still in use. Restart Tessellate and remove it again: Windows keeps files that are open."
    )
    assert (target / "pdfpages" / "b.py").exists() and not (target / "pdfpages" / "a.py").exists()


def test_a_file_only_being_read_is_waited_for(tmp_path, monkeypatch):
    """The Settings card's own poll reads METADATA while the removal runs: Windows refuses that delete for a moment."""
    target = tmp_path / "site"
    target.mkdir()
    _dist(target, "pdfpages", ["pdfpages/a.py"])
    real, refused = Path.unlink, []

    def unlink(self, *a, **k):
        if self.name == "METADATA" and len(refused) < 3:
            refused.append(self)
            raise PermissionError("open")
        return real(self, *a, **k)

    monkeypatch.setattr(Path, "unlink", unlink)
    extras._remove_from_frozen_target(_extra("pdfpages"), target)
    assert len(refused) == 3 and extras._state.outcome == "completed"
    assert list(target.iterdir()) == []


def test_nothing_installed_says_so(tmp_path):
    target = tmp_path / "site"
    target.mkdir()
    _dist(target, "other", ["other/__init__.py"])
    extras._remove_from_frozen_target(_extra("pdfpages"), target)
    st = extras._state
    assert st.log == [] and st.outcome == "completed"
    assert st.step == "PDF pages was not installed, so there was nothing to remove."


def test_the_in_use_list_is_cut_at_twenty(tmp_path, monkeypatch):
    target = tmp_path / "site"
    target.mkdir()
    _dist(target, "pdfpages", [f"pdfpages/f{i:02d}.py" for i in range(25)])
    real = Path.unlink
    monkeypatch.setattr(Path, "unlink", lambda self, *a, **k: (_ for _ in ()).throw(OSError()) if self.suffix == ".py" else real(self, *a, **k))
    extras._remove_from_frozen_target(_extra("pdfpages"), target)
    assert len([line for line in extras._state.log if line.startswith("In use:")]) == 20
