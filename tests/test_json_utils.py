import pytest

from app.utils.json_utils import JSONParseError, parse_json_output


def test_parse_json_output_parses_plain_json() -> None:
    result = parse_json_output('{"name": "alice", "score": 1}')

    assert result == {"name": "alice", "score": 1}


def test_parse_json_output_parses_json_code_block() -> None:
    raw_output = """```json
    {"items": [1, 2, 3]}
    ```"""

    result = parse_json_output(raw_output)

    assert result == {"items": [1, 2, 3]}


def test_parse_json_output_keeps_raw_output_on_failure() -> None:
    raw_output = """```json
    {"broken": }
    ```"""

    with pytest.raises(JSONParseError) as exc_info:
        parse_json_output(raw_output)

    assert exc_info.value.raw_output == raw_output
    assert "Failed to parse JSON output" in str(exc_info.value)


def test_parse_json_output_extracts_json_after_think_block() -> None:
    raw_output = """<think>
    Analyze the input first.
    </think>

    {
      "name": "alice",
      "score": 1
    }"""

    result = parse_json_output(raw_output)

    assert result == {"name": "alice", "score": 1}


def test_parse_json_output_extracts_json_after_plain_text_prefix() -> None:
    raw_output = """Here is the result:

    {
      "items": ["a", "b"]
    }"""

    result = parse_json_output(raw_output)

    assert result == {"items": ["a", "b"]}
