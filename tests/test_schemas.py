import pytest
from pydantic import ValidationError

from app.schemas import (
    ChangeLogItem,
    JDAnalysis,
    MatchAnalysis,
    OptimizationResult,
    OptimizeResumeRequest,
    StructuredProfile,
)


def build_valid_request_kwargs() -> dict:
    return {
        "job_description": "Backend engineer JD",
        "current_resume": "Current resume content",
        "experience_materials_raw": "Raw experience materials",
        "target_language": "zh",
        "resume_style": "balanced",
        "output_format": "markdown",
        "position_level": "auto",
        "constraints": {},
    }


def test_optimize_resume_request_required_fields_cannot_be_empty() -> None:
    fields_to_test = [
        "job_description",
        "current_resume",
        "experience_materials_raw",
    ]

    for field_name in fields_to_test:
        payload = build_valid_request_kwargs()
        payload[field_name] = "   "

        with pytest.raises(ValidationError):
            OptimizeResumeRequest(**payload)


def test_optimize_resume_request_accepts_valid_input() -> None:
    request = OptimizeResumeRequest(**build_valid_request_kwargs())

    assert request.job_description == "Backend engineer JD"
    assert request.resume_style == "balanced"
    assert request.output_format == "markdown"


def test_optimization_result_contains_required_output_fields() -> None:
    result = OptimizationResult(
        structured_profile=StructuredProfile(),
        jd_analysis=JDAnalysis(
            target_role="Backend Engineer",
            seniority="mid",
            core_responsibilities=["Build APIs"],
            required_skills=["Python"],
            preferred_skills=["FastAPI"],
            keywords=["backend"],
            hidden_expectations=["ownership"],
        ),
        match_analysis=MatchAnalysis(),
        optimized_resume="# Optimized Resume",
        change_log=[
            ChangeLogItem(
                after="Improved project bullet",
                reason="Closer to JD requirement",
            )
        ],
        follow_up_questions=["Can you confirm deployment experience?"],
    )

    dumped = result.model_dump()

    assert "structured_profile" in dumped
    assert "optimized_resume" in dumped
    assert "change_log" in dumped
    assert "follow_up_questions" in dumped


def test_structured_profile_rejects_alias_keys_in_nested_objects() -> None:
    with pytest.raises(ValidationError):
        StructuredProfile(
            project_experience=[
                {
                    "project_name": "Resume Agent",
                    "description": "Built backend APIs",
                }
            ]
        )
