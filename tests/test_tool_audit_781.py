"""Ledger L-general-781: a tool call with no note id keeps its arguments, but not a secret and not a long text whole."""

from __future__ import annotations

from tessellate.ai.tools.tool_audit import audit_detail, mask_arguments


def test_secret_looking_values_are_masked():
    out = mask_arguments({"query": "tee times", "api_key": "abc123", "token": "xyz", "note": "sk-" + "a" * 40})
    assert out["query"] == "tee times"
    assert out["api_key"] == "(masked)"
    assert out["token"] == "(masked)"
    assert out["note"] == "(masked)"


def test_long_values_are_cut_with_their_length():
    out = mask_arguments({"content": "word " * 100})
    assert out["content"].endswith("(500 chars)")
    assert len(out["content"]) < 100


def test_nested_values_are_masked_too():
    out = mask_arguments({"items": [{"password": "hunter2"}, "short"]})
    assert out["items"][0]["password"] == "(masked)"
    assert out["items"][1] == "short"


def test_detail_shows_masked_arguments(session):
    detail = audit_detail(session, "search_notes", {"query": "golf", "token": "s3cret"}, [])
    assert "golf" in detail and "s3cret" not in detail
