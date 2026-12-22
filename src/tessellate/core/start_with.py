"""Start with this computer (L-general-4744): the system's own way, off until asked.

A reminder rings only while the app runs, so it can start when the person signs in, with no window in the way. Each
system keeps such a list itself and shows it in its own settings, so the entry there is the setting: nothing is kept in
the preferences, where a backup restored on another computer would claim a start-up that computer never had.

- Windows: a shortcut in the Startup folder (`shell:startup`), made as the desktop one is; Task Manager's own off is read.
- macOS: a launch agent in ~/Library/LaunchAgents. Linux: an entry in ~/.config/autostart.

It runs the program that is running now, never start.sh or start.bat: those check for updates, and at sign-in the network
may not be up. Every function takes the home folder and the system, so the tests change nothing on the computer they run on.
"""

from __future__ import annotations

import importlib.util
import os
import plistlib
import subprocess
import sys
from pathlib import Path
from typing import Callable

from dotenv import dotenv_values

from tessellate.core import maintenance
from tessellate.core.maintenance import ROOT

#: What the entry adds to the command (`launcher_background.py` acts on it).
FLAG = "--in-background"
MAC_LABEL = "tessellate.start"
MAC_AGENT = f"{MAC_LABEL}.plist"
#: Where Task Manager and Windows' Settings write "off" for a Startup shortcut.
_APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder"


def has_tray(platform: str | None = None) -> bool:
    """A hidden window needs a tray icon to come back from; only Windows has one (`_run_desktop`)."""
    return (platform or sys.platform) == "win32" and all(importlib.util.find_spec(m) for m in ("webview", "pystray"))


def place(platform: str | None = None, home: Path | None = None) -> Path:
    """The one file that is the setting."""
    platform = platform or sys.platform
    own = home is None
    home = Path(home or Path.home())
    if platform == "win32":
        roaming = Path((own and os.environ.get("APPDATA")) or home / "AppData" / "Roaming")
        return roaming / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / maintenance.WINDOWS_LINK
    if platform == "darwin":
        return home / "Library" / "LaunchAgents" / MAC_AGENT
    config = Path((own and os.environ.get("XDG_CONFIG_HOME")) or home / ".config")
    return config / "autostart" / maintenance.LINUX_ENTRY


def _notebook_args(root: Path) -> list[str]:
    """The notebook's folder, when it was chosen for this run: a sign-in has none of the terminal's variables, and
    would open another, empty notebook. One set in `.env` is read from there again, so it is not frozen here."""
    chosen = os.environ.get("TESSELLATE_DATA_DIR")
    if not chosen or dotenv_values(root / ".env").get("TESSELLATE_DATA_DIR") == chosen:
        return []
    return ["--data-dir", str(Path(chosen).resolve())]


def command(platform: str | None = None, frozen: bool | None = None, root: Path = ROOT, program: str | None = None) -> list[str]:
    platform = platform or sys.platform
    frozen = maintenance.is_frozen() if frozen is None else frozen
    program = program or sys.executable
    if frozen:
        return [program, FLAG, *_notebook_args(root)]
    if platform == "win32" and Path(program).with_name("pythonw.exe").is_file():
        program = str(Path(program).with_name("pythonw.exe"))  # no console window
    return [program, "-m", "tessellate", FLAG, *_notebook_args(root)]


def _exec_quote(arg: str) -> str:
    """One argument of a desktop entry's Exec line, by its own quoting rules."""
    escaped = arg.replace("%", "%%")
    if not any(c in escaped for c in " \t\"'\\><~|&;$*?#()`"):
        return escaped
    for mark in ("\\", '"', "`", "$"):
        escaped = escaped.replace(mark, "\\" + mark)
    #: The file's own string escape comes on top of the quoting.
    return '"' + escaped.replace("\\", "\\\\") + '"'


def _write_linux(entry: Path, argv: list[str], root: Path) -> None:
    #: The menu entry with its own command, so the name, the icon and the words are written once.
    lines = maintenance._desktop_entry(root, " ".join(_exec_quote(a) for a in argv), _icon_root(root)).splitlines()
    entry.write_text("\n".join([*lines, "X-GNOME-Autostart-enabled=true", ""]), encoding="utf-8")


def _icon_root(root: Path) -> Path:
    return Path(getattr(sys, "_MEIPASS", root))


def _write_mac(entry: Path, argv: list[str], root: Path) -> None:
    entry.write_bytes(plistlib.dumps({
        "Label": MAC_LABEL, "ProgramArguments": argv, "WorkingDirectory": str(root), "RunAtLoad": True, "ProcessType": "Interactive",
    }))


def _write_windows(link: Path, argv: list[str], root: Path, frozen: bool, run) -> None:  # noqa: ANN001
    quote = maintenance._ps_quote
    script = (
        f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({quote(link)}); "
        f"$s.TargetPath={quote(argv[0])}; $s.Arguments={quote(subprocess.list2cmdline(argv[1:]))}; "
        f"$s.WorkingDirectory={quote(root)}; $s.IconLocation={quote(argv[0] if frozen else root / 'frontend' / 'icon.ico')}; "
        "$s.Description='Tessellate'; $s.Save()"
    )
    run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], capture_output=True, timeout=30, check=False)


class _Approved:
    """Windows' own word on a Startup shortcut, in the registry; nothing on the other systems."""

    def refused(self) -> bool:
        if sys.platform != "win32":
            return False
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _APPROVED) as key:
                value, _kind = winreg.QueryValueEx(key, maintenance.WINDOWS_LINK)
        except OSError:
            return False
        return bool(value) and bool(value[0] & 1)  # 02 on, 03 turned off there

    def forget(self) -> None:
        if sys.platform != "win32":
            return
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _APPROVED, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, maintenance.WINDOWS_LINK)
        except OSError:
            pass  # never turned off there


def is_on(*, platform: str | None = None, home: Path | None = None, approved: _Approved | None = None) -> bool:
    platform = platform or sys.platform
    entry = place(platform, home)
    if not entry.is_file():
        return False
    if platform == "win32":
        return not (approved or _Approved()).refused()
    if platform == "darwin":
        return True
    #: Turned off in the desktop's own start-up list, which keeps the file and marks it.
    words = entry.read_text(encoding="utf-8", errors="replace").lower().replace(" ", "").splitlines()
    return "hidden=true" not in words and "x-gnome-autostart-enabled=false" not in words


def set_on(
    on: bool,
    *,
    platform: str | None = None,
    home: Path | None = None,
    frozen: bool | None = None,
    root: Path = ROOT,
    program: str | None = None,
    run: Callable = subprocess.run,
    approved: _Approved | None = None,
) -> bool:
    """Write or remove the entry, and say how it stands now. Raises the OSError the file system gave, or
    `maintenance.ShortcutError` when Windows made no shortcut. Nothing is started or stopped now."""
    platform = platform or sys.platform
    frozen = maintenance.is_frozen() if frozen is None else frozen
    entry = place(platform, home)
    if not on:
        entry.unlink(missing_ok=True)
        return False
    argv = command(platform, frozen, root, program)
    base = Path(argv[0]).parent if frozen else root
    entry.parent.mkdir(parents=True, exist_ok=True)
    if platform == "win32":
        _write_windows(entry, argv, base, frozen, run)
        if not entry.is_file():
            raise maintenance.ShortcutError("not-started")
        (approved or _Approved()).forget()
    elif platform == "darwin":
        _write_mac(entry, argv, base)
    else:
        _write_linux(entry, argv, base)
    return True
