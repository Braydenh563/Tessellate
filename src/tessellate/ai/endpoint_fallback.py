"""Opt-in fallback endpoints for a chat or agent turn (L-chat-829).

A turn that the main endpoint answers with a listed retryable status (or does
not answer at all: the connection is refused or times out while connecting)
is sent once to each fallback endpoint, in order. It is off by default: with
no fallback addresses saved this module is never reached.

Only the opening of the request is retried. The caller gets back a response
whose body has not been read, so nothing has reached the person yet and a
second endpoint answering cannot splice into a half-shown reply. Any other
status (a 400 for a bad request, a 401, a 404 for a missing model) is the
request's fault, not the endpoint's, and asking another server changes nothing.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from urllib.parse import urlparse

from fastapi import HTTPException

from tessellate.core import security
from tessellate.core.security import without_userinfo

logger = logging.getLogger("tessellate.model")

#: The statuses worth asking another endpoint about: rate limited, or the
#: server itself failing or not ready.
RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})

#: A few is a list someone chose; more is a typo or a paste of the wrong thing.
MAX_FALLBACKS = 4


def clean_urls(raw: object) -> list[str]:
    """The saved list as http(s) addresses: trimmed, deduplicated, capped."""
    if isinstance(raw, str):
        raw = raw.replace(",", "\n").splitlines()
    if not isinstance(raw, (list, tuple)):
        return []
    seen: list[str] = []
    for item in raw:
        url = str(item or "").strip().rstrip("/")
        if urlparse(url).scheme in ("http", "https") and url not in seen:
            seen.append(url)
    return seen[:MAX_FALLBACKS]


def send_with_fallbacks(
    primary: str,
    fallbacks: list[str],
    send_to: Callable[[str], object],
    transport_errors: tuple[type[BaseException], ...],
):
    """`send_to(base_url)` against `primary`, then each fallback while it fails.

    Returns the first response that is not a retryable status. When every
    endpoint fails the last response comes back (the caller's own error path
    reads it), or the first transport error is raised if none ever answered.
    """
    first_error: BaseException | None = None
    response = None
    for index, base in enumerate([primary, *fallbacks]):
        try:
            response = send_to(base)
        except transport_errors as exc:
            first_error = first_error or exc
            response = None
            logger.warning("endpoint %s did not answer (%s)", without_userinfo(base), type(exc).__name__)
            continue
        if response.status_code not in RETRYABLE_STATUSES:
            if index:
                logger.warning("fallback endpoint %s answered (%s)", without_userinfo(base), response.status_code)
            return response
        logger.warning("endpoint %s answered %s", without_userinfo(base), response.status_code)
        if index < len(fallbacks):
            response.close()
    if response is not None:
        return response
    raise first_error  # type: ignore[misc]


def save(config, urls: list[str] | None) -> None:  # noqa: ANN001
    """Save the fallback list after the lock has judged every address.

    `None` leaves the saved list alone, `[]` turns the fallbacks off. A refused
    address saves nothing, the main endpoint's rule (`security.check_backend_url`).
    """
    if urls is None:
        return
    kept = clean_urls(urls)
    local_only = bool(config.get_preference("local_only_ai", True))
    for url in kept:
        allowed, reason, _ = security.check_backend_url(url, local_only=local_only)
        if not allowed:
            raise HTTPException(status_code=400, detail=f"Fallback address {without_userinfo(url)}: {reason}")
    config.set_preference("llm_fallback_endpoints", kept)


def shown(client) -> list[str]:  # noqa: ANN001
    """The client's fallback addresses as the status line may show them (no sign-in in the text)."""
    return [without_userinfo(u) for u in (getattr(client, "fallback_urls", None) or [])]
