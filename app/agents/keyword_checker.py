from app.schemas import JDAnalysis


def check_keyword_coverage(
    optimized_resume: str,
    jd_analysis: JDAnalysis,
) -> dict:
    resume_text = optimized_resume.lower()

    required_skills_covered, required_skills_missing = _split_keywords_by_coverage(
        resume_text,
        jd_analysis.required_skills,
    )
    keywords_covered, keywords_missing = _split_keywords_by_coverage(
        resume_text,
        jd_analysis.keywords,
    )

    return {
        "required_skills": {
            "covered": required_skills_covered,
            "missing": required_skills_missing,
        },
        "keywords": {
            "covered": keywords_covered,
            "missing": keywords_missing,
        },
        "summary": {
            "required_skills_covered_count": len(required_skills_covered),
            "required_skills_missing_count": len(required_skills_missing),
            "keywords_covered_count": len(keywords_covered),
            "keywords_missing_count": len(keywords_missing),
        },
    }


def _split_keywords_by_coverage(resume_text: str, keywords: list[str]) -> tuple[list[str], list[str]]:
    covered: list[str] = []
    missing: list[str] = []

    for keyword in keywords:
        normalized_keyword = keyword.strip()
        if not normalized_keyword:
            continue

        if normalized_keyword.lower() in resume_text:
            covered.append(normalized_keyword)
        else:
            missing.append(normalized_keyword)

    return covered, missing
