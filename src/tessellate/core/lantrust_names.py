"""Pure helpers for naming and identifying a LAN device (split from lantrust.py,
L624): the cookie hash, the plain IPv4 text, the "iPhone, Safari" label."""

from __future__ import annotations

import hashlib


def device_hash(raw: str | None) -> str:
    if not raw:
        return ""
    return hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()[:32]


def plain_address(address: str) -> str:
    """An IPv4 client on a dual-stack socket arrives as ::ffff:10.1.0.15; the
    person reads, and the lists keep, 10.1.0.15."""
    return address[7:] if address[:7].lower() == "::ffff:" and "." in address else address


def device_name(user_agent: str | None) -> str:
    """"iPhone, Safari": enough to tell which device is asking."""
    ua = user_agent or ""
    kind = "A device"
    for needle, name in (
        ("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android device"),
        ("Macintosh", "Mac"), ("Windows", "Windows computer"), ("CrOS", "Chromebook"),
        ("Linux", "Linux computer"),
    ):
        if needle in ua:
            kind = name
            break
    browser = ""
    for needle, name in (
        ("Edg/", "Edge"), ("Firefox/", "Firefox"), ("FxiOS", "Firefox"), ("CriOS", "Chrome"),
        ("Chrome/", "Chrome"), ("Safari/", "Safari"),
    ):
        if needle in ua:
            browser = name
            break
    return f"{kind}, {browser}" if browser else kind
