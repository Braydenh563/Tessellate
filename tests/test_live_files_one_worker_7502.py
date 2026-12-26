"""L-general-7502: under `-n 4` every worker that drew a test of a browser module built its module fixture again.

The fixtures start a server and three or four browsers each, so four workers ran sixteen and pages missed their waits
(setup 691 s; 24 errors and 10 failures in the screensaver, sidebar peek and background files).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests._live_files import scope_of

TESTS = Path(__file__).resolve().parent


@pytest.mark.parametrize("name", ["test_screensaver_1222.py", "test_screensaver_travel_1223.py", "test_bg_art_places_1223.py", "test_sidebar_peek_width.py", "test_background_view_1223.py"])
def test_a_browser_module_is_one_unit_of_work(name: str) -> None:
    assert scope_of(TESTS.parent, f"tests/{name}::test_one") == scope_of(TESTS.parent, f"tests/{name}::test_two[a::b]") == f"tests/{name}"


def test_every_other_test_is_handed_out_on_its_own() -> None:
    assert scope_of(TESTS.parent, "tests/test_one_reader.py::test_x") == "tests/test_one_reader.py::test_x"


def test_the_run_uses_it_for_the_default_way_of_sharing(pytestconfig: pytest.Config) -> None:
    pytest.importorskip("xdist")
    from tests import conftest

    class Config:
        def __init__(self, dist: str) -> None:
            self.dist, self.rootpath = dist, pytestconfig.rootpath

        def getoption(self, name: str):
            return {"dist": self.dist, "tx": ["popen"], "maxschedchunk": None, "loadscopereorder": False}[name]

        def getvalue(self, name: str):
            return self.getoption(name)

        def getvaluelist(self, name: str):
            return self.getoption(name)

    assert conftest.pytest_xdist_make_scheduler(Config("loadfile"), None) is None
    assert type(conftest.pytest_xdist_make_scheduler(Config("load"), None)).__name__ == "LiveFilesTogether"
