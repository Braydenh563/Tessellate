"""Acts on the computer itself are taken only from the computer itself.

The owner, 2026-10-11, from an iPhone over the LAN: "I pressed open file
location for the support bundle on my phone and it opened up file explorer
on my computer which is cool but worried me a bit. I need maximum trust,
proper safe connection, proper security for the lan and open connection".

A device on the network signs in with the password and reads and writes
the notebook; it never makes this computer open a window, restart or quit
the app, install or run software, read a folder of this computer's files,
point the app at another model server, or replace the whole notebook from
a backup. Those wait for someone at this computer.
"""

from __future__ import annotations

import ipaddress
import os
import re
import socket
import sys
from pathlib import Path
from typing import TypeVar
from urllib.parse import urlsplit

from fastapi import HTTPException, Request

from tessellate.core import deps, netbind

Said = TypeVar("Said")

#: The owner, 2026-10-11: "Shouldn't the notice be ... action denied on
#: this device??" It names the device, not the computer, because the phone
#: is where it is read; downloads are not refused (an export saves on the
#: device that asked), so the wording does not mention them.
REFUSAL = "Not available on this device. Do it on the computer Tessellate runs on."


#: Set by the shipped compose.yaml, whose port is published on the host's loopback only (docs/DOCKER.md).
PUBLISHED_ENV = "TESSELLATE_PUBLISHED_ON_LOOPBACK"
_HOST_NAMES = frozenset({"localhost", "127.0.0.1", "::1"})


def read_gateway(table: Path) -> str:
    """The IPv4 default gateway in a Linux route table, "" when there is none."""
    try:
        for line in table.read_text(encoding="ascii").splitlines()[1:]:
            fields = line.split()
            if len(fields) > 2 and fields[1] == "00000000":
                return socket.inet_ntoa(int(fields[2], 16).to_bytes(4, "little"))
    except (OSError, ValueError, OverflowError):
        pass
    return ""


def default_gateway() -> str:
    return read_gateway(Path("/proc/net/route"))


def in_a_container() -> bool:
    return Path("/.dockerenv").exists() or Path("/run/.containerenv").exists()


def _named(url: str) -> str:
    """The host a `Host` or `Origin` value names, without its port."""
    try:
        return urlsplit(url).hostname or ""
    except ValueError:
        return ""


def _is_docker_host(request: Request, peer: str) -> bool:
    """In the Docker setup the host's own browser arrives from the container's gateway, not from loopback
    (L-general-7807). Only that one address, only for a port published on the host's loopback, and only when
    the browser named this computer: a page re-pointed at it, or the port republished to the network, is not
    let in by its `Host`. Outside a container the gateway is the router, and a named proxy brings other
    people's requests through this address, so both turn the trust off. What is left: forging `Host` after a
    republish on 0.0.0.0, or through a proxy on the host that names nothing (docs/DOCKER.md)."""
    if os.environ.get(PUBLISHED_ENV) != "1" or netbind.extra_allowed_hosts() or not in_a_container() or not peer or peer != default_gateway():
        return False
    origin = request.headers.get("origin")
    if origin is not None and _named(origin) not in _HOST_NAMES:
        return False
    return _named("//" + request.headers.get("host", "")) in _HOST_NAMES


def is_another_device(request: Request) -> bool:
    """A connection from anywhere but this machine. A real socket always has
    an IP; a test transport's placeholder name ("testclient") is local."""
    host = ((request.client.host if request.client else "") or "").split("%", 1)[0]
    if any(name in request.headers for name in netbind.FORWARDING_HEADERS):
        return True
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return not netbind.is_loopback(host) and not _is_docker_host(request, host)


def is_docker_host(request: Request) -> bool:
    """`_is_docker_host` for the guards that are stricter than `is_another_device`."""
    if any(name in request.headers for name in netbind.FORWARDING_HEADERS):
        return False
    return _is_docker_host(request, request.client.host if request.client else "")


def this_computer_only(request: Request) -> None:
    """A route dependency: 403 for any other device."""
    if is_another_device(request):
        raise HTTPException(status_code=403, detail=REFUSAL)


def _folders() -> list[tuple[re.Pattern, str]]:
    """This computer's own folders and the name each is said by elsewhere, longest first (one may hold another).
    Matched whatever the slashes and case: a log line writes a Windows path both ways, or with them doubled."""
    named: dict[Path, str] = {}
    for folder in (deps.get_config().data_dir, sys.prefix, Path(sys.executable).parent):
        for path in (Path(folder), Path(folder).expanduser().resolve()):
            named[path] = path.name
    for path in (Path.home(), Path.home().resolve()):
        named[path] = "~"  # its own name is the person's
    return [
        (re.compile(r"[\\/]+".join(map(re.escape, re.split(r"[\\/]+", str(path)))) + r"(?![\w-])", re.IGNORECASE), name)
        for path, name in sorted(named.items(), key=lambda row: len(str(row[0])), reverse=True)
        if name
    ]


def without_folders(request: Request, said: Said) -> Said:
    """`said` (text, or a payload of it) as the device that asked may read it: as it is on this computer, and
    with each folder's own name in place of its full path, the account's name in it, anywhere else (L-general-3827)."""
    if not is_another_device(request):
        return said
    folders = _folders()

    def clean(value):  # noqa: ANN001, ANN202
        if isinstance(value, str):
            for path, name in folders:
                value = path.sub(lambda _found, name=name: name, value)
            return value
        if isinstance(value, dict):
            return {key: clean(item) for key, item in value.items()}
        return [clean(item) for item in value] if isinstance(value, (list, tuple)) else value

    return clean(said)


def device_label(request: Request | None) -> str:
    """A short, honest name for the browser that signed in: no address, no
    full user-agent string."""
    if request is None:
        return "Unknown device"
    agent = request.headers.get("user-agent", "")
    system = next(
        (name for key, name in (("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"),
                                ("Windows", "Windows"), ("Mac OS X", "Mac"), ("Linux", "Linux")) if key in agent),
        "",
    )
    browser = next(
        (name for key, name in (("Edg/", "Edge"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"),
                                ("Safari/", "Safari")) if key in agent),
        "",
    )
    return " on ".join(part for part in (browser, system) if part) or "Unknown device"
