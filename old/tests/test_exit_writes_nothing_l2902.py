"""L-general-2902: leaving the process writes no data folder. The model server's
exit hook asked for its status, which builds a config and makes `data/`."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_exit_makes_no_data_folder(tmp_path):
    data = tmp_path / "data"
    env = {**os.environ, "TESSELLATE_DATA_DIR": str(data), "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    code = "import tessellate.ai.llama_server, tessellate.ai.captions_process, tessellate.core.languagetool"
    subprocess.run([sys.executable, "-c", code], env=env, cwd=tmp_path, check=True, timeout=60)
    assert not data.exists()
