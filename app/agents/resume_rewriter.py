import json
import re

from app.llm.base import LLMClientProtocol
from app.prompts.resume_rewriter_prompt import build_messages
from app.schemas import (
    ChangeLogItem,
    JDAnalysis,
    MatchAnalysis,
    OptimizeResumeRequest,
    RewriteContext,
    RewriteJDFocus,
    RewriteMaterialCard,
    ResumeRewriteResult,
    StructuredProfile,
)
from app.utils.json_utils import parse_json_output


ALLOWED_CHANGE_LOG_KEYS = {"before", "after", "reason", "evidence", "risk_level"}
SECTION_LIMITS = {
    "project_experience": 3,
    "internship_experience": 2,
    "research_experience": 1,
    "other_materials": 2,
}


def _extract_keywords(*values: str | None) -> list[str]:
    text = "\n".join(value for value in values if value)
    if not text.strip():
        return []

    matches = re.findall(r"[A-Za-z0-9][A-Za-z0-9_\-./+#]*|[\u4e00-\u9fff]{2,}", text)
    keywords: list[str] = []
    seen: set[str] = set()

    for match in matches:
        normalized = match.strip()
        key = normalized.lower()
        if len(normalized) < 2:
            continue
        if key in seen:
            continue
        seen.add(key)
        keywords.append(normalized)

    return keywords[:20]


def _stringify_resume_value(value: object, level: int = 1) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        lines: list[str] = []
        for item in value:
            rendered = _stringify_resume_value(item, level=level)
            if not rendered:
                continue
            if "\n" in rendered:
                lines.append(rendered)
            else:
                lines.append(f"- {rendered}")
        return "\n".join(lines).strip()
    if isinstance(value, dict):
        lines = []
        heading_level = min(max(level, 1), 4)
        for key, nested_value in value.items():
            rendered = _stringify_resume_value(nested_value, level=level + 1)
            if not rendered:
                continue
            lines.append(f"{'#' * heading_level} {key}")
            lines.append(rendered)
        return "\n\n".join(lines).strip()
    return str(value).strip()


def _normalize_change_log_item(item: object) -> dict[str, object] | None:
    if not isinstance(item, dict):
        return None

    normalized = {
        key: value
        for key, value in item.items()
        if key in ALLOWED_CHANGE_LOG_KEYS
    }
    section = str(item.get("section") or item.get("title") or item.get("category") or "").strip()
    if section and not normalized.get("reason"):
        normalized["reason"] = section
    if not normalized.get("after"):
        normalized["after"] = str(item.get("after") or item.get("change") or section or "").strip()
    if not normalized.get("reason"):
        normalized["reason"] = "Resume wording adjusted to better align with the JD."
    if not normalized.get("risk_level"):
        normalized["risk_level"] = "low"
    if normalized.get("risk_level") not in {"low", "medium", "high"}:
        normalized["risk_level"] = "medium"

    return normalized if normalized.get("after") else None


def _normalize_rewrite_output(parsed_output: object) -> object:
    if not isinstance(parsed_output, dict):
        return parsed_output

    normalized = dict(parsed_output)

    if "optimized_resume" in normalized and not isinstance(normalized["optimized_resume"], str):
        normalized["optimized_resume"] = _stringify_resume_value(normalized["optimized_resume"])

    change_log = normalized.get("change_log")
    if isinstance(change_log, list):
        normalized_change_log = [
            item
            for item in (_normalize_change_log_item(change) for change in change_log)
            if item is not None
        ]
        normalized["change_log"] = normalized_change_log

    return normalized


def _build_jd_focus(jd_analysis: JDAnalysis) -> RewriteJDFocus:
    return RewriteJDFocus(
        target_role=jd_analysis.target_role,
        seniority=jd_analysis.seniority,
        top_responsibilities=jd_analysis.core_responsibilities[:3],
        top_required_skills=jd_analysis.required_skills[:5],
        top_keywords=jd_analysis.keywords[:10],
        hidden_expectations=jd_analysis.hidden_expectations[:3],
    )


