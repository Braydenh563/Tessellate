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
import sys
from pathlib import Path
from typing import TypeVar
from urllib.parse import urlsplit

from fastapi import HTTPException, Request, Response

from tessellate.core import deps, launch_proof, netbind, netid

Said = TypeVar("Said")

#: The owner, 2026-10-11: "Shouldn't the notice be ... action denied on
#: this device??" It names the device, not the computer, because the phone
#: is where it is read; downloads are not refused (an export saves on the
#: device that asked), so the wording does not mention them.
REFUSAL = "Not available on this device. Do it on the computer Tessellate runs on."


#: What the Docker host's own browser is told by an act that runs a program or opens a file or a window: those would
#: happen inside the container, where nobody sees them (L-general-9202).
CONTAINER_REFUSAL = "Not available in Docker. It runs a program or opens a window, and the app is inside a container."

#: Set by the shipped compose.yaml, whose port is published on the host's loopback only (docs/DOCKER.md).
PUBLISHED_ENV = "TESSELLATE_PUBLISHED_ON_LOOPBACK"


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
    if os.environ.get(PUBLISHED_ENV) != "1" or netbind.extra_allowed_hosts() or not in_a_container() or not peer or peer != netid.gateway():
        return False
    origin = request.headers.get("origin")
    if origin is not None and _named(origin) not in netbind.LOOPBACK_NAMES:
        return False
    return _named("//" + request.headers.get("host", "")) in netbind.LOOPBACK_NAMES


def marked_by_a_filter(request: Request) -> bool:
    """A page of this computer that a program on it (a VPN, a web shield, an extension) marked as passed on.

    Such a program connects from loopback and names this computer's own address in `X-Forwarded-For`; uvicorn then
    gives that address, with port 0, as the caller, so the owner's own PC waited for itself (2026-12-26). A tunnel or
    proxy adds the address of whoever is asking, so every address named must be this computer's on its network, and
    nothing else be said. 127.0.0.1 is no such address: a proxy here behind a tunnel names it for whoever is asking.
    With `FORWARDED_ALLOW_IPS` a real proxy is set up, and its word stands.
    """
    said = [name for name in netbind.FORWARDING_HEADERS if name in request.headers]
    if not said or not set(said) <= {netbind.FORWARDED_FOR, netbind.REAL_IP} or os.environ.get("FORWARDED_ALLOW_IPS"):
        return False
    if request.client is None or not (netbind.is_loopback(request.client.host) or request.client.port == 0):
        return False
    return _all_this_computers([one.strip() for name in said for line in request.headers.getlist(name) for one in line.split(",")])


def here_cookie(request: Request) -> str:
    """The proof's cookie. A browser sends one host's cookies to every port, so each running copy names its own."""
    server = request.scope.get("server") or ("", 0)
    return f"memorymap_here_{server[1] or 0}"


def set_here_cookie(request: Request, response: Response, proof: str) -> None:
    #: No `max_age`: it ends with the browser, as the proof ends with the launch. `Secure` only over https: the
    #: address is loopback, which Safari and WebKitGTK do not take a `Secure` cookie from over http.
    response.set_cookie(
        here_cookie(request), proof, path="/", httponly=True, secure=request.url.scheme == "https", samesite="strict"
    )
    response.headers["Cache-Control"] = "no-store"


def at_loopback_name(request: Request) -> bool:
    """The page was opened at `localhost` or this computer's own short name: what a DNS-rebinding page never sends."""
    name = request.url.hostname or ""
    return name in netbind.LOOPBACK_NAMES or (bool(name) and name == netbind.local_name())


def came_over_loopback(request: Request) -> bool:
    """The connection itself, whatever address a header claims: uvicorn puts a claimed one in with port 0, and only
    for a loopback caller."""
    client = request.client
    return client is not None and (netbind.is_loopback(client.host) or client.port == 0) and netbind.arrived_on_loopback(request.scope.get("server"))


def holds_proof(request: Request) -> bool:
    """The page this launch opened (`core/launch_proof.py`), over loopback and at a loopback name. With
    `FORWARDED_ALLOW_IPS` a real proxy is set up, and its word stands."""
    given = request.cookies.get(here_cookie(request), "")
    if not given or os.environ.get("FORWARDED_ALLOW_IPS"):
        return False
    return came_over_loopback(request) and at_loopback_name(request) and launch_proof.proves(given)


def marked_yet_here(request: Request) -> bool:
    """A forwarding header is on it, and it is this computer's own page all the same."""
    if not any(name in request.headers for name in netbind.FORWARDING_HEADERS):
        return False
    return holds_proof(request) or marked_by_a_filter(request)


def _all_this_computers(named: list[str]) -> bool:
    """Every address in `named` is one this computer has on its network now; loopback and a word that is no address are not."""
    try:
        mine = {ipaddress.ip_address(one.strip("[]").split("%", 1)[0]) for one in netbind.lan_addresses(include_v6=True)}
        return all(not netbind.is_loopback(one) and ipaddress.ip_address(one) in mine for one in named)
    except (ValueError, OSError):
        return False


def is_another_device(request: Request) -> bool:
    """A connection from anywhere but this machine. A real socket always has
    an IP; a test transport's placeholder name ("testclient") is local."""
    if marked_yet_here(request):
        return False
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


def runs_on_this_computer(request: Request) -> None:
    """`this_computer_only` for an act that runs a program, or opens a file or a window: the Docker host's browser is
    refused too (L-general-9202). Which act carries which is held in `tests/test_this_computer_only.py`."""
    this_computer_only(request)
    if is_docker_host(request):
        raise HTTPException(status_code=403, detail=CONTAINER_REFUSAL)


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
