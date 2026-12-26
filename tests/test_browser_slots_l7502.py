"""L-general-7502: browser scripts of every test process share one set of places."""

import re
import threading
import time

from tests._browsers import slot
from tests._repo_files import ROOT


def test_no_more_hold_a_place_than_there_are_places(tmp_path):
    held, most, lock = [0], [0], threading.Lock()

    def one():
        with slot(tmp_path, slots=2):
            with lock:
                held[0] += 1
                most[0] = max(most[0], held[0])
            time.sleep(0.3)
            with lock:
                held[0] -= 1

    threads = [threading.Thread(target=one) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert most[0] == 2


def test_every_browser_script_is_started_through_a_place():
    """Source text: a new browser test that calls `subprocess.run` itself is outside the limit."""
    bare = re.compile(r'subprocess\.run\(\s*(?:\[(?:"node"|NODE), str\((?:ROOT|SWEEP)|script\b)')
    files = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "tests").glob("test_*.py"))}
    assert not [name for name, text in files.items() if "PLAYWRIGHT_BROWSERS_PATH" in text and bare.search(text)]


def test_a_browser_module_stays_on_one_worker():
    """Its module fixture ran once a worker: four servers, up to sixteen browsers on four cores."""
    from types import SimpleNamespace

    from tests import conftest

    def item(module):
        marks = []
        return SimpleNamespace(module=module, marks=marks, add_marker=marks.append)

    items = [item(SimpleNamespace(__name__="test_a", browser_run=slot)), item(SimpleNamespace(__name__="test_b"))]
    config = SimpleNamespace(pluginmanager=SimpleNamespace(hasplugin=lambda name: True))
    conftest.pytest_collection_modifyitems(config, items)
    assert [[(m.name, m.args) for m in i.marks] for i in items] == [[("xdist_group", ("test_a",))], []]
