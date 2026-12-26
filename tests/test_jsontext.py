import pytest

from tessellate.core.jsontext import json_dict, json_file_dict, json_list


@pytest.mark.parametrize("raw", [None, "", "{", "[1]", "3", b"\xff", 7])
def test_json_dict_answers_empty_for_anything_that_is_not_an_object(raw):
    assert json_dict(raw) == {}


@pytest.mark.parametrize("raw", [None, "", "[", '{"a": 1}', "3", 7])
def test_json_list_answers_empty_for_anything_that_is_not_a_list(raw):
    assert json_list(raw) == []


def test_the_right_shape_comes_back_whole(tmp_path):
    assert json_dict('{"a": [1]}') == {"a": [1]} and json_list('[1, "b"]') == [1, "b"]
    path = tmp_path / "blob.json"
    assert json_file_dict(path) == {}
    path.write_bytes(b"\xff")
    assert json_file_dict(path) == {}
    path.write_text('{"a": 1}', encoding="utf-8")
    assert json_file_dict(path) == {"a": 1}
