import json

import pytest
from pydantic import ValidationError

from app.agents.truthfulness_guard import (
    TOOL_NAME,
    build_truthfulness_context,
    check_truthfulness,
)
from app.llm.base import LLMChatResult, LLMToolCall
from app.schemas import ChangeLogItem, StructuredProfile, TruthfulnessCheckResult
from app.utils.json_utils import JSONParseError


class MockLLM:
    def __init__(self, tool_arguments: str, tool_name: str = TOOL_NAME) -> None:
        self.tool_arguments = tool_arguments
        self.tool_name = tool_name
        self.calls: list[dict[str, object]] = []

    def chat_with_tools(
        self,
        messages: list[dict[str, str]],
        tools: list[dict[str, object]],
        tool_choice: str | dict[str, object] | None = "auto",
        temperature: float | None = None,
    ) -> LLMChatResult:
        self.calls.append(
            {
                "messages": messages,
                "tools": tools,
                "tool_choice": tool_choice,
                "temperature": temperature,
            }
        )
        return LLMChatResult(
            content="",
            tool_calls=[
                LLMToolCall(
                    id="call_1",
                    name=self.tool_name,
                    arguments=self.tool_arguments,
                )
            ],
            finish_reason="tool_calls",
        )


def build_structured_profile() -> StructuredProfile:
    return StructuredProfile(
        skills=["Python", "FastAPI"],
        project_experience=[{"name": "Resume Agent", "description": "Built APIs"}],
        evidence_map=[
            {
                "field_path": "project_experience[0].description",
                "extracted_value": "Built APIs",
                "source_text": "Built APIs for Resume Agent",
                "confidence": 0.95,
            }
        ],
    )


def build_change_log() -> list[ChangeLogItem]:
    return [
        ChangeLogItem(
            before="Built backend service",
            after="Built FastAPI APIs",
            reason="Closer to JD requirement",
            evidence="Built APIs for Resume Agent",
            risk_level="low",
        )
    ]


def test_check_truthfulness_returns_truthfulness_check_result_from_mock_llm() -> None:
    llm_response = """```json
    {
      "optimized_resume": "# Optimized Resume\\n- Built APIs for Resume Agent",
      "change_log": [
        {
          "before": "Built backend service",
          "after": "Built FastAPI APIs",
          "reason": "Closer to JD requirement",
          "evidence": "Built APIs for Resume Agent",
          "risk_level": "low"
        }
      ],
      "follow_up_questions": [
        "Can you confirm whether deployment was part of this project?"
      ],
      "risk_points": [
        "Do not claim deployment ownership without evidence"
      ]
    }
    ```"""
    mock_llm = MockLLM(llm_response)

    result = check_truthfulness(
        llm=mock_llm,
        draft_resume="# Draft Resume\n- Built FastAPI APIs",
        current_resume="Current resume mentions Resume Agent.",
        experience_materials_raw="Built APIs for Resume Agent.",
        structured_profile=build_structured_profile(),
        change_log=build_change_log(),
    )

    assert isinstance(result, TruthfulnessCheckResult)
    assert result.optimized_resume.startswith("# Optimized Resume")
    assert result.follow_up_questions == [
        "Can you confirm whether deployment was part of this project?"
    ]
    assert result.risk_points == ["Do not claim deployment ownership without evidence"]
    assert len(mock_llm.calls) == 1
    assert mock_llm.calls[0]["temperature"] is None

    sent_messages = mock_llm.calls[0]["messages"]
    assert isinstance(sent_messages, list)
    assert sent_messages[0]["role"] == "system"
    assert sent_messages[1]["role"] == "user"
    assert "truthfulness_context" in sent_messages[1]["content"]
    assert "Current resume mentions Resume Agent." not in sent_messages[1]["content"]
    assert "Built APIs for Resume Agent." in sent_messages[1]["content"]

    sent_tools = mock_llm.calls[0]["tools"]
    assert isinstance(sent_tools, list)
    assert sent_tools[0]["function"]["name"] == TOOL_NAME
    assert "optimized_resume" in sent_tools[0]["function"]["parameters"]["properties"]
    assert mock_llm.calls[0]["tool_choice"] == {
        "type": "function",
        "function": {"name": TOOL_NAME},
    }


def test_check_truthfulness_raises_json_parse_error_for_invalid_json() -> None:
    mock_llm = MockLLM('{"optimized_resume": ')

    with pytest.raises(JSONParseError):
        check_truthfulness(
            llm=mock_llm,
            draft_resume="draft",
            current_resume="resume",
            experience_materials_raw="materials",
            structured_profile=build_structured_profile(),
            change_log=build_change_log(),
        )


def test_check_truthfulness_raises_validation_error_for_invalid_structure() -> None:
    llm_response = """{
      "follow_up_questions": []
    }"""
    mock_llm = MockLLM(llm_response)

    with pytest.raises(ValidationError):
        check_truthfulness(
            llm=mock_llm,
            draft_resume="draft",
            current_resume="resume",
            experience_materials_raw="materials",
            structured_profile=build_structured_profile(),
            change_log=build_change_log(),
        )


def test_check_truthfulness_rejects_extra_top_level_keys() -> None:
    llm_response = """{
      "optimized_resume": "ok",
      "change_log": [],
      "follow_up_questions": [],
      "risk_points": [],
      "truthfulness_score": 0.8
    }"""
    mock_llm = MockLLM(llm_response)

    with pytest.raises(ValidationError):
        check_truthfulness(
            llm=mock_llm,
            draft_resume="draft",
            current_resume="resume",
            experience_materials_raw="materials",
            structured_profile=build_structured_profile(),
            change_log=build_change_log(),
        )


def test_build_truthfulness_context_compresses_into_keywords_and_cards() -> None:
    context = build_truthfulness_context(
        current_resume="Current resume mentions Resume Agent and Python.",
        experience_materials_raw=(
            "Resume Agent project used FastAPI and built APIs.\n"
            "Internship involved Python scripts and API maintenance.\n"
            "Docker compose was used in deployment practice."
        ),
        structured_profile=build_structured_profile(),
        change_log=build_change_log(),
    )

    assert context.changed_claims
    assert context.changed_claims[0].keywords
    assert "FastAPI" in context.changed_claims[0].keywords
    assert context.evidence_cards
    assert context.source_snippets
    assert any("Built APIs" in card.evidence_hint for card in context.evidence_cards)
    assert any("FastAPI" in snippet.keywords for snippet in context.source_snippets)


def test_check_truthfulness_sends_compressed_truthfulness_context() -> None:
    llm_response = json.dumps(
        {
            "optimized_resume": "ok",
            "change_log": [],
            "follow_up_questions": [],
            "risk_points": [],
        },
        ensure_ascii=False,
    )
    mock_llm = MockLLM(llm_response)

    check_truthfulness(
        llm=mock_llm,
        draft_resume="# Draft Resume\n- Built FastAPI APIs",
        current_resume="Current resume mentions Resume Agent and Python.",
        experience_materials_raw=(
            "Resume Agent project used FastAPI and built APIs.\n"
            "Internship involved Python scripts and API maintenance."
        ),
        structured_profile=build_structured_profile(),
        change_log=build_change_log(),
    )

    sent_user_message = mock_llm.calls[0]["messages"][1]["content"]
    assert "truthfulness_context" in sent_user_message
    assert "changed_claims" in sent_user_message
    assert "evidence_cards" in sent_user_message
    assert "source_snippets" in sent_user_message
    assert "experience_materials_raw:" not in sent_user_message
    assert "structured_profile:" not in sent_user_message
