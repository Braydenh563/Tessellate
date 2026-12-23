"""No test process may fall back to the repo's ./data (L-general-3740)."""

from pathlib import Path

from tessellate.core.config import resolved_data_dir


def test_a_test_without_app_state_does_not_reach_the_repo_data_folder():
    repo = Path(__file__).resolve().parents[1]
    assert not resolved_data_dir().is_relative_to(repo)
