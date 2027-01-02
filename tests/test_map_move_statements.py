"""Moving a whole map asks for its board once, not once a topic.

Each topic's state for the log looked its board up again, and each look wrote the topics moved so far: 500 topics held
the notebook's one writer for over 12 seconds, and a save made meanwhile was refused as "busy".
"""

from sqlalchemy import event


def test_a_big_move_is_a_few_statements(client, session):
    outline = "- Root\n" + "\n".join(f"  - Topic {n}" for n in range(120))
    board = client.post("/whiteboard/boards/import", json={"format": "markdown", "content": outline, "name": "Big"}).json()["id"]
    nodes = client.get("/whiteboard/", params={"board_id": board}).json()["objects"]
    assert len(nodes) == 121
    said = []
    engine = session.get_bind()

    def count(_conn, _cursor, sql, *_rest):
        said.append(sql)

    event.listen(engine, "before_cursor_execute", count)
    moves = [{"id": node["id"], "x": n * 10.0, "y": 5.0} for n, node in enumerate(nodes)]
    moved = client.put(f"/whiteboard/boards/{board}/nodes/move-many", json={"moves": moves})
    event.remove(engine, "before_cursor_execute", count)
    assert moved.status_code == 200
    assert [node["x"] for node in moved.json()] == [move["x"] for move in moves]
    boards = [sql for sql in said if sql.startswith("SELECT") and "FROM entries" in sql]
    assert len(boards) < 10, f"{len(boards)} reads of the board for {len(moves)} topics"
    assert len(said) < 60, f"{len(said)} statements"
