"""Source text: the release workflow cannot be run from a test, so its lines are read; the rest here runs.

The updater refuses an older genuine installer offered as the newest (L-general-3820).

The first signature covers the installer's hash alone, so anyone who could edit the
release listing could offer the owner's own, signed 0.3 installer as 9.9 and it ran.
The second signature covers the version and the hash together, and the app checks it
against the version the listing names."""

from __future__ import annotations

import hashlib
import importlib.util
import time
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tessellate import __version__
from tessellate.api import routes_update
from tessellate.core import update_verify
from tests._wait import Patience

ROOT = Path(__file__).resolve().parents[1]
OLD = b"MZ-the-genuine-0.3-installer"
NEW = b"MZ-the-genuine-9.9-installer"
RAW = serialization.Encoding.Raw


UP_TO = update_verify.HASH_ONLY_UP_TO


@pytest.fixture(autouse=True)
def _the_one_release_that_takes_both(monkeypatch):
    # The rules on each side of the constant, whatever it says today.
    monkeypatch.setattr(update_verify, "HASH_ONLY_UP_TO", "0.9.0")
    monkeypatch.setattr(routes_update, "__version__", "0.8.0")


@pytest.fixture()
def key():
    private = Ed25519PrivateKey.generate()
    return private, private.public_key().public_bytes(RAW, serialization.PublicFormat.Raw).hex()


