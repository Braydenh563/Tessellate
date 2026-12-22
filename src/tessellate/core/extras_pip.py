"""The one line worth showing from a failed pip run (`core/extras.py` installs)."""

from __future__ import annotations

# Lines that are never the reason something failed, however last they are.
#
# Pip's parting "[notice] To update, run: ...python.exe -m pip install
# --upgrade pip" is printed on almost every run and is always the last line, 
# taking the last line unconditionally would report that instead of the
# actual failure. Same list, same reasoning, as
# `search/searxng_manager._NOT_A_REASON`.
_NOT_A_REASON = (
    "[notice]",
    "to update, run",
    "you should consider upgrading",
    "warning: you are using pip version",
)


#: What pip (through urllib3 and the resolver) prints when it cannot reach
#: the package index at all: no route, no name lookup, nothing listening.
_OFFLINE_MARKERS = (
    "newconnectionerror",
    "failed to establish a new connection",
    "temporary failure in name resolution",
    "name or service not known",
    "getaddrinfo failed",
    "network is unreachable",
)

PIP_OFFLINE_MESSAGE = "Couldn't reach PyPI to download it. Check the internet connection, then try again."


def _pip_reason(log: list[str], prefix: str) -> str:
    """`prefix`, plus the most useful line pip actually printed.

    Prefers a line that names an error, falls back to the last line that
    isn't boilerplate, and falls back to `prefix` alone rather than guessing.
    Mirrors `search/searxng_manager._reason`, which solved the same "the last
    line is pip's update nag, not the failure" problem for the SearXNG
    installer; extracted here rather than imported because the source is a
    line list already split into the install's log, not a `CompletedProcess`.

    **Offline is said as offline.** Without a network pip retries, then ends
    on "Could not find a version that satisfies the requirement", which reads
    as a package that does not exist; its retry lines name the real cause, so
    those win, as one plain sentence (INBOX 595: a bulk install offline would
    otherwise print that misleading line under every row).
    """
    if any(marker in line.lower() for line in log for marker in _OFFLINE_MARKERS):
        return PIP_OFFLINE_MESSAGE
    useful = [
        line for line in log if not any(marker in line.lower() for marker in _NOT_A_REASON)
    ]
    if not useful:
        return prefix
    named = [
        line
        for line in useful
        if line.lower().startswith(("error", "fatal", "exception")) or "error:" in line.lower()
    ]
    return f"{prefix}: {(named or useful)[-1]}"
