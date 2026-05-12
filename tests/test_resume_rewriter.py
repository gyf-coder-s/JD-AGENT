import pytest
from pydantic import ValidationError

from app.agents.resume_rewriter import build_rewrite_context, rewrite_resume
from app.schemas import (
    JDAnalysis,
    MatchAnalysis,
    OptimizeResumeRequest,
    ResumeRewriteResult,
    StructuredProfile,
)
from app.utils.json_utils import JSONParseError


class MockLLM:
    def __init__(self, response: str) -> None:
        self.response = response
        self.calls: list[dict[str, object]] = []

    def chat(self, messages: list[dict[str, str]], temperature: float | None = None) -> str:
        self.calls.append({"messages": messages, "temperature": temperature})
        return self.response


def build_request() -> OptimizeResumeRequest:
    return OptimizeResumeRequest(
        job_description="Backend engineer JD",
        current_resume="Current resume content",
        experience_materials_raw="Raw materials content",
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
        skills=["Python", "FastAPI"],
        project_experience=[
            {
                "name": "Resume Agent",
                "description": "Built FastAPI APIs with Python backend services",
                "technologies": ["Python", "FastAPI"],
            }
        ],
        evidence_map=[
            {
                "field_path": "project_experience[0].description",
                "extracted_value": "Built APIs",
                "source_text": "Built APIs for Resume Agent",
                "confidence": 0.95,
            }
        ],
    )


def build_match_analysis() -> MatchAnalysis:
    return MatchAnalysis(
        matched_points=["Has Python backend experience"],
        material_can_add=["FastAPI project details"],
        optimization_strategy={"focus": "Highlight backend API work"},
    )


def test_rewrite_resume_returns_resume_rewrite_result_from_mock_llm() -> None:
    llm_response = """```json
    {
      "optimized_resume": "# Optimized Resume\\n- Built FastAPI services",
      "change_log": [
        {
          "before": "Built backend service",
          "after": "Built FastAPI services",
          "reason": "Closer to JD requirement",
          "evidence": "Built APIs for Resume Agent",
          "risk_level": "low"
        }
      ]
    }
    ```"""
    mock_llm = MockLLM(llm_response)

    result = rewrite_resume(
        llm=mock_llm,
        request=build_request(),
        jd_analysis=build_jd_analysis(),
        structured_profile=build_structured_profile(),
        match_analysis=build_match_analysis(),
    )

    assert isinstance(result, ResumeRewriteResult)
    assert result.optimized_resume.startswith("# Optimized Resume")
    assert result.change_log[0].after == "Built FastAPI services"
    assert len(mock_llm.calls) == 1
    assert mock_llm.calls[0]["temperature"] is None

    sent_messages = mock_llm.calls[0]["messages"]
    assert isinstance(sent_messages, list)
    assert sent_messages[0]["role"] == "system"
    assert sent_messages[1]["role"] == "user"
    assert "Backend Engineer" in sent_messages[1]["content"]
    assert "Resume Agent" in sent_messages[1]["content"]
    assert "Current resume content" not in sent_messages[1]["content"]
    assert "Raw materials content" not in sent_messages[1]["content"]
    assert "rewrite_context" in sent_messages[1]["content"]


def test_rewrite_resume_normalizes_object_resume_and_extra_change_log_keys() -> None:
    llm_response = """{
      "optimized_resume": {
        "基本信息": {
          "姓名": "张三",
          "求职方向": "后端开发实习生"
        },
        "项目经历": [
          "使用 FastAPI 构建后端接口",
          "使用 Pydantic 做数据校验"
        ]
      },
      "change_log": [
        {
          "section": "项目经历强化",
          "before": "做过后端项目",
          "after": "使用 FastAPI 构建后端接口",
          "reason": "更贴近 JD 技能要求",
          "evidence": "Resume Agent project",
          "risk_level": "low"
        }
      ]
    }"""
    mock_llm = MockLLM(llm_response)

    result = rewrite_resume(
        llm=mock_llm,
        request=build_request(),
        jd_analysis=build_jd_analysis(),
        structured_profile=build_structured_profile(),
        match_analysis=build_match_analysis(),
    )

    assert isinstance(result.optimized_resume, str)
    assert "# 基本信息" in result.optimized_resume
    assert "## 姓名" in result.optimized_resume
    assert "使用 FastAPI 构建后端接口" in result.optimized_resume
    assert result.change_log[0].after == "使用 FastAPI 构建后端接口"
    assert not hasattr(result.change_log[0], "section")


