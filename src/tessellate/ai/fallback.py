"""Opt-in fallback endpoints for chat and agent turns (L-chat-829)."""

from __future__ import annotations

#: Rate limited, and the server-side statuses a retry on the same host may not clear.
FALLBACK_STATUSES = frozenset({429, 500, 502, 503, 504})


def fallback_urls(urls) -> tuple[str, ...]:  # noqa: ANN001
    return tuple(u.strip().rstrip("/") for u in urls if u and u.strip())


def send_with_fallback(send, base, headers, fallbacks):  # noqa: ANN001, ANN201
    """`send(base, headers)` against the main host, then each fallback in order
    while the answer is a listed status. The api key belongs to the main host,
    so a fallback gets only the content type."""
    response = send(base, headers)
    for url in fallbacks:
        if response.status_code not in FALLBACK_STATUSES:
            break
        response.close()
        response = send(url, {"Content-Type": "application/json"})
    return response
