import pytest
from pydantic import ValidationError

from app.agents.material_structurer import TOOL_NAME, structure_materials
from app.llm.base import LLMChatResult, LLMToolCall
from app.schemas import StructuredProfile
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


def test_structure_materials_returns_structured_profile_from_mock_llm() -> None:
    llm_response = """{
      "education": [{"school": "Test University"}],
      "skills": ["Python", "FastAPI"],
      "project_experience": [
        {"name": "Resume Agent", "description": "Built backend service"}
      ],
      "research_experience": [],
      "internship_experience": [],
      "work_experience": [],
      "awards": [],
      "competitions": [],
      "social_experience": [],
      "certificates": [],
      "courses": ["Machine Learning"],
      "self_evaluation": "Strong backend foundation",
      "uncertain_information": ["Graduation date unclear"],
      "evidence_map": [
        {
          "field_path": "project_experience[0].name",
          "extracted_value": "Resume Agent",
          "source_text": "Built Resume Agent backend service",
          "confidence": 0.95
        }
      ]
    }"""
    mock_llm = MockLLM(llm_response)

    result = structure_materials(
        llm=mock_llm,
        current_resume="Current resume mentions Python and backend work.",
        experience_materials_raw="Built Resume Agent backend service with FastAPI.",
    )

    assert isinstance(result, StructuredProfile)
    assert result.skills == ["Python", "FastAPI"]
    assert result.project_experience[0].name == "Resume Agent"
    assert result.evidence_map[0].field_path == "project_experience[0].name"
    assert len(mock_llm.calls) == 1
    assert mock_llm.calls[0]["temperature"] is None

    sent_messages = mock_llm.calls[0]["messages"]
    assert isinstance(sent_messages, list)
    assert sent_messages[0]["role"] == "system"
    assert sent_messages[1]["role"] == "user"
    assert "Current resume mentions Python" in sent_messages[1]["content"]
    assert "Built Resume Agent backend service with FastAPI." in sent_messages[1]["content"]

    sent_tools = mock_llm.calls[0]["tools"]
    assert isinstance(sent_tools, list)
    assert sent_tools[0]["function"]["name"] == TOOL_NAME
    assert "evidence_map" in sent_tools[0]["function"]["parameters"]["properties"]
    assert mock_llm.calls[0]["tool_choice"] == {
        "type": "function",
        "function": {"name": TOOL_NAME},
    }


def test_structure_materials_accepts_json_code_block_tool_arguments() -> None:
    llm_response = """```json
    {
      "education": [{"school": "Test University"}],
      "skills": ["Python", "FastAPI"],
      "project_experience": [
        {"name": "Resume Agent", "description": "Built backend service"}
      ],
      "research_experience": [],
      "internship_experience": [],
      "work_experience": [],
      "awards": [],
      "competitions": [],
      "social_experience": [],
      "certificates": [],
      "courses": ["Machine Learning"],
      "self_evaluation": "Strong backend foundation",
      "uncertain_information": ["Graduation date unclear"],
      "evidence_map": [
        {
          "field_path": "project_experience[0].name",
          "extracted_value": "Resume Agent",
          "source_text": "Built Resume Agent backend service",
          "confidence": 0.95
        }
      ]
    }
    ```"""
    mock_llm = MockLLM(llm_response)

    result = structure_materials(
        llm=mock_llm,
        current_resume="Current resume mentions Python and backend work.",
        experience_materials_raw="Built Resume Agent backend service with FastAPI.",
    )

    assert isinstance(result, StructuredProfile)
    assert result.skills == ["Python", "FastAPI"]


def test_structure_materials_keeps_trusted_self_evaluation_evidence_without_backfill() -> None:
    llm_response = """{
      "education": [],
      "skills": ["Python"],
      "project_experience": [],
      "research_experience": [],
      "internship_experience": [],
      "work_experience": [],
      "awards": [],
      "competitions": [],
      "social_experience": [],
      "certificates": [],
      "courses": [],
      "self_evaluation": null,
      "uncertain_information": [],
      "evidence_map": [
        {
          "field_path": "self_evaluation",
          "extracted_value": "Curious and execution-oriented.",
          "source_text": "Curious and execution-oriented.",
          "confidence": 0.9
        }
      ]
    }"""
    mock_llm = MockLLM(llm_response)

    result = structure_materials(
        llm=mock_llm,
        current_resume="resume",
        experience_materials_raw="materials",
    )

    assert result.self_evaluation is None
    assert len(result.evidence_map) == 1
    assert result.evidence_map[0].field_path == "self_evaluation"


def test_structure_materials_drops_untrusted_self_evaluation_evidence_without_backfill() -> None:
    llm_response = """{
      "education": [],
      "skills": ["Python"],
      "project_experience": [],
      "research_experience": [],
      "internship_experience": [],
      "work_experience": [],
      "awards": [],
      "competitions": [],
      "social_experience": [],
      "certificates": [],
      "courses": [],
      "self_evaluation": null,
      "uncertain_information": [],
      "evidence_map": [
        {
          "field_path": "self_evaluation",
          "extracted_value": "重点不是生成得更像，而是不能编造",
          "source_text": "项目里自己总结过一句话：重点不是生成得更像，而是不能编造",
          "confidence": 0.9
        }
      ]
    }"""
    mock_llm = MockLLM(llm_response)

    result = structure_materials(
        llm=mock_llm,
        current_resume="resume",
        experience_materials_raw="materials",
    )

    assert result.self_evaluation is None
    assert result.evidence_map == []


def test_structure_materials_normalizes_single_item_list_field_paths() -> None:
    llm_response = """{
      "education": [
        {
          "school": "Test University"
        }
      ],
      "skills": ["Python"],
      "project_experience": [],
      "research_experience": [],
      "internship_experience": [],
      "work_experience": [],
      "awards": [],
      "competitions": [],
      "social_experience": [],
      "certificates": [],
      "courses": [],
      "self_evaluation": null,
      "uncertain_information": [],
      "evidence_map": [
        {
          "field_path": "education.school",
          "extracted_value": "Test University",
          "source_text": "Test University",
          "confidence": 0.95
        }
      ]
    }"""
    mock_llm = MockLLM(llm_response)

    result = structure_materials(
        llm=mock_llm,
        current_resume="resume",
        experience_materials_raw="materials",
    )

    assert result.evidence_map[0].field_path == "education[0].school"


def test_structure_materials_raises_json_parse_error_for_invalid_json() -> None:
    mock_llm = MockLLM('{"education": ')

    with pytest.raises(JSONParseError):
        structure_materials(
            llm=mock_llm,
            current_resume="resume",
            experience_materials_raw="materials",
        )


def test_structure_materials_raises_validation_error_for_invalid_profile() -> None:
    llm_response = """{
      "skills": ["Python"],
      "evidence_map": [
        {
          "field_path": "skills[0]",
          "source_text": "Python"
        }
      ]
    }"""
    mock_llm = MockLLM(llm_response)

    with pytest.raises(ValidationError):
        structure_materials(
            llm=mock_llm,
            current_resume="resume",
            experience_materials_raw="materials",
        )
