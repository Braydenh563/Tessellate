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

from fastapi import HTTPException, Request

from tessellate.core import netbind

#: The owner, 2026-10-11: "Shouldn't the notice be ... action denied on
#: this device??" It names the device, not the computer, because the phone
#: is where it is read; downloads are not refused (an export saves on the
#: device that asked), so the wording does not mention them.
REFUSAL = "Not available on this device. Do it on the computer Tessellate runs on."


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
    return not netbind.is_loopback(host)


def this_computer_only(request: Request) -> None:
    """A route dependency: 403 for any other device."""
    if is_another_device(request):
        raise HTTPException(status_code=403, detail=REFUSAL)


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
