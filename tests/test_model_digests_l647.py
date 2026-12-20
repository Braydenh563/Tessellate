"""L-general-647: the digest a downloaded model had is kept, and a changed one is flagged."""

from __future__ import annotations

from tessellate.ai import model_digests


def test_a_downloaded_models_digest_is_kept_and_a_changed_one_is_flagged(tmp_path) -> None:
    path = tmp_path / "model_digests.json"
    listing = [{"name": "hf.co/x/y:Q4", "digest": "aaa"}, {"name": "llama3.2:latest", "digest": "bbb"}]
    assert model_digests.remember("hf.co/x/y:Q4", listing, path)
    assert model_digests.remember("llama3.2", listing, path)  # the catalogue name has no :latest
    assert not model_digests.remember("missing", listing, path)
    assert model_digests.annotate(listing, path) == listing
    moved = [{"name": "hf.co/x/y:Q4", "digest": "ccc"}, {"name": "other:1", "digest": "zzz"}]
    out = model_digests.annotate(moved, path)
    assert out[0]["digest_changed"] is True and "digest_changed" not in out[1]


def test_a_model_the_app_did_not_download_is_never_flagged(tmp_path) -> None:
    assert model_digests.annotate([{"name": "a:1", "digest": "q"}], tmp_path / "none.json") == [{"name": "a:1", "digest": "q"}]


def test_a_finished_download_records_and_a_failing_list_does_not_break_it(tmp_path, monkeypatch) -> None:
    kept = {}
    monkeypatch.setattr(model_digests, "remember", lambda name, models, path=None: kept.update({name: models}) or True)

    class Good:
        def list_models(self):
            return [{"name": "a:1", "digest": "d"}]

    class Bad:
        def list_models(self):
            raise RuntimeError("down")

    model_digests.remember_after_pull(Good(), "a:1")
    model_digests.remember_after_pull(Bad(), "a:1")
    assert list(kept) == ["a:1"]
