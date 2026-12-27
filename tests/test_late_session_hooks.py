"""Every session, engine and row listener is in place before the app serves.

SQLAlchemy keeps the listeners of an event in a deque it iterates at each flush. A module first
imported by a request (lazy routes, L-world-class-230) that registers one there, while another
thread flushes, raises "deque mutated during iteration": first-run password setup answered 500
in the installed Windows app (device-checks run 52019793166).
"""

from __future__ import annotations

import os
import subprocess
import sys

PROBE = """
import importlib, pkgutil
from tessellate.api.app import create_app
create_app(lazy_routes=True)
from sqlalchemy.event.registry import _EventKey
late, real = [], _EventKey.base_listen
def note(self, *args, **kwargs):
    late.append(f"{self._listen_fn.__module__}.{self._listen_fn.__qualname__} on {self.identifier}")
    return real(self, *args, **kwargs)
_EventKey.base_listen = note
import tessellate
for found in pkgutil.walk_packages(tessellate.__path__, "tessellate."):
    if not found.name.endswith("__main__"):
        try:
            importlib.import_module(found.name)
        except ImportError:  # an extra this machine does not have
            pass
print("LATE", *sorted(line for line in late if line.startswith("tessellate.")), sep="\\n")
"""


def test_no_module_loaded_after_the_start_registers_a_listener(tmp_path):
    env = {**os.environ, "TESSELLATE_DATA_DIR": str(tmp_path), "PYTHONPATH": "src"}
    env.pop("PYTEST_CURRENT_TEST", None)
    done = subprocess.run([sys.executable, "-c", PROBE], capture_output=True, text=True, env=env, timeout=110)
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.split("LATE", 1)[1].split("\n")[1:] in ([], [""]), done.stdout


def test_a_binned_meeting_note_rests_its_reminder_from_the_first_save():
    """The rule was registered by a module the start does not load, so it did not run until something else loaded it."""
    from tessellate.core import session_events
    from tessellate.entry import session_hooks

    assert session_hooks._reminders_rest_with_their_note in session_events._handlers["before_flush"]
    probe = "import sys; from tessellate.api.app import create_app; create_app(lazy_routes=True); print('tessellate.entry.session_hooks' in sys.modules)"
    done = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": "src"}, timeout=110)
    assert done.stdout.strip().endswith("True"), done.stderr[-2000:]
