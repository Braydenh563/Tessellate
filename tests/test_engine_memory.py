"""A finished test's database is freed (L-general-7502). SQLAlchemy keeps a compiled-statement cache on each
model, keyed by the engine's dialect: a process that opens thousands of engines, as the suite does, kept them
alive by the hundred, and a long worker grew past 3 GB until the machine killed it."""

from __future__ import annotations

import gc
import weakref

from tessellate.core.database import Category
from tessellate.core.database_manager import DatabaseManager

from tests import conftest


def test_a_finished_engine_is_freed_after_the_test_that_made_it(tmp_path):
    manager = DatabaseManager(tmp_path / "one.db")
    with manager.session() as session:
        session.add(Category(name="Kept"))
        session.commit()  # the insert is what a model's cache keeps
    dialect = weakref.ref(manager.engine.dialect)
    manager.engine.dispose()
    del manager, session
    conftest.pytest_runtest_logfinish(nodeid="", location=None)
    gc.collect()
    assert dialect() is None
