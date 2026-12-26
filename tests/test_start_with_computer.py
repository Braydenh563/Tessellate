"""Source text: only the Settings row and the offer are read; every start-up entry is written and checked for real.

Start with this computer (L-general-4744): each system's own start-up entry, written under a scratch home; nothing
here changes the computer the tests run on, and the Windows registry is a stand-in."""

from __future__ import annotations

import configparser
import plistlib
import sys
from pathlib import Path

import pytest

from tessellate import __main__ as launcher
from tessellate import launcher_background, launcher_relaunch
from tessellate.core import maintenance, start_with

ROOT = Path(__file__).resolve().parents[1]


class Registry:
    def __init__(self, off=False):
        self.off = off

    def refused(self):
        return self.off

    def forget(self):
        self.off = False


@pytest.fixture(autouse=True)
def _no_chosen_notebook(monkeypatch):
    monkeypatch.delenv("TESSELLATE_DATA_DIR", raising=False)


def _fake_powershell(calls):
    def run(args, **_kwargs):
        calls.append(args[-1])
        Path(args[-1].split("CreateShortcut('")[1].split("')")[0]).write_text("lnk", encoding="utf-8")

    return run


def test_it_is_off_until_asked_and_off_again_leaves_nothing(tmp_path):
    for platform in ("linux", "darwin", "win32"):
        kw = {"platform": platform, "home": tmp_path / platform, "approved": Registry()}
        assert start_with.is_on(**kw) is False
        assert start_with.set_on(True, frozen=False, root=Path("/opt/c"), program="/opt/c/.venv/bin/python", run=_fake_powershell([]), **kw)
        assert start_with.is_on(**kw) is True
        assert start_with.set_on(False, **kw) is False
        assert start_with.is_on(**kw) is False and not start_with.place(platform, tmp_path / platform).exists()


def test_linux_writes_an_autostart_entry_that_runs_this_python_and_no_window(tmp_path):
    start_with.set_on(True, platform="linux", home=tmp_path, frozen=False, root=Path("/opt/my notes"), program="/opt/my notes/.venv/bin/python")
    parsed = configparser.RawConfigParser()
    parsed.optionxform = str
    parsed.read(tmp_path / ".config" / "autostart" / maintenance.LINUX_ENTRY, encoding="utf-8")
    entry = parsed["Desktop Entry"]
    assert entry["Exec"] == '"/opt/my notes/.venv/bin/python" -m tessellate --in-background'
    assert entry["Path"] == "/opt/my notes" and entry["Terminal"] == "false"


def test_an_entry_the_desktop_turned_off_reads_as_off(tmp_path):
    kw = {"platform": "linux", "home": tmp_path}
    start_with.set_on(True, **kw)
    entry = start_with.place(**kw)
    entry.write_text(entry.read_text(encoding="utf-8").replace("enabled=true", "enabled=false"), encoding="utf-8")
    assert start_with.is_on(**kw) is False
    assert start_with.set_on(True, **kw) and start_with.is_on(**kw)


def test_mac_writes_a_launch_agent(tmp_path):
    start_with.set_on(True, platform="darwin", home=tmp_path, frozen=True, program="/Applications/T/Tessellate")
    agent = plistlib.loads((tmp_path / "Library" / "LaunchAgents" / start_with.MAC_AGENT).read_bytes())
    assert agent["ProgramArguments"] == ["/Applications/T/Tessellate", "--in-background"]
    assert agent["RunAtLoad"] is True and "KeepAlive" not in agent, "Quit must stay quit"


def test_windows_makes_a_startup_shortcut_and_reads_task_managers_off(tmp_path):
    calls, registry = [], Registry(off=True)
    kw = {"platform": "win32", "home": tmp_path, "approved": registry}
    start_with.set_on(True, frozen=True, program="C:/Apps/O'Brien/Tessellate.exe", run=_fake_powershell(calls), **kw)
    assert "O''Brien" in calls[0] and "$s.Arguments='--in-background'" in calls[0]
    assert "Startup" in str(start_with.place("win32", tmp_path)) and start_with.is_on(**kw), "asked for here wins"
    registry.off = True
    assert start_with.is_on(**kw) is False


def test_windows_that_made_no_shortcut_says_so(tmp_path):
    with pytest.raises(maintenance.ShortcutError, match="not-started"):
        start_with.set_on(True, platform="win32", home=tmp_path, frozen=False, run=lambda *a, **k: None, approved=Registry())


