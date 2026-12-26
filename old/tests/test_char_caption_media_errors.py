"""Characterisation of routes_files.caption_media's refusals and no-ops (complexity seed L-world-class-916); the
hand-typed and model paths are pinned by test_media_api and test_files_describe."""

from __future__ import annotations

from tessellate.api import routes_files
from tessellate.core import deps


def _upload(client, name, blob, mime):
    return client.post("/media/upload", files={"file": (name, blob, mime)}).json()["id"]


class _Down:
    def is_running(self):
        return False


class _NoVision:
    def is_running(self):
        return True


class _Models:
    def resolve_vision_model(self, ollama):
        return ""

    def utility_model(self):
        return "u"


def test_a_picture_with_the_model_off_is_409(ai_client, monkeypatch):
    monkeypatch.setattr(deps, "get_ollama", _Down)
    pid = _upload(ai_client, "shot.png", b"\x89PNG\r\n\x1a\n", "image/png")
    got = ai_client.post(f"/media/{pid}/caption")
    assert (got.status_code, got.json()["detail"]) == (409, "The AI model isn't running.")


def test_a_picture_with_no_vision_model_is_409(ai_client, monkeypatch):
    monkeypatch.setattr(deps, "get_ollama", _NoVision)
    monkeypatch.setattr(deps, "get_model_manager", _Models)
    pid = _upload(ai_client, "shot.png", b"\x89PNG\r\n\x1a\n", "image/png")
    got = ai_client.post(f"/media/{pid}/caption")
    assert got.status_code == 409 and got.json()["detail"].startswith("No installed model can read images.")


def test_a_document_with_the_model_off_is_409(ai_client, monkeypatch):
    monkeypatch.setattr(deps, "get_ollama", _Down)
    did = _upload(ai_client, "a.pdf", b"%PDF-1.4\n" + b"0" * 64, "application/pdf")
    got = ai_client.post(f"/media/{did}/caption")
    assert (got.status_code, got.json()["detail"]) == (409, "The AI model isn't running.")


def test_a_document_with_no_readable_text_is_415(ai_client, monkeypatch):
    monkeypatch.setattr(deps, "get_ollama", _NoVision)
    monkeypatch.setattr(deps, "get_model_manager", _Models)
    monkeypatch.setattr(routes_files, "_extracted_text", lambda path: "")
    did = _upload(ai_client, "a.pdf", b"%PDF-1.4\n" + b"0" * 64, "application/pdf")
    got = ai_client.post(f"/media/{did}/caption")
    assert (got.status_code, got.json()["detail"]) == (415, "There is no readable text in this file to describe.")


def test_a_document_that_has_a_caption_is_left_alone_unless_forced(ai_client, monkeypatch):
    did = _upload(ai_client, "a.pdf", b"%PDF-1.4\n" + b"0" * 64, "application/pdf")
    ai_client.post(f"/media/{did}/caption", json={"text": "mine"})
    monkeypatch.setattr(deps, "get_ollama", _Down)
    got = ai_client.post(f"/media/{did}/caption")
    assert got.status_code == 200 and got.json()["caption"] == "mine"
    forced = ai_client.post(f"/media/{did}/caption", json={"force": True})
    assert forced.status_code == 409