def test_rewrite_resume_raises_json_parse_error_for_invalid_json() -> None:
    mock_llm = MockLLM('{"optimized_resume": ')

    with pytest.raises(JSONParseError):
        rewrite_resume(
            llm=mock_llm,
            request=build_request(),
            jd_analysis=build_jd_analysis(),
            structured_profile=build_structured_profile(),
            match_analysis=build_match_analysis(),
        )


def test_rewrite_resume_raises_validation_error_for_invalid_structure() -> None:
    llm_response = """{
      "change_log": []
    }"""
    mock_llm = MockLLM(llm_response)

    with pytest.raises(ValidationError):
        rewrite_resume(
            llm=mock_llm,
            request=build_request(),
            jd_analysis=build_jd_analysis(),
            structured_profile=build_structured_profile(),
            match_analysis=build_match_analysis(),
        )


def test_build_rewrite_context_groups_selected_materials() -> None:
    context = build_rewrite_context(
        jd_analysis=build_jd_analysis(),
        structured_profile=build_structured_profile(),
        match_analysis=build_match_analysis(),
    )

    assert context.jd_focus.target_role == "Backend Engineer"
    assert context.selected_projects
    assert context.selected_projects[0].title == "Resume Agent"
    assert context.section_limits["project_experience"] == 3
    assert context.section_limits["internship_experience"] == 2
    assert context.supporting_materials == ["FastAPI project details"]
    assert context.writing_strategy["focus"] == "Highlight backend API work"


def test_build_rewrite_context_ranks_higher_scored_material_first() -> None:
    structured_profile = StructuredProfile(
        skills=["Python", "FastAPI", "Docker"],
        project_experience=[
            {
                "name": "High Match API Project",
                "description": "Python FastAPI backend API project",
                "technologies": ["Python", "FastAPI"],
                "highlights": ["Built backend APIs"],
            },
            {
                "name": "Low Match Docker Practice",
                "description": "Docker compose practice",
                "technologies": ["Docker"],
                "highlights": ["Basic container setup"],
            },
        ],
    )

    match_analysis = MatchAnalysis(
        matched_points=["Has Python backend experience"],
        material_can_add=["Docker practice"],
        optimization_strategy={"focus": "Highlight backend API work"},
    )

    context = build_rewrite_context(
        jd_analysis=build_jd_analysis(),
        structured_profile=structured_profile,
        match_analysis=match_analysis,
    )

    assert len(context.selected_projects) >= 2
    assert context.selected_projects[0].title == "High Match API Project"


def test_build_rewrite_context_groups_projects_and_internships_separately() -> None:
    structured_profile = StructuredProfile(
        skills=["Python", "FastAPI", "Docker"],
        project_experience=[
            {
                "name": "High Match API Project",
                "description": "Python FastAPI backend API project",
                "technologies": ["Python", "FastAPI"],
                "highlights": ["Built backend APIs"],
            },
            {
                "name": "Second API Project",
                "description": "Backend API service with Python",
                "technologies": ["Python"],
                "highlights": ["Built API service"],
            },
            {
                "name": "Third API Project",
                "description": "FastAPI backend platform",
                "technologies": ["FastAPI"],
                "highlights": ["Built platform APIs"],
            },
            {
                "name": "Fourth API Project",
                "description": "Python backend API tool",
                "technologies": ["Python"],
                "highlights": ["Built backend tool"],
            },
        ],
        internship_experience=[
            {
                "company": "High Match Backend Internship",
                "position": "Backend Intern",
                "description": "Python FastAPI API development",
                "highlights": ["Maintained backend APIs"],
            },
            {
                "company": "Second Backend Internship",
                "position": "Backend Intern",
                "description": "Python backend API maintenance",
                "highlights": ["Maintained API modules"],
            },
            {
                "company": "Third Backend Internship",
                "position": "Backend Intern",
                "description": "Backend service support",
                "highlights": ["Supported backend services"],
            },
        ],
    )

    context = build_rewrite_context(
        jd_analysis=build_jd_analysis(),
        structured_profile=structured_profile,
        match_analysis=build_match_analysis(),
    )

    assert len(context.selected_projects) == 3
    assert len(context.selected_internships) == 2
    assert all(card.source_type == "project_experience" for card in context.selected_projects)
    assert all(card.source_type == "internship_experience" for card in context.selected_internships)