def _hash(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def _old_form(private, data):
    return private.sign(_hash(data))


def _new_form(private, version, data):
    return private.sign(update_verify.versioned_message(version, _hash(data)))


def _file(tmp_path, data):
    path = tmp_path / "Tessellate-Setup.exe"
    path.write_bytes(data)
    return path


def _refusal(tmp_path, key, data, version, *, old=None, new=None):
    return update_verify.refusal(
        _file(tmp_path, data), digest=None, signature=old, keys=(key[1],), version=version, version_signature=new
    )


def test_an_older_genuine_installer_offered_as_the_newest_is_refused(tmp_path, key):
    old, new = _old_form(key[0], OLD), _new_form(key[0], "0.3.0", OLD)
    assert _refusal(tmp_path, key, OLD, "9.9.9", old=old, new=new) == update_verify.WRONG_VERSION
    # The new signature left out of the listing does not bring the old one back.
    assert _refusal(tmp_path, key, OLD, "9.9.9", old=old) == update_verify.WRONG_VERSION
    assert _refusal(tmp_path, key, OLD, "0.3.0", old=old, new=new) is None


def test_the_version_signature_alone_is_enough_and_it_covers_the_bytes_too(tmp_path, key):
    new = _new_form(key[0], "9.9.9", NEW)
    assert _refusal(tmp_path, key, NEW, "9.9.9", new=new) is None
    assert _refusal(tmp_path, key, OLD, "9.9.9", new=new)
    stranger = Ed25519PrivateKey.generate()
    assert _refusal(tmp_path, key, NEW, "9.9.9", new=_new_form(stranger, "9.9.9", NEW))


def test_a_version_signature_that_is_there_and_wrong_is_never_rescued_by_the_old_form(tmp_path, key):
    last = update_verify.HASH_ONLY_UP_TO
    assert _refusal(tmp_path, key, OLD, last, old=_old_form(key[0], OLD), new=_new_form(key[0], "0.3.0", OLD))
    assert _refusal(tmp_path, key, OLD, last, old=_old_form(key[0], OLD), new=b"")


def test_the_old_form_is_accepted_up_to_one_release_and_no_further(tmp_path, key):
    old = _old_form(key[0], NEW)
    for version in ("0.7.0", "0.8.0", update_verify.HASH_ONLY_UP_TO):
        assert _refusal(tmp_path, key, NEW, version, old=old) is None, version
    major, minor, patch = (int(p) for p in update_verify.HASH_ONLY_UP_TO.split("."))
    for version in (f"{major}.{minor}.{patch + 1}", f"{major}.{minor + 1}.0", "10.0.0"):
        assert _refusal(tmp_path, key, NEW, version, old=old) == update_verify.WRONG_VERSION, version


def test_the_old_form_is_ended_when_its_one_release_is_over():
    # The owner's rule is both forms for one release, then only the new. This goes red
    # at the version after it; docs/RELEASING.md, "Ending the old signature", is the fix.
    assert UP_TO is None or update_verify.release_key(__version__) <= update_verify.release_key(UP_TO)


def test_the_old_form_ends_with_one_constant(tmp_path, key, monkeypatch):
    monkeypatch.setattr(update_verify, "HASH_ONLY_UP_TO", None)
    old = _old_form(key[0], NEW)
    assert _refusal(tmp_path, key, NEW, "0.8.0", old=old) == update_verify.WRONG_VERSION
    assert _refusal(tmp_path, key, NEW, "0.8.0", old=old, new=_new_form(key[0], "0.8.0", NEW)) is None


@pytest.mark.parametrize("version", [None, "", "v0.8.0", "0.8", "0.8.0\n", "0.8.0 ", "٠.٨.٠", "latest", 8])
def test_a_version_that_is_not_plainly_one_is_refused(tmp_path, key, version):
    assert _refusal(tmp_path, key, NEW, version, old=_old_form(key[0], NEW))


def test_the_two_forms_can_never_stand_in_for_each_other(tmp_path, key):
    old, new = _old_form(key[0], NEW), _new_form(key[0], "0.8.0", NEW)
    assert _refusal(tmp_path, key, NEW, "0.8.0", old=new)
    assert _refusal(tmp_path, key, NEW, "0.8.0", old=old, new=old)
    assert update_verify.versioned_message("1.2.3", _hash(NEW)) != update_verify.versioned_message("1.2.30", _hash(NEW))


# --- the release step writes what the app reads ----------------------------


def _signer():
    spec = importlib.util.spec_from_file_location("sign_release", ROOT / "packaging" / "sign_release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _seed(private) -> str:
    return private.private_bytes(RAW, serialization.PrivateFormat.Raw, serialization.NoEncryption()).hex()


def test_the_release_step_writes_both_forms_and_the_app_takes_each(tmp_path, key, monkeypatch):
    signer = _signer()
    exe = _file(tmp_path, NEW)
    monkeypatch.setenv("UPDATE_SIGNING_KEY", _seed(key[0]))
    monkeypatch.setattr(signer, "pinned_keys", lambda: (key[1],))
    assert signer.main(["--version", "0.9.0", str(exe)]) == 0
    old = exe.with_name(exe.name + ".sig").read_bytes()
    new = exe.with_name(exe.name + ".vsig").read_bytes()
    # What 0.7.0 and 0.8.0 check, unchanged: 64 raw bytes over the hash.
    assert len(old) == 64
    key[0].public_key().verify(old, _hash(NEW))
    assert _refusal(tmp_path, key, NEW, "0.9.0", new=new) is None
    assert _refusal(tmp_path, key, NEW, "0.9.1", old=old, new=new)


def test_the_release_stops_when_the_app_would_refuse_what_it_signed(tmp_path, key, monkeypatch, capsys):
    # The secret and the pinned key parted: every install would refuse the update.
    signer = _signer()
    exe = _file(tmp_path, NEW)
    monkeypatch.setenv("UPDATE_SIGNING_KEY", _seed(key[0]))
    assert signer.main(["--version", "0.9.0", str(exe)]) == 1
    assert "refuse" in capsys.readouterr().err
    assert signer.main([str(exe)]) == 1, "a release signed with no version is refused"
    assert signer.main(["--version", "v0.9.0", str(exe)]) == 1


def test_a_downloaded_release_can_be_checked_without_the_secret(tmp_path, key, monkeypatch):
    signer = _signer()
    exe = _file(tmp_path, NEW)
    monkeypatch.setattr(signer, "pinned_keys", lambda: (key[1],))
    monkeypatch.setenv("UPDATE_SIGNING_KEY", _seed(key[0]))
    assert signer.main(["--version", "0.9.0", str(exe)]) == 0
    monkeypatch.delenv("UPDATE_SIGNING_KEY")
    assert signer.main(["--check", "--version", "0.9.0", str(exe)]) == 0
    assert signer.main(["--check", "--version", "9.9.9", str(exe)]) == 1
    exe.with_name(exe.name + ".vsig").unlink()
    assert signer.main(["--check", "--version", "0.9.0", str(exe)]) == 1, "the check wants both forms"


def test_the_workflow_signs_the_version_uploads_it_and_can_make_a_trial():
    """Source text: the workflow cannot be run from a test."""
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert 'packaging/sign_release.py --version "$VERSION" dist/installer/Tessellate-Setup-*.exe' in release
    assert "dist/installer/Tessellate-Setup-*.exe.vsig" in release
    assert "--prerelease --latest=false" in release


# --- through the route ------------------------------------------------------


class _Response:
    status_code, is_redirect, is_permanent_redirect = 200, False, False

    def __init__(self, body=None, content=b""):
        self._body, self._content = body, content
        self.headers = {"Content-Length": str(len(content))}

    def raise_for_status(self):
        pass

    def json(self):
        return self._body

    def iter_content(self, chunk_size=None):
        yield self._content

    def close(self):
        pass


def _press(client, app_state, monkeypatch, tmp_path, key, *, tag, served, files, ask=None):
    """Press Update with a listing that offers `served` as `tag`, with these signature files."""
    routes_update.reset_for_tests()
    app_state.set_preference("update_check_enabled", True)
    monkeypatch.setattr(routes_update.sys, "platform", "win32")
    monkeypatch.setattr(routes_update.sys, "frozen", True, raising=False)
    monkeypatch.setattr(update_verify, "PUBLIC_KEYS", (key[1],))
    name = f"Tessellate-Setup-{tag[1:]}-windows-x86_64.exe"
    base = f"https://github.com/Braydenh563/Tessellate/releases/download/{tag}/{name}"
    contents = {base: served, **{base + suffix: data for suffix, data in files.items()}}
    assets = [{"name": url.rsplit("/", 1)[1], "browser_download_url": url, "size": len(data)} for url, data in contents.items()]
    assets[0]["digest"] = "sha256:" + _hash(served).hex()
    release = {"tag_name": tag, "assets": assets}

    def fake_get(url, **kwargs):
        if url in contents:
            return _Response(content=contents[url])
        return _Response(release if url.endswith("/latest") else [release])

    launched, exits = [], []
    monkeypatch.setattr(routes_update.requests, "get", fake_get)
    monkeypatch.setattr(routes_update.subprocess, "Popen", lambda *a, **k: launched.append(a))
    monkeypatch.setattr(routes_update.tempfile, "mkdtemp", lambda prefix="": str(tmp_path))
    monkeypatch.setattr(routes_update, "EXIT_DELAY_SECONDS", 0)
    monkeypatch.setattr(routes_update.os, "_exit", lambda code: exits.append(code))
    answer = client.post("/update/apply" + (f"?tag={ask}" if ask else ""))
    patience = Patience(5)
    while routes_update.current()["running"] and patience.left():
        time.sleep(0.02)
    while routes_update.current()["outcome"] == "launched" and not exits and patience.left():
        time.sleep(0.02)
    return answer, launched, routes_update.current()


def test_the_old_installer_offered_as_the_newest_is_never_started(client, app_state, monkeypatch, tmp_path, key):
    genuine = {".sig": _old_form(key[0], OLD), ".vsig": _new_form(key[0], "0.3.0", OLD)}
    for files in (genuine, {".sig": genuine[".sig"]}):
        _, launched, state = _press(client, app_state, monkeypatch, tmp_path, key, tag="v9.9.9", served=OLD, files=files)
        assert launched == [] and state["outcome"] == "failed"
        assert "older" in state["step"]
        assert not list(tmp_path.glob("*.exe"))


def test_the_real_newest_is_started(client, app_state, monkeypatch, tmp_path, key):
    files = {".sig": _old_form(key[0], NEW), ".vsig": _new_form(key[0], "9.9.9", NEW)}
    _, launched, state = _press(client, app_state, monkeypatch, tmp_path, key, tag="v9.9.9", served=NEW, files=files)
    assert len(launched) == 1 and state["outcome"] == "launched"


def test_update_never_goes_back_but_a_version_picked_by_name_may(client, app_state, monkeypatch, tmp_path, key):
    # The listing says honestly that its newest is an older one: Update is not a way back.
    files = {".sig": _old_form(key[0], OLD)}
    answer, launched, _ = _press(client, app_state, monkeypatch, tmp_path, key, tag="v0.3.0", served=OLD, files=files)
    assert answer.status_code == 409 and launched == []
    answer, launched, state = _press(
        client, app_state, monkeypatch, tmp_path, key, tag="v0.3.0", served=OLD, files=files, ask="v0.3.0"
    )
    assert answer.status_code == 200 and len(launched) == 1 and state["outcome"] == "launched"


def test_a_version_signature_that_cannot_be_fetched_refuses(client, app_state, monkeypatch, tmp_path, key):
    # Listed and unreadable is not the same as absent, or blocking one file would be the way round.
    files = {".sig": _old_form(key[0], NEW), ".vsig": b"x" * 2000}
    _, launched, state = _press(client, app_state, monkeypatch, tmp_path, key, tag="v0.8.0", served=NEW, files=files, ask="v0.8.0")
    assert launched == [] and state["outcome"] == "failed"
