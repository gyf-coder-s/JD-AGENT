import json
import re
from typing import Any


JSON_CODE_BLOCK_PATTERN = re.compile(r"```json\s*(.*?)\s*```", re.IGNORECASE | re.DOTALL)


class JSONParseError(ValueError):
    """Raised when JSON cannot be parsed from an LLM response."""

    def __init__(self, message: str, raw_output: str) -> None:
        super().__init__(message)
        self.raw_output = raw_output


def extract_json_text(raw_output: str) -> str:
    stripped = raw_output.strip()
    match = JSON_CODE_BLOCK_PATTERN.search(stripped)
    if match:
        return match.group(1).strip()
    if _looks_like_json(stripped):
        return stripped

    extracted_json = _extract_first_json_object(stripped)
    if extracted_json is not None:
        return extracted_json

    return stripped


def parse_json_output(raw_output: str) -> Any:
    json_text = extract_json_text(raw_output)
    try:
        return json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise JSONParseError(
            f"Failed to parse JSON output: {exc}",
            raw_output=raw_output,
        ) from exc


def _looks_like_json(text: str) -> bool:
    return text.startswith("{") or text.startswith("[")


def _extract_first_json_object(text: str) -> str | None:
    start_index = text.find("{")
    if start_index == -1:
        return None

    depth = 0
    in_string = False
    escape = False

    for index in range(start_index, len(text)):
        char = text[index]

        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
            continue

        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start_index : index + 1].strip()

    return None
