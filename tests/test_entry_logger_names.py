"""A log line from `entry` says which module wrote it (L-general-7877).

Seven modules that moved out of the routes kept logging as `tessellate.api.entries`, so the log viewer
named the route layer for work the chat, the sync and the start-up sweep also do.
"""

from __future__ import annotations

import importlib
import logging
import pkgutil

from tessellate import entry


def test_no_entry_module_logs_under_the_route_layers_name():
    borrowed = {}
    for found in pkgutil.iter_modules(entry.__path__, f"{entry.__name__}."):
        logger = getattr(importlib.import_module(found.name), "logger", None)
        if isinstance(logger, logging.Logger) and logger.name.startswith("tessellate.api"):
            borrowed[found.name] = logger.name
    assert borrowed == {}
