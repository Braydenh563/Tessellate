"""Forked chats know where they came from, and the forks read as a tree.

L-chat-1654, the owner: the forked-conversation icon and a tree of the forks.
A fork was a plain copy with "(fork)" in its name and nothing else, so a
sidebar of five copies of one chat could not say which came from which.
"""

from __future__ import annotations


def _chat(client, title, turns):
    made = client.post("/conversations", json={"question": turns[0][0], "answer": turns[0][1]})
    assert made.status_code == 201, made.text
    conversation_id = made.json()["id"]
    for question, answer in turns[1:]:
        client.post(f"/conversations/{conversation_id}/turns", json={"question": question, "answer": answer})
    client.put(f"/conversations/{conversation_id}", json={"title": title})
    return conversation_id


def _fork(client, conversation_id, **body):
    made = client.post(f"/conversations/{conversation_id}/fork", json=body)
    assert made.status_code == 201, made.text
    return made.json()


def _ids(node):
    return [node["id"], [_ids(child) for child in node["children"]]]


def test_a_fork_names_its_parent_and_the_turn_it_was_cut_at(client):
    original = _chat(client, "Planning", [("one?", "1"), ("two?", "2"), ("three?", "3")])
    whole = _fork(client, original)
    cut = _fork(client, original, up_to=0)
    assert (whole["forked_from"], whole["forked_at_turn"]) == (original, 2)
    assert (cut["forked_from"], cut["forked_at_turn"]) == (original, 0)
    plain = client.get("/conversations").json()
    row = next(r for r in plain if r["id"] == original)
    assert row["forked_from"] is None and row["forks"] == 2
    assert next(r for r in plain if r["id"] == cut["id"])["forks"] == 0


def test_the_tree_is_the_same_from_any_chat_in_it(client):
    root = _chat(client, "Planning", [("one?", "1"), ("two?", "2")])
    first = _fork(client, root)["id"]
    second = _fork(client, root, up_to=0)["id"]
    grandchild = _fork(client, first)["id"]
    expected = [root, [[first, [[grandchild, []]]], [second, []]]]
    for member in (root, first, second, grandchild):
        tree = client.get(f"/conversations/{member}/forks")
        assert tree.status_code == 200, tree.text
        assert _ids(tree.json()["root"]) == expected
        assert tree.json()["current"] == member
    node = client.get(f"/conversations/{root}/forks").json()["root"]
    assert node["title"] == "Planning" and node["turns"] == 2 and node["forked_at_turn"] is None
    assert node["children"][1]["forked_at_turn"] == 0


def test_a_chat_never_forked_is_a_tree_of_one(client):
    alone = _chat(client, "Alone", [("one?", "1")])
    tree = client.get(f"/conversations/{alone}/forks").json()
    assert _ids(tree["root"]) == [alone, []]
    assert client.get("/conversations/999999/forks").status_code == 404


def test_a_deleted_parent_leaves_its_forks_a_tree_of_their_own_and_undo_rejoins_them(client):
    root = _chat(client, "Planning", [("one?", "1")])
    middle = _fork(client, root)["id"]
    leaf = _fork(client, middle)["id"]
    gone = client.delete(f"/conversations/{middle}").json()
    assert gone["restore"]["forked_from_id"] == root
    orphan = client.get(f"/conversations/{leaf}/forks").json()
    assert _ids(orphan["root"]) == [leaf, []]
    assert orphan["root"]["parent_gone"] is True
    assert _ids(client.get(f"/conversations/{root}/forks").json()["root"]) == [root, []]
    restored = client.post("/conversations/restore", json=gone["restore"])
    assert restored.status_code == 201, restored.text
    assert _ids(client.get(f"/conversations/{leaf}/forks").json()["root"]) == [root, [[middle, [[leaf, []]]]]]


def test_an_archived_fork_stays_in_the_tree_and_says_so(client):
    root = _chat(client, "Planning", [("one?", "1")])
    fork = _fork(client, root)["id"]
    client.put(f"/conversations/{fork}/archive")
    child = client.get(f"/conversations/{root}/forks").json()["root"]["children"][0]
    assert child["id"] == fork and child["archived"] is True


def test_the_fork_ui_is_a_lazy_bundle_and_the_boot_only_names_it():
    """Source text: the boot gzip cap had no headroom, so the tree, its styles
    and the Fork button's body are one lazy bundle the first press fetches."""
    from tests._app_js import JS_DIR

    entries = (JS_DIR / "lazy-entries.js").read_text(encoding="utf-8")
    assert 'LAZY_MODULES.chatForks = ["/css/chat-forks-lazy.css", "/js/chat-forks.js"]' in entries
    assert 'chatForks: ["chatForks"]' in entries
    wiring = (JS_DIR / "wiring.js").read_text(encoding="utf-8")
    assert 'run: () => chatForks("fork")' in (JS_DIR / "chat.js").read_text(encoding="utf-8"), "the head menu's row"
    assert "apiJson(`/conversations/${chatConv.id}/fork`" not in wiring
    forks = (JS_DIR / "chat-forks.js").read_text(encoding="utf-8")
    assert "/fork`" in forks and "/forks`" in forks


def test_the_head_menu_and_a_forked_row_open_the_tree():
    """Source text: the head's ⋯ has Forks of this chat; a sidebar row wears the
    fork mark when it is a fork or has forks, and the mark opens the tree."""
    from tests._app_js import JS_DIR

    chat = (JS_DIR / "chat.js").read_text(encoding="utf-8")
    assert '{ label: "ph:tree-view Forks of this chat", group: "chat", run: () => chatForks("tree", chatConv?.id) }' in chat
    row = (JS_DIR / "chat-list.js").read_text(encoding="utf-8")
    assert "if (conversation.forked_from || conversation.forks) {" in row
    assert 'smallButton("ph:git-branch"' in row and 'chatForks("tree", conversation.id)' in row


def test_the_tree_is_a_tree_to_a_screen_reader():
    """Source text: DESIGN.md's tree shape (the Layers tab): `role="tree"`, a
    `treeitem` per chat with its `aria-level`, forks in a `group`, the open
    chat `aria-current`, and the arrows moving one roving tab stop."""
    from tests._app_js import JS_DIR

    forks = (JS_DIR / "chat-forks.js").read_text(encoding="utf-8")
    for needle in ('setAttribute("role", "tree")', 'setAttribute("role", "treeitem")', '"aria-level"', 'setAttribute("role", "group")', '"aria-current", "true"', "ArrowDown", "Home", "End"):
        assert needle in forks, needle


def test_the_guide_answers_where_the_fork_tree_is():
    from tessellate.ai import help_chat

    for question in ("how do I see the forks of a chat", "where is the fork tree", "what is the branch icon in my chats list"):
        ids = [topic["id"] for topic in help_chat.topics_for(question, "chat")][:2]
        assert "chat-list" in ids, (question, ids)
    body = next(t for t in help_chat.HELP_TOPICS if t["id"] == "chat-list")["body"]
    assert "Forks of this chat" in body and "branch mark" in body
