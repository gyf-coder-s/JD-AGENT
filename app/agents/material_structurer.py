import asyncio
from collections.abc import Callable
from typing import Any

from app.llm.base import LLMClientProtocol, LLMRequestError
from app.prompts.material_structurer_prompt import build_messages
from app.schemas import StructuredProfile
from app.utils.cache_utils import build_cache_key, get_cache_value, set_cache_value
from app.utils.json_utils import parse_json_output


TOOL_NAME = "submit_structured_profile"
CACHE_NAMESPACE = "structured_profile"
CACHE_TTL_SECONDS = 2 * 60 * 60
TOOL_DESCRIPTION = (
    "Submit one StructuredProfile object that matches the schema exactly. "
    "Use only the canonical field names defined by the schema. "
    "Do not use aliases such as `project_name` instead of `name`, "
    "`my_role` instead of `role`, or any extra keys outside the schema. "
    "Do not wrap the payload inside another object such as "
    "`{\"structured_profile\": ...}`. The function arguments themselves must be "
    "the StructuredProfile object. "
    "Do not invent facts."
)


def build_material_structurer_tools() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": TOOL_NAME,
                "description": TOOL_DESCRIPTION,
                "parameters": StructuredProfile.model_json_schema(),
            },
        }
    ]


LIST_FIELD_NAMES = {
    "education",
    "project_experience",
    "research_experience",
    "internship_experience",
    "work_experience",
    "awards",
    "competitions",
    "social_experience",
    "certificates",
}


SELF_EVALUATION_POSITIVE_MARKERS = {
    "自我评价",
    "个人评价",
    "个人总结",
    "自我介绍",
    "个人特质",
    "认真负责",
    "学习能力",
    "沟通能力",
    "执行力",
    "责任心",
    "抗压能力",
    "团队合作",
    "自驱",
    "curious",
    "responsible",
    "execution-oriented",
    "learning ability",
    "communication",
    "teamwork",
    "self-driven",
}

SELF_EVALUATION_NEGATIVE_MARKERS = {
    "项目",
    "系统",
    "模块",
    "接口",
    "部署",
    "实验",
    "检索",
    "召回",
    "重排",
    "训练",
    "课题",
    "开发",
    "服务",
    "数据库",
    "docker",
    "fastapi",
    "rag",
}


def _normalize_field_path(field_path: str, payload: dict[str, Any]) -> str:
    if "[" in field_path:
        return field_path

    top_level, separator, remainder = field_path.partition(".")
    if not separator or top_level not in LIST_FIELD_NAMES:
        return field_path

    items = payload.get(top_level)
    if isinstance(items, list) and len(items) == 1:
        return f"{top_level}[0].{remainder}"

    return field_path


def _looks_like_self_evaluation_text(text: str) -> bool:
    normalized_text = text.strip()
    if not normalized_text:
        return False

    lowered_text = normalized_text.lower()
    if any(marker in lowered_text for marker in SELF_EVALUATION_NEGATIVE_MARKERS):
        return False

    if any(marker in normalized_text for marker in SELF_EVALUATION_POSITIVE_MARKERS):
        return True

    return False


def _apply_evidence_map_fixes(payload: dict[str, Any]) -> None:
    raw_evidence_map = payload.get("evidence_map")
    if not isinstance(raw_evidence_map, list):
        return

    current_self_evaluation = payload.get("self_evaluation")
    keep_self_evaluation_evidence = isinstance(current_self_evaluation, str) and bool(
        current_self_evaluation.strip()
    )

    filtered_evidence_map: list[dict[str, Any] | Any] = []
    for item in raw_evidence_map:
        if not isinstance(item, dict):
            filtered_evidence_map.append(item)
            continue
        field_path = item.get("field_path")
        if isinstance(field_path, str):
            item["field_path"] = _normalize_field_path(field_path, payload)

        if item.get("field_path") == "self_evaluation" and not keep_self_evaluation_evidence:
            extracted_value = item.get("extracted_value")
            source_text = item.get("source_text")
            candidate_texts = [
                text for text in (extracted_value, source_text) if isinstance(text, str)
            ]
            if not any(_looks_like_self_evaluation_text(text) for text in candidate_texts):
                continue

        filtered_evidence_map.append(item)

    payload["evidence_map"] = filtered_evidence_map


def _normalize_structured_profile_payload(payload: dict[str, Any]) -> dict[str, Any]:
    normalized_payload = dict(payload)
    _apply_evidence_map_fixes(normalized_payload)
    return normalized_payload


def _validate_structured_profile_payload(payload: dict[str, Any]) -> StructuredProfile:
    normalized_payload = _normalize_structured_profile_payload(payload)
    profile = StructuredProfile.model_validate(normalized_payload)
    StructuredProfile.model_validate_json(profile.model_dump_json())
    return profile


def structure_materials(
    llm: LLMClientProtocol,
    current_resume: str,
    experience_materials_raw: str,
) -> StructuredProfile:
    messages = build_messages(
        current_resume=current_resume,
        experience_materials_raw=experience_materials_raw,
    )
    result = llm.chat_with_tools(
        messages=messages,
        tools=build_material_structurer_tools(),
        tool_choice={
            "type": "function",
            "function": {"name": TOOL_NAME},
        },
    )
    matching_tool_calls = [tool_call for tool_call in result.tool_calls if tool_call.name == TOOL_NAME]
    if not matching_tool_calls:
        raise LLMRequestError(
            "MaterialStructurer tool call missing: model did not submit "
            f"the required `{TOOL_NAME}` arguments."
        )

    parsed_output = parse_json_output(matching_tool_calls[0].arguments)
    return _validate_structured_profile_payload(parsed_output)


async def structure_materials_async(
    current_resume: str,
    experience_materials_raw: str,
    llm_factory: Callable[[], LLMClientProtocol],
) -> StructuredProfile:
    cache_key = build_cache_key(
        CACHE_NAMESPACE,
        current_resume,
        experience_materials_raw,
    )
    cached_value = get_cache_value(cache_key)
    if isinstance(cached_value, dict):
        print(f"[cache] hit {CACHE_NAMESPACE}")
        return StructuredProfile.model_validate(cached_value)

    print(f"[cache] miss {CACHE_NAMESPACE}")

    def _run() -> StructuredProfile:
        return structure_materials(
            llm=llm_factory(),
            current_resume=current_resume,
            experience_materials_raw=experience_materials_raw,
        )

    result = await asyncio.to_thread(_run)
    set_cache_value(cache_key, result.model_dump(), ttl_seconds=CACHE_TTL_SECONDS)
    return result
