"""The changelog's pages lose no release heading where one month's file ends and the next begins."""

from __future__ import annotations


def test_a_window_that_runs_to_a_months_end_keeps_the_next_months_heading(client, monkeypatch, tmp_path):
    """The window ends at the next entry; when the month ran out first, the next release's own heading was dropped."""
    import tessellate.api.app as app_module

    (tmp_path / "docs" / "changelog").mkdir(parents=True)
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\n## [2] - 2026-12-01\n- One line\n  and its second\n  and its third\n", encoding="utf-8")
    (tmp_path / "docs" / "changelog" / "2026-11.md").write_text("# November\n\n## [1] - 2026-11-01\n- The first\n", encoding="utf-8")
    monkeypatch.setattr(app_module, "BUNDLE_ROOT", tmp_path)
    whole = client.get("/changelog", params={"limit": 0}).json()["markdown"]
    for limit in range(1, 12):
        seen, at = [], 0
        while at is not None:
            page = client.get("/changelog", params={"limit": limit, "offset": at}).json()
            seen.append(page["markdown"])
            at = page["next"]
        assert "\n".join(seen) == whole, limit
