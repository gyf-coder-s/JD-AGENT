from app.agents.output_formatter import format_output
from app.schemas import (
    ChangeLogItem,
    JDAnalysis,
    MatchAnalysis,
    OptimizationResult,
    StructuredProfile,
)


def build_structured_profile() -> StructuredProfile:
    return StructuredProfile(
        skills=["Python", "FastAPI"],
        project_experience=[{"name": "Resume Agent"}],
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


def build_match_analysis() -> MatchAnalysis:
    return MatchAnalysis(
        matched_points=["Has Python backend experience"],
        weak_points=["FastAPI emphasis is weak"],
        material_can_add=["FastAPI project details"],
        missing_information=["No deployment evidence"],
        risk_points=["Do not claim AWS experience"],
        keyword_coverage={"existing": {"covered": ["python"]}},
        optimization_strategy={"focus": "Highlight API work"},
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


def test_format_output_returns_optimization_result() -> None:
    result = format_output(
        structured_profile=build_structured_profile(),
        jd_analysis=build_jd_analysis(),
        match_analysis=build_match_analysis(),
        optimized_resume="# Optimized Resume\n- Built FastAPI APIs",
        change_log=build_change_log(),
        follow_up_questions=["Can you confirm deployment experience?"],
        keyword_result={"required_skills": {"covered": ["Python"], "missing": ["FastAPI"]}},
    )

    assert isinstance(result, OptimizationResult)
    assert result.structured_profile.skills == ["Python", "FastAPI"]
    assert result.optimized_resume.startswith("# Optimized Resume")
    assert result.change_log[0].after == "Built FastAPI APIs"
    assert result.follow_up_questions == ["Can you confirm deployment experience?"]


def test_format_output_merges_keyword_result_into_match_analysis() -> None:
    result = format_output(
        structured_profile=build_structured_profile(),
        jd_analysis=build_jd_analysis(),
        match_analysis=build_match_analysis(),
        optimized_resume="optimized resume",
        change_log=build_change_log(),
        follow_up_questions=[],
        keyword_result={
            "required_skills": {"covered": ["Python"], "missing": ["FastAPI"]},
            "keywords": {"covered": ["backend"], "missing": ["api"]},
        },
    )

    assert result.match_analysis.keyword_coverage == {
        "existing": {"covered": ["python"]},
        "required_skills": {"covered": ["Python"], "missing": ["FastAPI"]},
        "keywords": {"covered": ["backend"], "missing": ["api"]},
    }


def test_format_output_keeps_match_analysis_when_keyword_result_is_none() -> None:
    original_match_analysis = build_match_analysis()

    result = format_output(
        structured_profile=build_structured_profile(),
        jd_analysis=build_jd_analysis(),
        match_analysis=original_match_analysis,
        optimized_resume="optimized resume",
        change_log=build_change_log(),
        follow_up_questions=[],
        keyword_result=None,
    )

    assert result.match_analysis.keyword_coverage == {"existing": {"covered": ["python"]}}
    assert original_match_analysis.keyword_coverage == {"existing": {"covered": ["python"]}}
