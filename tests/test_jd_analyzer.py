import pytest
from pydantic import ValidationError

from app.agents.jd_analyzer import analyze_jd
from app.schemas import JDAnalysis
from app.utils.json_utils import JSONParseError


class MockLLM:
    def __init__(self, response: str) -> None:
        self.response = response
        self.calls: list[dict[str, object]] = []

    def chat(self, messages: list[dict[str, str]], temperature: float | None = None) -> str:
        self.calls.append({"messages": messages, "temperature": temperature})
        return self.response


def test_analyze_jd_returns_jd_analysis_from_mock_llm() -> None:
    llm_response = """```json
    {
      "target_role": "Backend Engineer",
      "seniority": "mid",
      "core_responsibilities": ["Build and maintain APIs", "Collaborate with product teams"],
      "required_skills": ["Python", "FastAPI"],
      "preferred_skills": ["Docker", "AWS"],
      "keywords": ["backend", "api", "python"],
      "hidden_expectations": ["ownership", "communication"]
    }
    ```"""
    mock_llm = MockLLM(llm_response)

    result = analyze_jd(
        llm=mock_llm,
        job_description="Looking for a Backend Engineer with Python and FastAPI experience.",
    )

    assert isinstance(result, JDAnalysis)
    assert result.target_role == "Backend Engineer"
    assert result.seniority == "mid"
    assert result.required_skills == ["Python", "FastAPI"]
    assert result.hidden_expectations == ["ownership", "communication"]
    assert len(mock_llm.calls) == 1
    assert mock_llm.calls[0]["temperature"] is None

    sent_messages = mock_llm.calls[0]["messages"]
    assert isinstance(sent_messages, list)
    assert sent_messages[0]["role"] == "system"
    assert sent_messages[1]["role"] == "user"
    assert "Looking for a Backend Engineer" in sent_messages[1]["content"]


def test_analyze_jd_raises_json_parse_error_for_invalid_json() -> None:
    mock_llm = MockLLM('{"target_role": ')

    with pytest.raises(JSONParseError):
        analyze_jd(
            llm=mock_llm,
            job_description="Backend engineer JD",
        )


def test_analyze_jd_raises_validation_error_for_missing_required_fields() -> None:
    llm_response = """{
      "target_role": "Backend Engineer",
      "required_skills": ["Python"]
    }"""
    mock_llm = MockLLM(llm_response)

    with pytest.raises(ValidationError):
        analyze_jd(
            llm=mock_llm,
            job_description="Backend engineer JD",
        )
