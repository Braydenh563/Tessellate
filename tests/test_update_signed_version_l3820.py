"""Source text: release.yml runs only on GitHub, so its signing line is read out of it and run here with a throwaway key.

An older genuine installer cannot be offered as the newest version (L-general-3820).

The release signature covered the file's SHA-256 only, so someone who could edit
the release listing could offer a signed 0.7.0 as 9.9.9 and it ran. The release
now signs the version, the file name and the hash together, and the updater
holds the offer to it. The old form lasts until `OLD_FORM_ENDS` and only for an
installer whose own (signed) version resource says the version offered."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import pytest
import yaml
from cryptography.hazmat.primitives import serialization

from tessellate import __version__
from tessellate.api import routes_update
from tessellate.core import update_verify
from tests.test_update_verify_1031 import _installer_bytes, _pair, _Response, _sign
from tests._wait import Patience

ROOT = Path(__file__).resolve().parents[1]
OLD, NEW, LATER = "0.7.0", "0.9.0", update_verify.OLD_FORM_ENDS
RELEASES = "https://github.com/Braydenh563/Tessellate/releases/download"


def _name(version: str) -> str:
    return f"Tessellate-Setup-{version}-windows-x86_64.exe"


def _manifest(private, version: str, data: bytes, name: str | None = None) -> bytes:
    return _signed(private, update_verify.manifest_payload(version, name or _name(version), hashlib.sha256(data).digest()))


def _signed(private, payload: bytes) -> bytes:
    return private.sign(update_verify.MANIFEST_CONTEXT + payload).hex().encode() + b"\n" + payload


def _refusal(tmp_path, public, *, file_version, offered, name=None, signature=None, manifest=None, installed="0.8.0", allow_older=False):
    path = tmp_path / (name or _name(offered))
    path.write_bytes(_installer_bytes(file_version))
    return update_verify.refusal(
        path, offered=offered, digest=None, signature=signature, manifest=manifest, installed=installed, allow_older=allow_older, keys=(public,)
    )


def test_a_release_signed_for_its_version_is_accepted(tmp_path):
    private, public = _pair()
    for version in (NEW, LATER, "0.9.0-beta.2"):
        manifest = _manifest(private, version, _installer_bytes(version))
        assert _refusal(tmp_path, public, file_version=version, offered=version, manifest=manifest) is None


@pytest.mark.parametrize("offered", ["9.9.9", NEW])
def test_an_older_installer_offered_as_a_newer_version_is_refused(tmp_path, offered):
    # The reviewer's probe, against every signature an old release can have.
    private, public = _pair()
    data = _installer_bytes(OLD)
    for manifest in (None, b"", _manifest(private, OLD, data)):
        reason = _refusal(tmp_path, public, file_version=OLD, offered=offered, signature=_sign(private, data), manifest=manifest)
        assert reason and reason.endswith("was not installed.")
    assert "0.7.0" in reason and offered in reason


def test_a_stripped_manifest_does_not_let_an_old_installer_through(tmp_path):
    # The old signature is genuine and below the end of the old form: what
    # refuses it is the version inside the signed file.
    private, public = _pair()
    old = _installer_bytes(OLD)
    assert "0.7.0" in _refusal(tmp_path, public, file_version=OLD, offered=NEW, signature=_sign(private, old))
    new = _installer_bytes(NEW)
    assert _refusal(tmp_path, public, file_version=NEW, offered=NEW, signature=_sign(private, new)) is None


def test_the_old_form_ends_at_its_version(tmp_path):
    private, public = _pair()
    for version in (LATER, "9.9.9"):
        signature = _sign(private, _installer_bytes(version))
        assert _refusal(tmp_path, public, file_version=version, offered=version, signature=signature) == update_verify.UNNAMED


def test_the_old_form_is_deleted_once_its_version_is_reached():
    assert update_verify.release_key(__version__) < update_verify.release_key(update_verify.OLD_FORM_ENDS), (
        "the change over is done: delete the old form's branch in core/update_verify.py (OLD_FORM_ENDS says what)"
    )


@pytest.mark.parametrize("inside", [b"", "ProductVersion\0\0not a version\0".encode("utf-16-le")])
def test_an_old_form_file_that_states_no_version_is_refused(tmp_path, inside):
    private, public = _pair()
    path = tmp_path / _name(NEW)
    path.write_bytes(b"MZ" + inside)
    signature = _sign(private, path.read_bytes())
    reason = update_verify.refusal(path, offered=NEW, digest=None, signature=signature, installed="0.8.0", keys=(public,))
    assert reason == update_verify.UNNAMED


def test_a_file_stating_two_versions_states_none(tmp_path):
    path = tmp_path / "x.exe"
    path.write_bytes(_installer_bytes(OLD) + _installer_bytes(NEW))
    assert update_verify.stated_version(path) is None


def test_a_renamed_file_is_refused(tmp_path):
    private, public = _pair()
    manifest = _manifest(private, NEW, _installer_bytes(NEW))
    renamed = _name(NEW).replace("x86_64", "arm64")
    assert _refusal(tmp_path, public, file_version=NEW, offered=NEW, name=renamed, manifest=manifest) == update_verify.WRONG_FILE


def test_a_manifest_for_other_bytes_is_refused(tmp_path):
    private, public = _pair()
    manifest = _manifest(private, NEW, b"another build")
    assert _refusal(tmp_path, public, file_version=NEW, offered=NEW, manifest=manifest) == update_verify.WRONG_FILE


@pytest.mark.parametrize("offered", ["0.8.0", OLD, "0.8.0-beta.1"])
def test_a_version_that_is_not_newer_is_refused_however_well_signed(tmp_path, offered):
    private, public = _pair()
    data = _installer_bytes(offered)
    for given in ({"manifest": _manifest(private, offered, data)}, {"signature": _sign(private, data)}):
        reason = _refusal(tmp_path, public, file_version=offered, offered=offered, **given)
        assert reason and "not newer" in reason


def _bad_manifests():
    private, public = _pair()
    data = _installer_bytes(NEW)
    good = _manifest(private, NEW, data)
    head, _, payload = good.partition(b"\n")
    fields = json.loads(payload)
    yield "empty", public, b""
    yield "no payload", public, head
    yield "not text", public, b"\xff" * 300
    yield "cut short", public, good[:-1]
    yield "a byte added", public, good + b"\n"
    yield "short signature", public, good[2:]
    yield "version edited", public, good.replace(b'"0.9.0"}', b'"9.9.9"}')
    yield "another key", _pair()[1], good
    #: Signed by the right key, but not the one spelling of a manifest.
    yield "spaced", public, _signed(private, json.dumps(fields, sort_keys=True).encode())
    yield "repeated key", public, _signed(private, payload[:-1] + b',"version":"0.9.0"}')
    yield "extra field", public, _signed(private, json.dumps({**fields, "z": "1"}, sort_keys=True, separators=(",", ":")).encode())
    yield "a list", public, _signed(private, b"[]")
    yield "a number", public, _signed(private, payload.replace(b'"0.9.0"}', b"9}"))
    yield "not a version", public, _signed(private, payload.replace(b'"0.9.0"}', b'"newest"}'))
    yield "short hash", public, _signed(private, payload.replace(fields["sha256"].encode(), b"abcd"))
    #: The old signature, over the bare hash, is no signature for a manifest.
    yield "old signature", public, _sign(private, data).hex().encode() + b"\n" + payload


@pytest.mark.parametrize("what, public, manifest", [pytest.param(*row, id=row[0]) for row in _bad_manifests()])
def test_a_malformed_manifest_is_a_refusal_not_a_crash_or_a_fall_back(tmp_path, what, public, manifest):
    assert _refusal(tmp_path, public, file_version=NEW, offered=NEW, manifest=manifest) == update_verify.UNSIGNED


# --- through the route ------------------------------------------------------


@pytest.fixture()
def windows(app_state, monkeypatch, tmp_path):
    """`offer(...)` publishes a listing; returns what was started and fetched."""
    routes_update.reset_for_tests()
    app_state.set_preference("update_check_enabled", True)
    app_state.set_preference("update_channel", "stable")
    monkeypatch.setattr(routes_update.sys, "platform", "win32")
    monkeypatch.setattr(routes_update.sys, "frozen", True, raising=False)
    monkeypatch.setattr(routes_update, "__version__", "0.8.0")
    monkeypatch.setattr(update_verify.refusal, "__kwdefaults__", {**update_verify.refusal.__kwdefaults__, "installed": "0.8.0"})
    #: As if these made-up releases could all open the notebook; the real limit has its own tests.
    monkeypatch.setattr(update_verify, "LAST_THAT_CANNOT_OPEN", "0.0.1")
    monkeypatch.setattr(routes_update.tempfile, "mkdtemp", lambda prefix="": str(tmp_path))
    launched, fetched = [], []
    monkeypatch.setattr(routes_update.subprocess, "Popen", lambda *a, **k: launched.append(a))
    #: The exit watcher ends without its real exit: nothing here waits for it.
    monkeypatch.setattr(routes_update, "_exit_once_launched", lambda *a: None)

    def offer(public, version, installer, *, sig=None, manifest=None, broken=()):
        files = {_name(version): installer, _name(version) + ".sig": sig, _name(version) + ".manifest": manifest}
        assets = [{"name": n, "browser_download_url": f"{RELEASES}/v{version}/{n}"} for n, body in files.items() if body is not None]
        release = {"tag_name": f"v{version}", "assets": assets}

        def fake_get(url, **kwargs):
            if urlsplit(url).hostname == "api.github.com":
                return _Response(release if url.endswith("latest") else [release])
            name = url.rsplit("/", 1)[-1]
            fetched.append(name)
            if name in broken:
                raise OSError("cut off")
            return _Response(content=files[name])

        monkeypatch.setattr(update_verify, "PUBLIC_KEYS", (public,))
        monkeypatch.setattr(routes_update.requests, "get", fake_get)
        return launched, fetched

    yield offer
    routes_update.reset_for_tests()


def _press(client, **params) -> dict:
    started = client.post("/update/apply", params=params)
    assert started.status_code == 200
    patience = Patience(5)
    while routes_update.current()["running"] and patience.left():
        time.sleep(0.02)
    return routes_update.current()


def test_the_app_installs_a_release_whose_manifest_names_it(client, windows):
    private, public = _pair()
    data = _installer_bytes("9.9.9")
    launched, _ = windows(public, "9.9.9", data, sig=_sign(private, data), manifest=_manifest(private, "9.9.9", data))
    assert _press(client)["outcome"] == "launched" and len(launched) == 1


def test_the_app_never_starts_an_old_installer_offered_as_new(client, windows):
    private, public = _pair()
    data = _installer_bytes(OLD)
    launched, _ = windows(public, NEW, data, sig=_sign(private, data))
    state = _press(client)
    assert launched == [] and state["outcome"] == "failed"
    assert "signed as version 0.7.0, not 0.9.0" in state["step"]


def test_a_listed_manifest_that_does_not_arrive_is_not_replaced_by_the_old_form(client, windows):
    private, public = _pair()
    data = _installer_bytes(NEW)
    launched, fetched = windows(
        public, NEW, data, sig=_sign(private, data), manifest=_manifest(private, NEW, data), broken=(_name(NEW) + ".manifest",)
    )
    assert _press(client)["outcome"] == "failed" and launched == []
    assert _name(NEW) + ".sig" not in fetched


@pytest.mark.parametrize("form", ["sig", "manifest"])
def test_an_older_release_picked_by_its_number_installs(client, windows, form):
    private, public = _pair()
    data = _installer_bytes(OLD)
    given = {"sig": _sign(private, data)} if form == "sig" else {"manifest": _manifest(private, OLD, data)}
    launched, _ = windows(public, OLD, data, **given)
    listed = client.get("/update/releases").json()
    assert [(r["tag"], r["older"]) for r in listed["releases"]] == [("v0.7.0", True)]
    assert _press(client, tag="v0.7.0", older=True)["outcome"] == "launched" and len(launched) == 1


@pytest.mark.parametrize("params", [{}, {"tag": "v0.9.0"}, {"tag": "v0.9.0", "older": True}])
def test_an_old_file_under_a_newer_number_is_refused_on_every_path(client, windows, params):
    private, public = _pair()
    data = _installer_bytes(OLD)
    for given in ({"sig": _sign(private, data)}, {"manifest": _manifest(private, OLD, data)}):
        launched, _ = windows(public, NEW, data, **given)
        state = _press(client, **params)
        assert launched == [] and "signed as version 0.7.0, not 0.9.0" in state["step"]


def test_an_older_number_picked_must_be_the_one_signed(client, windows):
    private, public = _pair()
    data = _installer_bytes("0.6.0")
    launched, _ = windows(public, OLD, data, sig=_sign(private, data))
    state = _press(client, tag="v0.7.0", older=True)
    assert launched == [] and "signed as version 0.6.0, not 0.7.0" in state["step"]


def test_a_beta_is_installed_by_its_tag(client, windows):
    # L-general-7050: the bar offered it and the route refused its tag.
    private, public = _pair()
    data = _installer_bytes("0.9.0-beta.1")
    launched, _ = windows(public, "0.9.0-beta.1", data, manifest=_manifest(private, "0.9.0-beta.1", data))
    assert _press(client, tag="v0.9.0-beta.1")["outcome"] == "launched" and len(launched) == 1


def test_nothing_older_installs_without_the_persons_own_choice(client, windows):
    private, public = _pair()
    data = _installer_bytes(OLD)
    _, fetched = windows(public, OLD, data, sig=_sign(private, data))
    #: `older` with no number picked is no choice either: the newest release is not the person's pick.
    for params in ({}, {"older": True}, {"tag": "v0.7.0"}):
        answer = client.post("/update/apply", params=params)
        assert answer.status_code == 409 and "0.7.0 is not newer than the 0.8.0 you have" in answer.json()["detail"]
    assert fetched == []


@pytest.mark.parametrize("version", ["0.7.0", "0.8.0"])
def test_a_release_that_cannot_open_the_notebook_is_not_installed(client, windows, monkeypatch, version):
    """0.7.0 and 0.8.0, run on a notebook this version had opened, stopped at the start: "no such column: ref_id"."""
    monkeypatch.setattr(update_verify, "LAST_THAT_CANNOT_OPEN", "0.8.0")
    monkeypatch.setattr(routes_update, "__version__", "0.8.1")
    private, public = _pair()
    data = _installer_bytes(version)
    _, fetched = windows(public, version, data, sig=_sign(private, data))
    said = f"Version {version} cannot open the notebook as this version keeps it, so it was not installed. Your notes are unchanged."
    listed = client.get("/update/releases").json()["releases"]
    assert [r["cannot_open"] for r in listed] == [said]
    answer = client.post("/update/apply", params={"tag": f"v{version}", "older": True})
    assert answer.status_code == 409 and answer.json()["detail"] == said
    assert fetched == []


def test_a_release_after_the_last_that_cannot_open_is_offered(client, windows, monkeypatch):
    monkeypatch.setattr(update_verify, "LAST_THAT_CANNOT_OPEN", "0.8.0")
    monkeypatch.setattr(routes_update, "__version__", "0.9.0")
    private, public = _pair()
    data = _installer_bytes("0.8.1")
    launched, _ = windows(public, "0.8.1", data, manifest=_manifest(private, "0.8.1", data))
    row = client.get("/update/releases").json()["releases"][0]
    assert row["older"] is True and row["cannot_open"] == ""
    assert _press(client, tag="v0.8.1", older=True)["outcome"] == "launched" and len(launched) == 1


#: "\u00b2" (a superscript two) is a digit to `str.isdigit` and not to `int`; `int` also refuses past 4,300 digits.
UNREADABLE = ["v0.9.0-\u00b2", "v\u0663.0.0", "v0.9", "v0.9.0\n", "nightly", "", None, 7, "v0.9.0-" + "9" * 5000, "v" + "9" * 5000 + ".0.0"]


def _listing(monkeypatch, tags, name=None):
    version = "9.9.9"
    name = name or _name(version)
    good = {"tag_name": f"v{version}", "assets": [{"name": name, "browser_download_url": f"{RELEASES}/v{version}/x.exe"}]}
    rows = [*({"tag_name": tag, "assets": good["assets"]} for tag in tags), "not a release", good]
    monkeypatch.setattr(routes_update.requests, "get", lambda url, **k: _Response(rows[0 if tags else -1] if url.endswith("latest") else rows))


def test_a_tag_that_does_not_parse_hides_no_other_release(client, windows, monkeypatch, app_state):
    _listing(monkeypatch, UNREADABLE)
    listed = client.get("/update/releases").json()["releases"]
    assert [r["tag"] for r in listed] == ["v9.9.9"]
    app_state.set_preference("update_beta", True)
    found = client.get("/update/check").json()
    assert (found["checked"], found["latest"], found["can_auto_apply"]) == (True, "9.9.9", True)


@pytest.mark.parametrize("tag", UNREADABLE)
def test_a_latest_release_that_does_not_parse_is_no_update(client, windows, monkeypatch, tag):
    _listing(monkeypatch, [tag])
    answer = client.get("/update/check")
    assert answer.status_code == 200 and answer.json()["checked"] is False
    pressed = client.post("/update/apply")
    assert pressed.status_code == 502


@pytest.mark.parametrize(
    "name",
    [
        "Tessellate-Setup-x\\..\\..\\evil.exe",
        "Tessellate-Setup-/../../evil.exe",
        "Tessellate-Setup-9.9.8-windows-x86_64.exe",
        "Tessellate-Setup-9.9.9.exe",
    ],
)
def test_only_the_installers_own_file_name_is_taken(client, windows, monkeypatch, name):
    _listing(monkeypatch, [], name)
    listed = client.get("/update/releases").json()["releases"]
    found = client.get("/update/check").json()
    pressed = client.post("/update/apply", params={"tag": "v9.9.9"})
    assert (listed, found["can_auto_apply"], pressed.status_code) == ([], False, 502)


def test_only_the_list_in_settings_says_older():
    """The page's own `applyUpdateNow`, run in node: what each caller asks the server for."""
    source = (ROOT / "frontend" / "js" / "update-dialogs.js").read_text(encoding="utf-8")
    at = source.index("async function applyUpdateNow(")
    lifted = source[at : source.index("\n}\n", at) + 3]
    script = lifted + """
      const asked = [];
      const apiJson = async (url) => { asked.push(url); throw new Error("stop"); };
      (async () => {
        await applyUpdateNow(null, null);
        await applyUpdateNow(null, "v0.9.0-beta.1");
        await applyUpdateNow(null, "v0.7.0", true);
        console.log(JSON.stringify(asked));
      })();"""
    ran = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(ran.stdout) == ["/update/apply", "/update/apply?tag=v0.9.0-beta.1", "/update/apply?tag=v0.7.0&older=true"]
    #: The bar and Settings' Update button give the tag and nothing after it.
    callers = source + (ROOT / "frontend" / "js" / "settings-controls.js").read_text(encoding="utf-8")
    assert callers.count("}, result.apply_tag)") == callers.count("}, checkForUpdate.last?.apply_tag)") == 1 and callers.count("}, tag, notNewer)") == 1
    assert callers.count("await applyUpdateNow(") == 3


