"""A renamed topic keeps its place among its siblings.

Tester, 2026-12-26: a topic left of the centre stood apart from its siblings once
named, and stayed there after a reload. It hangs by its right edge, so its width
moves it, and only a change of height asked the layout for room.
"""

from __future__ import annotations

import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

NODE_JS = frontend_text("whiteboard-map-node.js")
MAP_JS = frontend_text("whiteboard-map.js")


def _run(script: str) -> list[str]:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    return subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout.split()


def test_a_narrower_name_of_the_same_height_makes_room():
    start = NODE_JS.index("wbBuildMapNode.rename = function")
    rename = NODE_JS[start : NODE_JS.index("\n};\n", start) + 4]
    script = """
//: Naming the whole map after its centre is not this test's subject.
const wbBuildMapNode = { nameMap() {} }, window = {}, document = { querySelector: () => null };
const wbStacks = { undo: [] }, wbMapNodeSizeCache = new Map();
let asked = 0;
const wbMapTidy = { makeRoom: () => asked++ }, wbMapCache = { defer: (run) => run() };
const wbSaveObject = () => {}, wbTextLinks = () => {};
const box = { offsetWidth: 100, offsetHeight: 40 };
const text = { closest: () => box };
// The box is as wide as the name, and every name here is one line.
const wbMapInlineText = (el, words) => { box.offsetWidth = 40 + words.length * 8; };
""" + rename + """
for (const [was, now] of [["New topic", "B3"], ["B3", "B4"]]) {
  asked = 0;
  wbBuildMapNode.rename(text, { id: 1, data: { content: was } }, now);
  console.log(asked);
}
"""
    assert _run(script) == ["1", "0"]


def test_a_name_given_in_the_outline_makes_room():
    start = MAP_JS.index("async function wbOutlineCommit(")
    commit = MAP_JS[start : MAP_JS.index("\n}\n", start) + 3]
    script = """
const wbBuildMapNode = { nameMap() {} }, window = {}, WB_MAP_NEW_TOPIC = "New topic", wbMapNodeSizeCache = new Map();
const node = { id: 1, kind: "topic", data: { content: "New topic" } };
const wbState = { objects: [node] }, wbStacks = { undo: [] };
const wbHistoryFor = () => {}, wbPushUndo = (step) => wbStacks.undo.push(step);
const WB_KIND_INFO = { object: { payload: () => ({}) } };
const wbSaveObject = async () => {}, wbScheduleRender = () => {};
const wbMapTidy = { makeRoom: async (n, step) => console.log("room", n.id, step.action) };
""" + commit + """
wbOutlineCommit(node, { value: "B3" });
"""
    assert _run(script) == ["room", "1", "move"]
