"""Source text: the only file read is `_schema_columns.json`, the columns as they stood, held to compare the models with.

L-general-7051: a release from this one on opens a notebook a later one has used.

Releases already out can not (0.7.0 and 0.8.0 stop at the start; `update_verify.LAST_THAT_CANNOT_OPEN` refuses
them). What this side can hold: an index in a form it does not know is made again from the notebook, and every
column added from now on is one an older release can leave out of an insert."""

import json
from pathlib import Path

import pytest

from tessellate.core.database import Base, Entry
from tessellate.core.database_manager import DatabaseManager

#: The columns as they stood when the rule began. Never add to this file for a new column: give the column a default.
HELD = json.loads(Path(__file__).with_name("_schema_columns.json").read_text(encoding="utf-8"))


def test_a_column_added_from_now_on_can_be_left_out_of_an_insert():
    bare = [
        f"{table.name}.{column.name}"
        for table in Base.metadata.sorted_tables
        if table.name in HELD
        for column in table.columns
        if column.name not in HELD[table.name].split() and not column.nullable and column.server_default is None
    ]
    assert not bare, f"an older release can not write these rows: give them nullable=True or a server_default: {bare}"


#: What a later release might leave: another column in the rows, another form of the index, a trigger of its own.
LATER = (
    ("ALTER TABLE search_docs RENAME COLUMN flags TO marks",),
    ("DROP TABLE search_index", "CREATE VIRTUAL TABLE search_index USING fts5(title, body, tags, people, content='')"),
    ("ALTER TABLE search_docs ADD COLUMN pages TEXT NOT NULL DEFAULT ''",
     "CREATE TRIGGER later_one AFTER INSERT ON entries BEGIN UPDATE search_docs_later SET pages = ''; END"),
)


@pytest.mark.parametrize("changes", LATER)
def test_an_index_in_a_later_form_is_made_again_and_the_note_is_found(tmp_path, changes):
    db = DatabaseManager(tmp_path / "n.db")
    with db.session() as session:
        session.add(Entry(content="The heron came back"))
        session.commit()
    with db.engine.begin() as connection:
        connection.exec_driver_sql("DELETE FROM search_docs")
        for statement in changes:
            connection.exec_driver_sql(statement)
    db.engine.dispose()
    db = DatabaseManager(tmp_path / "n.db")
    with db.session() as session:
        session.add(Entry(content="A second heron"))
        session.commit()
    with db.engine.connect() as connection:
        found = connection.exec_driver_sql("SELECT count(*) FROM search_index WHERE search_index MATCH 'heron'").scalar()
    assert found == 2
