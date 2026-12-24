"""A data folder of its own for each test process (L-general-3740); `conftest` imports this before the app.

A test without `app_state` that reaches `get_config()`, or a hook run at exit, builds the app in the default data
folder, the repo's own `./data`: database and all, and under xdist it outlives the run. Set in the environment, so
child processes inherit it; before the app is imported, so the removal runs after the app's own exit hooks.
"""

import atexit
import os
import shutil
import tempfile

FOLDER = tempfile.mkdtemp(prefix="tessellate-tests-")
os.environ["TESSELLATE_DATA_DIR"] = FOLDER
atexit.register(shutil.rmtree, FOLDER, ignore_errors=True)
