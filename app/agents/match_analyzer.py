import json
from typing import Any

from app.llm.base import LLMClientProtocol, LLMRequestError
from app.prompts.match_analyzer_prompt import build_messages
from app.schemas import JDAnalysis, MatchAnalysis, StructuredProfile
from app.utils.json_utils import parse_json_output


TOOL_NAME = "submit_match_analysis"
TOOL_DESCRIPTION = (
    "Submit one MatchAnalysis object that matches the schema exactly. "
    "Use only the provided jd_analysis and structured_profile. "
    "Do not invent evidence or user experience. "
    "keyword_coverage must be a JSON object. "
    "optimization_strategy must be a JSON object. "
    "Do not stringify nested objects. "
    "For example, do not return "
    "`\"optimization_strategy\": \"{...}\"` or "
    "`\"keyword_coverage\": \"{...}\"`. "
    "Do not wrap the payload inside another object such as "
    "`{\"match_analysis\": ...}`. The function arguments themselves must be "
    "the MatchAnalysis object."
)


def build_match_analyzer_tools() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": TOOL_NAME,
                "description": TOOL_DESCRIPTION,
                "parameters": MatchAnalysis.model_json_schema(),
            },
        }
    ]


def _balance_json_delimiters(value: str) -> str:
    stack: list[str] = []
    in_string = False
    escaped = False

    for char in value:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            stack.append("}")
        elif char == "[":
            stack.append("]")
        elif char in {"}", "]"} and stack and stack[-1] == char:
            stack.pop()

    if not stack:
        return value
    return value + "".join(reversed(stack))


def _parse_object_like_string(value: str) -> dict[str, Any] | None:
    stripped_value = value.strip()
    if not stripped_value:
        return None

    parse_attempts = [stripped_value]
    repaired_value = _balance_json_delimiters(stripped_value)
    if repaired_value != stripped_value:
        parse_attempts.append(repaired_value)

    current_value: Any
    for candidate in parse_attempts:
        current_value = candidate
        for _ in range(2):
            if not isinstance(current_value, str) or not current_value.strip():
                break

            try:
                current_value = parse_json_output(current_value)
            except Exception:
                break

            if isinstance(current_value, dict):
                return current_value

    return None


def _coerce_object_field(payload: dict[str, Any], field_name: str) -> None:
    value = payload.get(field_name)
    if not isinstance(value, str) or not value.strip():
        return

    parsed_value = _parse_object_like_string(value)
    if parsed_value is not None:
        payload[field_name] = parsed_value


def _validate_match_analysis_payload(payload: dict[str, Any]) -> MatchAnalysis:
    normalized_payload = dict(payload)
    _coerce_object_field(normalized_payload, "keyword_coverage")
    _coerce_object_field(normalized_payload, "optimization_strategy")
    result = MatchAnalysis.model_validate(normalized_payload)
    MatchAnalysis.model_validate_json(result.model_dump_json())
    return result


def analyze_match(
    llm: LLMClientProtocol,
    jd_analysis: JDAnalysis,
    structured_profile: StructuredProfile,
) -> MatchAnalysis:
    messages = build_messages(
        jd_analysis=json.dumps(jd_analysis.model_dump(), ensure_ascii=False, indent=2),
        structured_profile=json.dumps(structured_profile.model_dump(), ensure_ascii=False, indent=2),
    )
    result = llm.chat_with_tools(
        messages=messages,
        tools=build_match_analyzer_tools(),
        tool_choice={
            "type": "function",
            "function": {"name": TOOL_NAME},
        },
    )
    matching_tool_calls = [tool_call for tool_call in result.tool_calls if tool_call.name == TOOL_NAME]
    if not matching_tool_calls:
        raise LLMRequestError(
            "MatchAnalyzer tool call missing: model did not submit "
            f"the required `{TOOL_NAME}` arguments."
        )

    parsed_output = parse_json_output(matching_tool_calls[0].arguments)
    return _validate_match_analysis_payload(parsed_output)
