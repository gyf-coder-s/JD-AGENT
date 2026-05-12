from app.agents.keyword_checker import check_keyword_coverage
from app.schemas import JDAnalysis


def build_jd_analysis() -> JDAnalysis:
    return JDAnalysis(
        target_role="Backend Engineer",
        seniority="mid",
        core_responsibilities=["Build APIs"],
        required_skills=["Python", "FastAPI", "Docker"],
        preferred_skills=["AWS"],
        keywords=["backend", "api", "microservices"],
        hidden_expectations=["ownership"],
    )


def test_check_keyword_coverage_returns_covered_and_missing_keywords() -> None:
    optimized_resume = """
    Backend Engineer
    Built Python and FastAPI API services for internal platforms.
    """

    result = check_keyword_coverage(
        optimized_resume=optimized_resume,
        jd_analysis=build_jd_analysis(),
    )

    assert result["required_skills"]["covered"] == ["Python", "FastAPI"]
    assert result["required_skills"]["missing"] == ["Docker"]
    assert result["keywords"]["covered"] == ["backend", "api"]
    assert result["keywords"]["missing"] == ["microservices"]


def test_check_keyword_coverage_is_case_insensitive() -> None:
    optimized_resume = "python FASTAPI backend API"

    result = check_keyword_coverage(
        optimized_resume=optimized_resume,
        jd_analysis=build_jd_analysis(),
    )

    assert result["required_skills"]["covered"] == ["Python", "FastAPI"]
    assert result["keywords"]["covered"] == ["backend", "api"]


def test_check_keyword_coverage_returns_summary_counts() -> None:
    optimized_resume = "Python backend"

    result = check_keyword_coverage(
        optimized_resume=optimized_resume,
        jd_analysis=build_jd_analysis(),
    )

    assert result["summary"] == {
        "required_skills_covered_count": 1,
        "required_skills_missing_count": 2,
        "keywords_covered_count": 1,
        "keywords_missing_count": 2,
    }
