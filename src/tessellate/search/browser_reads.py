"""Browser-like page reads for bot-walled sites (L-general-995, owner 2026-12-20).

An optional extra (`curl_cffi`, the `browserreads` row in `core/extras_table.py`) that
presents a real browser's TLS handshake. It is tried only when the plain reader was
refused (403, 429, 503), only when the `web_browser_reads` preference is on (off by
default) and the extra is installed; otherwise the reader's named-wall message stands.

Same guards as the plain reader: every hop is address-checked and the connection is
pinned to the checked address (curl's RESOLVE), redirects are followed by hand, and no
cookies are kept.
"""

from __future__ import annotations

import importlib.util
from urllib.parse import urljoin, urlparse

from tessellate.core import deps, egress, fetch_deadline

MAX_REDIRECTS = 5
TIMEOUT = (4, 8)
IMPERSONATE = "chrome"


class StillWalled(Exception):
    """The browser-like read was refused too."""

    def __init__(self, status: int):
        super().__init__(f"still refused ({status})")
        self.status = status


def installed() -> bool:
    try:
        return importlib.util.find_spec("curl_cffi") is not None
    except (ImportError, ValueError):
        return False


class _Host:
    """`websearch` (set by `bind`): it imports this module, so this one never imports it back (the cycle lint)."""

    module = None


def bind(module) -> None:  # noqa: ANN001
    _Host.module = module


def enabled() -> bool:
    config = deps.peek_config()
    return bool(config and config.get_preference("web_browser_reads", False) and installed())


def _assert_external(url: str) -> list:
    return _Host.module._assert_external(url)


def _session(resolve: list[str]):  # noqa: ANN202
    from curl_cffi import CurlOpt
    from curl_cffi import requests as curl_requests

    options = {CurlOpt.RESOLVE: resolve}
    left = fetch_deadline.left()
    if left is not None:
        # curl's own sockets are not seen by the shared limit; `TIMEOUT` alone starts again at every byte.
        options[CurlOpt.TIMEOUT_MS] = int(left * 1000) + 1
    return curl_requests.Session(impersonate=IMPERSONATE, curl_options=options)


def _resolve_entry(url: str, address) -> str:  # noqa: ANN001
    parsed = urlparse(url)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    text = f"[{address}]" if ":" in str(address) else str(address)
    return f"{parsed.hostname}:{port}:{text}"


@egress.labelled(lambda url, *a, **k: f"Reading a web page: {egress.short(url, 80)}")
def get(url: str, addresses: list):  # noqa: ANN001, ANN201
    """(response, final url) for a page read like a browser would, or `StillWalled`."""
    # curl_cffi opens native sockets the interpreter's audit hook never sees (L-general-2217).
    egress.refuse_if_locked("Reading a web page")
    for _ in range(MAX_REDIRECTS):
        session = _session([_resolve_entry(url, addresses[0])])
        try:
            response = session.get(url, timeout=TIMEOUT, stream=True, allow_redirects=False)
            if 300 <= response.status_code < 400:
                location = response.headers.get("location", "")
                response.close()
                if not location:
                    raise _Host.module.WebSearchError("That page redirected to nowhere.")
                url = urljoin(url, location)
                session.close()
                addresses = _assert_external(url)
                continue
            if response.status_code in (403, 429, 503):
                response.close()
                raise StillWalled(response.status_code)
            if response.status_code >= 400:
                response.close()
                raise _Host.module.WebSearchError(
                    f"Couldn't open that page: {_Host.module.domain_of(url)} answered with an error ({response.status_code})."
                )
            response._memorymap_session = session
            response._memorymap_url = url
            return response, url
        except BaseException:
            session.close()
            raise
    raise _Host.module.WebSearchError("That page redirected too many times.")


def read(url: str):  # noqa: ANN201
    """`(response, bytes)` as `_Host.module._fetch_page` returns them, or None when the page is still walled."""
    try:
        with fetch_deadline.within(_Host.module.READER_DEADLINE_SECONDS) as limit:
            response, final = get(url, _Host.module._assert_external(url))
            try:
                raw = b""
                for chunk in response.iter_content():
                    limit.check()
                    raw += chunk
                    if len(raw) >= _Host.module._READER_MAX_BYTES:
                        raw = raw[: _Host.module._READER_MAX_BYTES]
                        break
            finally:
                response.close()
    except StillWalled:
        return None
    except fetch_deadline.TookTooLong as exc:
        raise _Host.module.too_slow(url) from exc
    content_type = response.headers.get("content-type", "")
    if "html" not in content_type and "text" not in content_type:
        raise _Host.module.WebSearchError("That link isn't a readable page.")
    response._memorymap_url = final
    return response, raw