# --- the release step -------------------------------------------------------


def _signer():
    spec = importlib.util.spec_from_file_location("sign_release", ROOT / "packaging" / "sign_release.py")
    signer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(signer)
    return signer


def _seed(private) -> str:
    raw = serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()
    return private.private_bytes(*raw).hex()


def _release_job_steps() -> list[dict]:
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8"))
    return workflow["jobs"]["build-windows-installer"]["steps"]


def test_the_release_step_signs_what_the_app_accepts(tmp_path, monkeypatch):
    """The workflow's own signing line, run with a throwaway key."""
    private, public = _pair()
    (tmp_path / "packaging").symlink_to(ROOT / "packaging")
    folder = tmp_path / "dist" / "installer"
    folder.mkdir(parents=True)
    installer = folder / _name(NEW)
    installer.write_bytes(_installer_bytes(NEW))
    step = next(s for s in _release_job_steps() if "sign_release.py" in s.get("run", ""))
    assert step["env"]["UPDATE_SIGNING_KEY"] == "${{ secrets.UPDATE_SIGNING_KEY }}"
    assert step["env"]["VERSION"] == "${{ needs.resolve-version.outputs.version }}"
    sign, check = step["run"].strip().splitlines()
    env = {**os.environ, "UPDATE_SIGNING_KEY": _seed(private), "VERSION": NEW, "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"}
    ran = subprocess.run(["bash", "-ec", sign], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert _seed(private) not in ran.stdout + ran.stderr
    manifest, old = (folder / (_name(NEW) + end) for end in (".manifest", ".sig"))
    accepted = {"offered": NEW, "digest": None, "installed": "0.8.0", "keys": (public,)}
    assert update_verify.refusal(installer, signature=None, manifest=manifest.read_bytes(), **accepted) is None
    assert update_verify.refusal(installer, signature=old.read_bytes(), **accepted) is None

    #: The check uses the pinned key, so a secret that is not its half stops the release.
    ran = subprocess.run(["bash", "-ec", check], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert ran.returncode == 1 and "does not verify under the key the app pins" in ran.stderr
    monkeypatch.setattr(update_verify, "PUBLIC_KEYS", (public,))
    asked = ["--check", "--version", NEW, str(installer)]
    assert _signer().main(asked) == 0
    manifest.write_bytes(_manifest(private, "0.9.1", installer.read_bytes()))
    assert _signer().main(asked) == 1
    manifest.unlink()
    assert _signer().main(asked) == 1


def test_a_version_the_updater_cannot_read_stops_before_the_release_is_made():
    """Source text: the workflow's own check, run in bash, and the same pattern the app reads versions with."""
    jobs = yaml.safe_load((ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8"))["jobs"]
    assert jobs["github-release"]["needs"] == "resolve-version"
    script = next(s["run"] for s in jobs["resolve-version"]["steps"] if s.get("id") == "resolve")
    line = next(part for part in script.splitlines() if part.strip().startswith("SHAPE="))
    assert line.strip() == f"SHAPE='^{update_verify.VERSION_RE.pattern}$'"
    test = script[script.index("SHAPE=") : script.index("CODE=")]
    for version, stops in (("0.8.1", False), ("0.9.0-beta.12", False), ("0.9", True), ("0.9.0_b", True), ("0.9.0-\u00b2", True)):
        ran = subprocess.run(["bash", "-c", test], env={"VERSION": version, "PATH": os.environ["PATH"]}, capture_output=True, text=True)
        assert (ran.returncode != 0) is stops, (version, ran.stdout)


def test_everything_signed_is_uploaded_after_it_is_checked():
    steps = _release_job_steps()
    sign = next(i for i, s in enumerate(steps) if "sign_release.py --check" in s.get("run", ""))
    upload = next(i for i, s in enumerate(steps) if "gh release upload" in s.get("run", ""))
    assert sign < upload
    for end in (".exe", ".exe.sig", ".exe.manifest"):
        assert f"dist/installer/Tessellate-Setup-*{end} " in steps[upload]["run"]


@pytest.mark.parametrize("seed, name, inside", [
    ("", NEW, NEW),
    ("not hex", NEW, NEW),
    ("ab" * 32, OLD, NEW),
    ("ab" * 32, NEW, OLD),
])
def test_the_release_stops_on_a_bad_key_or_the_wrong_installer(tmp_path, monkeypatch, capsys, seed, name, inside):
    installer = tmp_path / _name(name)
    installer.write_bytes(_installer_bytes(inside))
    monkeypatch.setenv("UPDATE_SIGNING_KEY", seed)
    assert _signer().main(["--version", NEW, str(installer)]) == 1
    assert list(tmp_path.iterdir()) == [installer]
    assert "::error::" in capsys.readouterr().err


def test_the_owners_key_is_pinned():
    assert update_verify.PUBLIC_KEYS and all(len(bytes.fromhex(k)) == 32 for k in update_verify.PUBLIC_KEYS)