def _candidate_cards(
    structured_profile: StructuredProfile,
    risk_constraints: list[str],
) -> list[tuple[str, str, str, list[str], list[str]]]:
    cards: list[tuple[str, str, str, list[str], list[str]]] = []

    for project in structured_profile.project_experience:
        cards.append(
            (
                project.name,
                "project_experience",
                " ".join(
                    filter(
                        None,
                        [
                            project.name,
                            project.description,
                            project.my_contribution,
                            " ".join(project.highlights),
                            " ".join(project.technologies),
                        ],
                    )
                ),
                project.highlights[:3],
                risk_constraints,
            )
        )

    for research in structured_profile.research_experience:
        cards.append(
            (
                research.title,
                "research_experience",
                " ".join(
                    filter(
                        None,
                        [
                            research.title,
                            research.description,
                            " ".join(research.highlights),
                            research.role,
                        ],
                    )
                ),
                research.highlights[:3],
                risk_constraints,
            )
        )

    for internship in structured_profile.internship_experience:
        cards.append(
            (
                internship.company,
                "internship_experience",
                " ".join(
                    filter(
                        None,
                        [
                            internship.company,
                            internship.position,
                            internship.description,
                            " ".join(internship.highlights),
                        ],
                    )
                ),
                internship.highlights[:3],
                risk_constraints,
            )
        )

    for work in structured_profile.work_experience:
        cards.append(
            (
                work.company,
                "internship_experience",
                " ".join(
                    filter(
                        None,
                        [
                            work.company,
                            work.position,
                            work.description,
                            " ".join(work.highlights),
                        ],
                    )
                ),
                work.highlights[:3],
                risk_constraints,
            )
        )

    for social in structured_profile.social_experience:
        cards.append(
            (
                social.organization,
                "social_experience",
                " ".join(
                    filter(
                        None,
                        [
                            social.organization,
                            social.position,
                            social.description,
                            " ".join(social.highlights),
                        ],
                    )
                ),
                social.highlights[:2],
                risk_constraints,
            )
        )

    for award in structured_profile.awards[:3]:
        cards.append(
            (
                award.name,
                "awards",
                " ".join(filter(None, [award.name, award.level, award.year])),
                [award.name],
                risk_constraints,
            )
        )

    for competition in structured_profile.competitions[:3]:
        cards.append(
            (
                competition.name,
                "other_materials",
                " ".join(
                    filter(
                        None,
                        [
                            competition.name,
                            competition.level,
                            competition.year,
                            competition.result,
                        ],
                    )
                ),
                [competition.name],
                risk_constraints,
            )
        )

    for certificate in structured_profile.certificates[:3]:
        cards.append(
            (
                certificate.name,
                "other_materials",
                " ".join(
                    filter(
                        None,
                        [
                            certificate.name,
                            certificate.issuer,
                            certificate.issue_time,
                        ],
                    )
                ),
                [certificate.name],
                risk_constraints,
            )
        )

    return cards


def _weighted_match_score(
    text: str,
    title: str,
    source_type: str,
    required_skill_keywords: set[str],
    jd_keywords: set[str],
    matched_point_keywords: set[str],
    material_keywords: set[str],
) -> tuple[int, list[str]]:
    text_lower = text.lower()
    title_lower = title.lower()

    matched_labels: list[str] = []
    score = 0

    def apply_weight(keywords: set[str], weight: int) -> None:
        nonlocal score
        for keyword in keywords:
            if keyword in text_lower:
                score += weight
                matched_labels.append(keyword)
                if keyword in title_lower:
                    score += 2
                if source_type == "project_experience" and keyword in title_lower:
                    score += 1

    apply_weight(required_skill_keywords, 3)
    apply_weight(jd_keywords, 2)
    apply_weight(matched_point_keywords, 2)
    apply_weight(material_keywords, 1)

    unique_labels = list(dict.fromkeys(matched_labels))
    return score, unique_labels[:8]


def _group_scored_cards(
    scored_cards: list[tuple[int, RewriteMaterialCard]]
) -> dict[str, list[RewriteMaterialCard]]:
    grouped: dict[str, list[tuple[int, RewriteMaterialCard]]] = {
        "project_experience": [],
        "internship_experience": [],
        "research_experience": [],
        "other_materials": [],
    }

    for score, card in scored_cards:
        group_name = card.source_type
        if group_name in {"awards", "competitions", "certificates", "social_experience"}:
            group_name = "other_materials"
        grouped.setdefault(group_name, []).append((score, card))

    selected: dict[str, list[RewriteMaterialCard]] = {}
    for group_name, cards in grouped.items():
        cards.sort(key=lambda item: (-item[0], item[1].title))
        selected[group_name] = [
            card for _, card in cards[: SECTION_LIMITS.get(group_name, 2)]
        ]

    return selected