def test_a_notebook_chosen_for_this_run_is_named_and_one_in_dotenv_is_not(tmp_path, monkeypatch):
    chosen = str(tmp_path / "notes")
    monkeypatch.setenv("TESSELLATE_DATA_DIR", chosen)
    assert start_with.command("linux", False, tmp_path, "py")[-2:] == ["--data-dir", str(Path(chosen).resolve())]
    (tmp_path / ".env").write_text(f"TESSELLATE_DATA_DIR={chosen}\n", encoding="utf-8")
    assert start_with.command("linux", False, tmp_path, "py")[-1] == start_with.FLAG


def test_the_switch_writes_the_entry_and_the_page_reads_it_back(client, tmp_path, monkeypatch):
    real = start_with.place
    monkeypatch.setattr(start_with, "place", lambda platform=None, home=None: real(platform, home or tmp_path))
    if sys.platform == "win32":
        pytest.skip("PowerShell makes the shortcut there; the parts above cover it")
    first = client.get("/system/maintenance").json()
    assert first["start_with"] is False
    for on in (True, False):
        said = client.post("/system/start-with-computer", json={"on": on}).json()
        read = client.get("/system/maintenance").json()
        assert said == {"start_with": on} and read["start_with"] is on
    (tmp_path / ".config").mkdir(exist_ok=True)

    def refuse(_on):
        raise PermissionError("/home/someone: denied")

    monkeypatch.setattr(start_with, "set_on", refuse)
    refused = client.post("/system/start-with-computer", json={"on": True})
    assert refused.status_code == 500 and "/home/someone" not in refused.json()["detail"]


# --- the start itself ---------------------------------------------------------


@pytest.fixture
def started(monkeypatch, tmp_path):
    did = []
    monkeypatch.setattr(launcher, "_close_bootloader_splash", lambda: None)
    monkeypatch.setattr(launcher, "_existing_instance", lambda: ("none", None))
    monkeypatch.setattr(launcher, "_claim_notebook", lambda: did.append("claimed"))
    monkeypatch.setattr(launcher, "_run_server", lambda: did.append("served"))
    monkeypatch.setattr(launcher, "_run_desktop", lambda **kw: did.append(kw))

    def leave():  # the real one ends the process
        did.append("left")
        raise SystemExit(0)

    monkeypatch.setattr(launcher, "_leave", leave)
    monkeypatch.setattr("tessellate.core.instance_lock.release", lambda: did.append("released"))
    monkeypatch.setattr("tessellate.core.reminder_notifier.start", lambda *a, **k: did.append("announcing"))
    monkeypatch.setattr("webbrowser.open", lambda url: did.append(url))
    return did


def test_without_a_tray_only_the_app_runs_and_it_announces_reminders_itself(started, monkeypatch):
    monkeypatch.setattr(start_with, "has_tray", lambda: False)
    monkeypatch.setattr(sys, "argv", ["tessellate", "--in-background"])
    launcher.main()
    assert started == ["claimed", "announcing", "served", "released"], "no window and no browser tab"


def test_with_a_tray_the_window_is_made_hidden(started, monkeypatch):
    monkeypatch.setattr(start_with, "has_tray", lambda: True)
    with pytest.raises(SystemExit):
        launcher._run_in_background()
    assert started == [{"hidden_relaunch": True, "background": True}, "left"], "the process ends with its window"


def test_one_already_running_is_left_alone(started, monkeypatch):
    monkeypatch.setattr(launcher, "_existing_instance", lambda: ("live", object()))
    launcher._run_in_background()
    assert started == []


def test_a_hidden_window_does_not_come_forward_when_the_app_is_ready():
    assert not launcher_background.window_shown(type("W", (), {"hidden": True})())
    assert launcher_background.window_shown(object())


def test_a_restart_somebody_asked_for_has_its_window(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["tessellate", "--in-background"])
    monkeypatch.setattr(launcher_relaunch, "_launcher_bat", lambda: None)
    assert "--in-background" in launcher_relaunch._relaunch_argv()
    monkeypatch.setattr(sys, "platform", "win32")
    assert "--desktop" in launcher_relaunch._relaunch_argv() and "--in-background" not in launcher_relaunch._relaunch_argv()


def test_the_uninstallers_take_the_entry_out():
    """An entry left behind runs a program that is gone at every sign-in."""
    shell = (ROOT / "uninstall.sh").read_text(encoding="utf-8")
    assert f"autostart/{maintenance.LINUX_ENTRY}" in shell and f"LaunchAgents/{start_with.MAC_AGENT}" in shell
    batch = (ROOT / "uninstall.bat").read_text(encoding="utf-8", errors="replace")
    assert rf"Programs\Startup\{maintenance.WINDOWS_LINK}" in batch
    installer = (ROOT / "packaging" / "windows" / "installer.iss").read_text(encoding="utf-8")
    assert r"{userstartup}\{#MyAppName}.lnk" in installer
