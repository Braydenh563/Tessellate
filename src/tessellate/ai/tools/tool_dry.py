"""A dry run's stand-in for a write tool (L-chat-841)."""

from __future__ import annotations

from tessellate.core.logbuffer import safe_value


def dry_run_result(name: str, arguments: dict) -> dict:
    """L-chat-841: what a write tool hands the model in a dry run. Nothing ran; the model is told so
    in the result itself and writes its answer as what it would do."""
    shown = ", ".join(f"{k}={safe_value(v, 60)}" for k, v in list(arguments.items())[:6] if not str(k).startswith("__"))
    return {
        "ok": True,
        "dry_run": True,
        "label": f"Would run {name}",
        "note": f"Dry run: {name}({shown}) was NOT run and nothing changed. Say what you would do, in the future tense.",
    }