def build_rewrite_context(
    jd_analysis: JDAnalysis,
    structured_profile: StructuredProfile,
    match_analysis: MatchAnalysis,
) -> RewriteContext:
    jd_focus = _build_jd_focus(jd_analysis)
    required_skill_keywords = {
        keyword.lower()
        for text in jd_analysis.required_skills
        for keyword in _extract_keywords(text)
    }
    jd_keywords = {
        keyword.lower()
        for text in jd_analysis.keywords
        for keyword in _extract_keywords(text)
    }
    matched_point_keywords = {
        keyword.lower()
        for text in match_analysis.matched_points
        for keyword in _extract_keywords(text)
    }
    material_keywords = {
        keyword.lower()
        for text in match_analysis.material_can_add
        for keyword in _extract_keywords(text)
    }

    risk_constraints = match_analysis.risk_points[:5]
    scored_cards: list[tuple[int, RewriteMaterialCard]] = []

    for title, source_type, text, highlights, avoid_overclaim in _candidate_cards(
        structured_profile,
        risk_constraints,
    ):
        score, matched = _weighted_match_score(
            text=text,
            title=title,
            source_type=source_type,
            required_skill_keywords=required_skill_keywords,
            jd_keywords=jd_keywords,
            matched_point_keywords=matched_point_keywords,
            material_keywords=material_keywords,
        )
        if score <= 0:
            continue

        scored_cards.append(
            (
                score,
                RewriteMaterialCard(
                title=title,
                source_type=source_type,
                relevance=matched[:6],
                must_include=highlights[:3] or _extract_keywords(text)[:3],
                optional_include=_extract_keywords(text)[3:6],
                avoid_overclaim=avoid_overclaim[:3],
                ),
            )
        )

    selected_by_group = _group_scored_cards(scored_cards)

    supporting_materials = list(
        dict.fromkeys(match_analysis.material_can_add)
    )[:5]

    return RewriteContext(
        jd_focus=jd_focus,
        selected_projects=selected_by_group.get("project_experience", []),
        selected_internships=selected_by_group.get("internship_experience", []),
        selected_research=selected_by_group.get("research_experience", []),
        selected_other_materials=selected_by_group.get("other_materials", []),
        section_limits=SECTION_LIMITS,
        supporting_materials=supporting_materials,
        risk_constraints=risk_constraints,
        writing_strategy=match_analysis.optimization_strategy,
    )


def _contains_section_heading(resume_text: str, labels: list[str]) -> bool:
    for label in labels:
        pattern = rf"(?im)^\s*(?:#+\s*)?{re.escape(label)}\s*[:：]?\s*$"
        if re.search(pattern, resume_text):
            return True
    return False


def _count_present_titles(resume_text: str, cards: list[RewriteMaterialCard]) -> int:
    resume_text_lower = resume_text.lower()
    return sum(1 for card in cards if card.title.lower() in resume_text_lower)


def _append_structure_warning(
    result: ResumeRewriteResult,
    after: str,
    reason: str,
) -> None:
    result.change_log.append(
        ChangeLogItem(
            before=None,
            after=after,
            reason=reason,
            evidence="Post-generation structure validation",
            risk_level="medium",
        )
    )


def _validate_resume_structure(
    result: ResumeRewriteResult,
    rewrite_context: RewriteContext,
) -> ResumeRewriteResult:
    resume_text = result.optimized_resume

    if rewrite_context.selected_internships and not _contains_section_heading(
        resume_text,
        ["实习经历", "工作经历", "Internship Experience", "Work Experience"],
    ):
        _append_structure_warning(
            result,
            "Missing internship/work experience section.",
            "The rewrite selected internship/work materials but the final resume did not clearly separate them.",
        )

    if rewrite_context.selected_projects and not _contains_section_heading(
        resume_text,
        ["项目经历", "Project Experience", "Projects"],
    ):
        _append_structure_warning(
            result,
            "Missing project experience section.",
            "The rewrite selected project materials but the final resume did not clearly separate them.",
        )

    project_count = _count_present_titles(resume_text, rewrite_context.selected_projects)
    if project_count > SECTION_LIMITS["project_experience"]:
        _append_structure_warning(
            result,
            "Project section may include too many projects.",
            "Project experience should be limited to the highest-relevance selected projects.",
        )

    internship_count = _count_present_titles(resume_text, rewrite_context.selected_internships)
    if internship_count > SECTION_LIMITS["internship_experience"]:
        _append_structure_warning(
            result,
            "Internship/work section may include too many roles.",
            "Internship/work experience should be limited to the highest-relevance selected items.",
        )

    return result


def rewrite_resume(
    llm: LLMClientProtocol,
    request: OptimizeResumeRequest,
    jd_analysis: JDAnalysis,
    structured_profile: StructuredProfile,
    match_analysis: MatchAnalysis,
) -> ResumeRewriteResult:
    request_meta = {
        "target_language": request.target_language,
        "resume_style": request.resume_style,
        "output_format": request.output_format,
        "position_level": request.position_level,
    }
    rewrite_context = build_rewrite_context(
        jd_analysis=jd_analysis,
        structured_profile=structured_profile,
        match_analysis=match_analysis,
    )
    messages = build_messages(
        request_meta=json.dumps(request_meta, ensure_ascii=False, indent=2),
        rewrite_context=json.dumps(rewrite_context.model_dump(), ensure_ascii=False, indent=2),
    )
    raw_output = llm.chat(messages)
    parsed_output = parse_json_output(raw_output)
    normalized_output = _normalize_rewrite_output(parsed_output)
    result = ResumeRewriteResult.model_validate(normalized_output)
    return _validate_resume_structure(result, rewrite_context)
