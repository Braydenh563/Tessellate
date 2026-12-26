"""One night shift pass, asked for now: `POST /night/run` and the Background jobs list's Run now (`core/passes`).

The budget and the model are settled here so both runs read the notes alike.
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from tessellate.ai import facts
from tessellate.core import deps, jobruns

logger = logging.getLogger(__name__)


def run_now(session: Session, budget: int | None = None, force: bool = False) -> dict:
    """The pass's result. No `budget`: the scheduled pass's own (`night_shift_budget_tokens`)."""
    config = deps.get_config()
    budget = budget or int(config.get_preference("night_shift_budget_tokens", 20_000) or 20_000)
    provider = deps.get_ollama()
    model = ""
    try:
        if provider is not None and provider.is_running():
            model = deps.get_model_manager().utility_model()
        else:
            provider = None
    except Exception as exc:  # noqa: BLE001  # a provider that cannot say is a provider that is not there
        # Logged rather than swallowed: the pass still runs and still derives,
        # so the only trace that the model was not consulted would otherwise
        # be every row saying `local` and nobody knowing why.
        logger.info("night pass: no model to narrow with (%s)", exc)
        provider = None
    with jobruns.job_run("night-shift", origin="you") as run:
        result = facts.run(
            session, budget=budget, force=force, provider=provider, model=model, config=config,
            embeddings=deps.get_embeddings(),
        )
        session.commit()
        jobruns.describe_night_pass(run, result)
    return result
