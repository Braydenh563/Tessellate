"""CHANGELOG.md, readable inside the app (roadmap §36E).

Asked for: "a way to view application changelogs by accessing the changelog.md
file or smth". Serving the file is the whole point, the alternative is a
second in-app list that says roughly the same things and drifts from the real
one within a release.

Small, and it makes the app feel maintained rather than static: the version
number was already in Settings, About with nothing behind it.
"""

from __future__ import annotations

from scripts import by_month


def test_the_changelog_is_served(client):
    body = client.get("/changelog").json()
    assert body["markdown"].startswith("# Changelog")
    assert body["next"] and len(body["markdown"]) < 100_000, "L-general-514: no limit asked is a window, not 2.9 MB"


def test_it_is_the_real_file_not_a_copy(client):
    """If this ever diverges, someone has started maintaining a second list, 
    which is exactly what serving the file exists to prevent."""
    on_disk = by_month.whole(by_month.CHANGELOG)
    assert client.get("/changelog", params={"limit": 0}).json()["markdown"] == on_disk


def test_a_missing_file_is_not_an_error(client, monkeypatch):
    """A packaged build may not ship it. Missing release notes are not worth a
    500: the About panel hides the control instead."""
    import tessellate.api.app as app_module

    real_read = type(app_module.Path("x")).read_text

    def explode(self, *args, **kwargs):
        if self.name == "CHANGELOG.md":
            raise OSError("not packaged")
        return real_read(self, *args, **kwargs)

    monkeypatch.setattr(type(app_module.Path("x")), "read_text", explode)
    response = client.get("/changelog")
    assert response.status_code == 200
    assert response.json()["markdown"] == ""


def test_a_window_of_the_changelog_pages_to_the_end(client):
    first = client.get("/changelog", params={"limit": 60}).json()
    assert first["markdown"].startswith("# Changelog")
    assert first["next"] and len(first["markdown"]) < 100_000
    seen, nxt = first["markdown"], first["next"]
    while nxt:
        page = client.get("/changelog", params={"limit": 2000, "offset": nxt}).json()
        seen += "\n" + page["markdown"]
        nxt = page["next"]
    assert seen == client.get("/changelog", params={"limit": 0}).json()["markdown"]


def test_the_pages_run_on_into_the_months_before(client):
    """The releases before this month's are in files of their own (scripts/by_month.py); the panel's Show older reaches them."""
    path = by_month.CHANGELOG[0].read_text(encoding="utf-8")
    page = client.get("/changelog", params={"limit": 2000, "offset": path.count("\n") - 30}).json()
    first = by_month.body(by_month.older_files(by_month.CHANGELOG)[0].read_text(encoding="utf-8")).split("\n")[0]
    assert first in page["markdown"].split("\n") and page["next"]
    assert "# Changelog, 20" not in page["markdown"]


def test_no_change_is_listed_twice():
    """CHANGELOG.md merges by union, which keeps both copies of a line two branches carried; What's new shows each."""
    lines = by_month.whole(by_month.CHANGELOG).split("\n")
    seen, twice = set(), []
    for line in lines:
        if line.startswith("- ") and len(line) > 80:
            if line in seen:
                twice.append(line[:90])
            seen.add(line)
    assert not twice, f"run python scripts/by_month.py, which drops the second copy: {twice}"
