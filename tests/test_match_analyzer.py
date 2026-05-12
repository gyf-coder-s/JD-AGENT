import pytest
from pydantic import ValidationError

from app.agents.match_analyzer import TOOL_NAME, analyze_match
from app.llm.base import LLMChatResult, LLMToolCall
from app.schemas import JDAnalysis, MatchAnalysis, StructuredProfile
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


def build_jd_analysis() -> JDAnalysis:
    return JDAnalysis(
        target_role="Backend Engineer",
        seniority="mid",
        core_responsibilities=["Build APIs"],
        required_skills=["Python", "FastAPI"],
        preferred_skills=["Docker"],
        keywords=["backend", "api"],
        hidden_expectations=["ownership"],
    )


def build_structured_profile() -> StructuredProfile:
    return StructuredProfile(
        skills=["Python", "FastAPI", "Docker"],
        project_experience=[{"name": "Resume Agent", "technologies": ["FastAPI"]}],
        work_experience=[{"company": "Example Corp"}],
    )


def test_analyze_match_returns_match_analysis_from_mock_llm() -> None:
    llm_response = """```json
    {
      "matched_points": ["Has Python backend experience"],
      "weak_points": ["Current resume underemphasizes FastAPI"],
      "material_can_add": ["FastAPI project details from materials"],
      "missing_information": ["No evidence of large-scale system design"],
      "risk_points": ["Do not claim AWS experience without evidence"],
      "keyword_coverage": {"covered": ["python"], "missing": ["fastapi"]},
      "optimization_strategy": {
        "focus": "Highlight backend API work",
        "remove": ["irrelevant details"]
      }
    }
    ```"""
    mock_llm = MockLLM(llm_response)

    result = analyze_match(
        llm=mock_llm,
        jd_analysis=build_jd_analysis(),
        structured_profile=build_structured_profile(),
    )

    assert isinstance(result, MatchAnalysis)
    assert result.matched_points == ["Has Python backend experience"]
    assert result.material_can_add == ["FastAPI project details from materials"]
    assert result.keyword_coverage["covered"] == ["python"]
    assert len(mock_llm.calls) == 1
    assert mock_llm.calls[0]["temperature"] is None

    sent_messages = mock_llm.calls[0]["messages"]
    assert isinstance(sent_messages, list)
    assert sent_messages[0]["role"] == "system"
    assert sent_messages[1]["role"] == "user"
    assert "Backend Engineer" in sent_messages[1]["content"]
    assert "Resume Agent" in sent_messages[1]["content"]

    sent_tools = mock_llm.calls[0]["tools"]
    assert isinstance(sent_tools, list)
    assert sent_tools[0]["function"]["name"] == TOOL_NAME
    assert "optimization_strategy" in sent_tools[0]["function"]["parameters"]["properties"]
    assert mock_llm.calls[0]["tool_choice"] == {
        "type": "function",
        "function": {"name": TOOL_NAME},
    }


def test_analyze_match_raises_json_parse_error_for_invalid_json() -> None:
    mock_llm = MockLLM('{"matched_points": ')

    with pytest.raises(JSONParseError):
        analyze_match(
            llm=mock_llm,
            jd_analysis=build_jd_analysis(),
            structured_profile=build_structured_profile(),
        )


def test_analyze_match_raises_validation_error_for_invalid_structure() -> None:
    llm_response = """{
      "matched_points": "Has Python backend experience"
    }"""
    mock_llm = MockLLM(llm_response)

    with pytest.raises(ValidationError):
        analyze_match(
            llm=mock_llm,
            jd_analysis=build_jd_analysis(),
            structured_profile=build_structured_profile(),
        )


def test_analyze_match_rejects_extra_top_level_keys() -> None:
    llm_response = """{
      "matched_points": [],
      "weak_points": [],
      "material_can_add": [],
      "missing_information": [],
      "risk_points": [],
      "keyword_coverage": {},
      "optimization_strategy": {},
      "summary": "extra"
    }"""
    mock_llm = MockLLM(llm_response)

    with pytest.raises(ValidationError):
        analyze_match(
            llm=mock_llm,
            jd_analysis=build_jd_analysis(),
            structured_profile=build_structured_profile(),
        )


def test_analyze_match_accepts_stringified_object_fields() -> None:
    llm_response = """{
      "matched_points": [],
      "weak_points": [],
      "material_can_add": [],
      "missing_information": [],
      "risk_points": [],
      "keyword_coverage": "{\\"covered\\": [\\"python\\"], \\"missing\\": []}",
      "optimization_strategy": "{\\"focus\\": \\"Highlight backend API work\\"}"
    }"""
    mock_llm = MockLLM(llm_response)

    result = analyze_match(
        llm=mock_llm,
        jd_analysis=build_jd_analysis(),
        structured_profile=build_structured_profile(),
    )

    assert result.keyword_coverage == {"covered": ["python"], "missing": []}
    assert result.optimization_strategy == {"focus": "Highlight backend API work"}


def test_analyze_match_accepts_truncated_stringified_optimization_strategy() -> None:
    llm_response = """{
      "matched_points": [],
      "weak_points": [],
      "material_can_add": [],
      "missing_information": [],
      "risk_points": [],
      "keyword_coverage": {"covered": ["python"], "missing": []},
      "optimization_strategy": "{\\"resume_structure\\": {\\"priority\\": \\"high\\", \\"advice\\": \\"Reorder sections\\"}"
    }"""
    mock_llm = MockLLM(llm_response)

    result = analyze_match(
        llm=mock_llm,
        jd_analysis=build_jd_analysis(),
        structured_profile=build_structured_profile(),
    )

    assert result.optimization_strategy == {
        "resume_structure": {
            "priority": "high",
            "advice": "Reorder sections",
        }
    }
