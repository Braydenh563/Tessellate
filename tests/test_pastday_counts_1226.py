"""On a past day the constellation's categories keep their counts: that day's (LEDGER L-ui-modernisation-9201)."""

from datetime import timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from tessellate.core.database import Category, Entry
from tests._live_server import run_node


def _date_the_notes(data):
    """The first three in Garden, 10, 9 and 2 days old; the others in Work, 8, 1 and 1. With the server off."""
    engine = create_engine(f"sqlite:///{data / 'tessellate.db'}")
    with Session(engine) as session:
        garden, work = Category(name="Garden"), Category(name="Work")
        session.add_all([garden, work])
        session.flush()
        notes = session.scalars(select(Entry).where(Entry.content.startswith("Sky note")).order_by(Entry.id)).all()
        #: The server's own day: when it stamped the notes a moment ago.
        today = notes[0].created_at.replace(hour=0, minute=1)
        for note, category, days in zip(notes, [garden] * 3 + [work] * 3, [10, 9, 2, 8, 1, 1], strict=True):
            note.category_id, note.created_at = category.id, today - timedelta(days=days)
        session.commit()
    engine.dispose()


def test_a_past_day_says_each_categorys_count_that_day(tmp_path):
    run_node(tmp_path, "_pastday_live.js", STEP="write")
    _date_the_notes(tmp_path)
    days = run_node(tmp_path, "_pastday_live.js", STEP="look")["days"]
    words = {ago: [" ".join(text.split()) for text in said] for ago, said in days.items()}
    #: A sign is drawn again only when its count changes: Garden's two stand from the ninth day back to the fifth.
    assert words == {"9": ["Garden 2", "Work 0"], "5": ["Work 1"], "0": ["Garden 3", "Work 3"]}
