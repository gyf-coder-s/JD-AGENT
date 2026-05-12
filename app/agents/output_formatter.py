from copy import deepcopy
from typing import Any

from app.schemas import (
    ChangeLogItem,
    JDAnalysis,
    MatchAnalysis,
    OptimizationResult,
    StructuredProfile,
)


def format_output(
    structured_profile: StructuredProfile,
    jd_analysis: JDAnalysis,
    match_analysis: MatchAnalysis,
    optimized_resume: str,
    change_log: list[ChangeLogItem],
    follow_up_questions: list[str],
    keyword_result: dict[str, Any] | None = None,
) -> OptimizationResult:
    final_match_analysis = match_analysis.model_copy(deep=True)

    if keyword_result is not None:
        merged_keyword_coverage = deepcopy(final_match_analysis.keyword_coverage)
        merged_keyword_coverage.update(keyword_result)
        final_match_analysis.keyword_coverage = merged_keyword_coverage

    return OptimizationResult(
        structured_profile=structured_profile,
        jd_analysis=jd_analysis,
        match_analysis=final_match_analysis,
        optimized_resume=optimized_resume,
        change_log=change_log,
        follow_up_questions=follow_up_questions,
    )
