"""One throwaway data folder per test process, set on import.

A test without `app_state` that reaches `get_config()` (or a hook run at exit)
builds the app in the default data folder, the repo's own `./data`: database and
all, and under xdist it outlives the run. Child processes inherit this one.
conftest imports it before the app, so the removal runs after the app's own
exit hooks.
"""

import atexit
import os
import shutil
import tempfile

_FOLDER = tempfile.mkdtemp(prefix="tessellate-tests-")
os.environ["TESSELLATE_DATA_DIR"] = _FOLDER
atexit.register(shutil.rmtree, _FOLDER, ignore_errors=True)
