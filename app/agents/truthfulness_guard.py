import json
import re
from typing import Any

from app.llm.base import LLMClientProtocol, LLMRequestError
from app.prompts.truthfulness_guard_prompt import build_messages
from app.schemas import (
    ChangeLogItem,
    StructuredProfile,
    TruthfulnessChangedClaim,
    TruthfulnessCheckResult,
    TruthfulnessContext,
    TruthfulnessEvidenceCard,
    TruthfulnessSourceSnippet,
)
from app.utils.json_utils import parse_json_output


TOOL_NAME = "submit_truthfulness_check"
TOOL_DESCRIPTION = (
    "Submit one TruthfulnessCheckResult object that matches the schema exactly. "
    "optimized_resume must be a string. "
    "follow_up_questions must be a list of strings. "
    "Use only the canonical top-level keys defined by the schema. "
    "Do not output extra keys such as truthfulness_score, verdict, "
    "critical_issues, verified_items, needs_evidence, or removed_items. "
    "Do not wrap the payload inside another object such as "
    "`{\"truthfulness_check\": ...}`. The function arguments themselves must be "
    "the TruthfulnessCheckResult object."
)


def build_truthfulness_guard_tools() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": TOOL_NAME,
                "description": TOOL_DESCRIPTION,
                "parameters": TruthfulnessCheckResult.model_json_schema(),
            },
        }
    ]


def _validate_truthfulness_check_payload(payload: dict[str, Any]) -> TruthfulnessCheckResult:
    result = TruthfulnessCheckResult.model_validate(payload)
    TruthfulnessCheckResult.model_validate_json(result.model_dump_json())
    return result


RISK_KEYWORD_CANDIDATES = [
    "主导",
    "独立负责",
    "独立完成",
    "优化",
    "部署",
    "上线",
    "生产环境",
    "精通",
    "架构设计",
    "owner",
    "lead",
    "owned",
    "optimiz",
    "deploy",
    "production",
]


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


def _extract_risk_keywords(*values: str | None) -> list[str]:
    text = "\n".join(value for value in values if value).lower()
    found: list[str] = []
    for keyword in RISK_KEYWORD_CANDIDATES:
        if keyword.lower() in text and keyword not in found:
            found.append(keyword)
    return found


def _candidate_texts(structured_profile: StructuredProfile) -> list[tuple[str, str, str]]:
    candidates: list[tuple[str, str, str]] = []

    for project in structured_profile.project_experience:
        topic = project.name
        text = " ".join(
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
        )
        candidates.append(("project_experience", topic, text))

    for research in structured_profile.research_experience:
        topic = research.title
        text = " ".join(
            filter(
                None,
                [
                    research.title,
                    research.role,
                    research.institution,
                    research.description,
                    " ".join(research.highlights),
                ],
            )
        )
        candidates.append(("research_experience", topic, text))

    for internship in structured_profile.internship_experience:
        topic = internship.company
        text = " ".join(
            filter(
                None,
                [
                    internship.company,
                    internship.position,
                    internship.description,
                    " ".join(internship.highlights),
                ],
            )
        )
        candidates.append(("internship_experience", topic, text))

    for work in structured_profile.work_experience:
        topic = work.company
        text = " ".join(
            filter(
                None,
                [
                    work.company,
                    work.position,
                    work.description,
                    " ".join(work.highlights),
                ],
            )
        )
        candidates.append(("work_experience", topic, text))

    for award in structured_profile.awards:
        topic = award.name
        text = " ".join(filter(None, [award.name, award.level, award.year]))
        candidates.append(("awards", topic, text))

    for competition in structured_profile.competitions:
        topic = competition.name
        text = " ".join(filter(None, [competition.name, competition.level, competition.year, competition.result]))
        candidates.append(("competitions", topic, text))

    for social in structured_profile.social_experience:
        topic = social.organization
        text = " ".join(
            filter(
                None,
                [
                    social.organization,
                    social.position,
                    social.description,
                    " ".join(social.highlights),
                ],
            )
        )
        candidates.append(("social_experience", topic, text))

    for evidence in structured_profile.evidence_map:
        topic = evidence.field_path
        text = " ".join(filter(None, [evidence.field_path, evidence.extracted_value, evidence.source_text]))
        candidates.append(("evidence_map", topic, text))

    if structured_profile.skills:
        skill_text = " ".join(structured_profile.skills)
        candidates.append(("skills", "skills", skill_text))

    return candidates


def _build_changed_claims(change_log: list[ChangeLogItem]) -> list[TruthfulnessChangedClaim]:
    claims: list[TruthfulnessChangedClaim] = []
    for item in change_log:
        claims.append(
            TruthfulnessChangedClaim(
                after=item.after,
                reason=item.reason,
                evidence=item.evidence,
                keywords=_extract_keywords(item.after, item.reason, item.evidence),
                risk_keywords=_extract_risk_keywords(item.after, item.reason, item.evidence),
            )
        )
    return claims


def _build_evidence_cards(
    structured_profile: StructuredProfile,
    changed_claims: list[TruthfulnessChangedClaim],
    max_cards: int = 8,
) -> list[TruthfulnessEvidenceCard]:
    claim_keywords = {keyword.lower() for claim in changed_claims for keyword in claim.keywords}
    cards: list[TruthfulnessEvidenceCard] = []

    for source_type, topic, text in _candidate_texts(structured_profile):
        if not text.strip():
            continue
        text_lower = text.lower()
        matched_keywords = [keyword for keyword in claim_keywords if keyword in text_lower]
        if not matched_keywords:
            continue

        cards.append(
            TruthfulnessEvidenceCard(
                topic=topic,
                keywords=_extract_keywords(text)[:8],
                claims_supported=matched_keywords[:6],
                source_type=source_type,
                evidence_hint=text[:180],
            )
        )
        if len(cards) >= max_cards:
            break

    return cards


def _build_source_snippets(
    experience_materials_raw: str,
    changed_claims: list[TruthfulnessChangedClaim],
    max_snippets: int = 8,
) -> list[TruthfulnessSourceSnippet]:
    lines = [line.strip() for line in experience_materials_raw.splitlines() if line.strip()]
    claim_keywords = {keyword.lower() for claim in changed_claims for keyword in claim.keywords}
    snippets: list[TruthfulnessSourceSnippet] = []

    for line in lines:
        line_lower = line.lower()
        matched_keywords = [keyword for keyword in claim_keywords if keyword in line_lower]
        if not matched_keywords:
            continue

        snippets.append(
            TruthfulnessSourceSnippet(
                topic=line[:30],
                keywords=_extract_keywords(line)[:8],
                snippet=line[:180],
            )
        )
        if len(snippets) >= max_snippets:
            break

    return snippets


def build_truthfulness_context(
    current_resume: str,
    experience_materials_raw: str,
    structured_profile: StructuredProfile,
    change_log: list[ChangeLogItem],
) -> TruthfulnessContext:
    changed_claims = _build_changed_claims(change_log)
    evidence_cards = _build_evidence_cards(structured_profile, changed_claims)
    source_snippets = _build_source_snippets(experience_materials_raw, changed_claims)

    supported_keywords = list(
        dict.fromkeys(
            keyword
            for card in evidence_cards
            for keyword in card.keywords
        )
    )[:30]

    risk_keywords = list(
        dict.fromkeys(
            keyword
            for claim in changed_claims
            for keyword in claim.risk_keywords
        )
    )

    return TruthfulnessContext(
        changed_claims=changed_claims,
        current_resume_keywords=_extract_keywords(current_resume)[:20],
        supported_keywords=supported_keywords,
        evidence_cards=evidence_cards,
        source_snippets=source_snippets,
        risk_keywords=risk_keywords,
    )


def check_truthfulness(
    llm: LLMClientProtocol,
    draft_resume: str,
    current_resume: str,
    experience_materials_raw: str,
    structured_profile: StructuredProfile,
    change_log: list[ChangeLogItem],
) -> TruthfulnessCheckResult:
    truthfulness_context = build_truthfulness_context(
        current_resume=current_resume,
        experience_materials_raw=experience_materials_raw,
        structured_profile=structured_profile,
        change_log=change_log,
    )
    messages = build_messages(
        draft_resume=draft_resume,
        change_log=json.dumps(
            [item.model_dump() for item in change_log],
            ensure_ascii=False,
            indent=2,
        ),
        truthfulness_context=json.dumps(
            truthfulness_context.model_dump(),
            ensure_ascii=False,
            indent=2,
        ),
    )
    result = llm.chat_with_tools(
        messages=messages,
        tools=build_truthfulness_guard_tools(),
        tool_choice={
            "type": "function",
            "function": {"name": TOOL_NAME},
        },
    )
    matching_tool_calls = [tool_call for tool_call in result.tool_calls if tool_call.name == TOOL_NAME]
    if not matching_tool_calls:
        raise LLMRequestError(
            "TruthfulnessGuard tool call missing: model did not submit "
            f"the required `{TOOL_NAME}` arguments."
        )

    parsed_output = parse_json_output(matching_tool_calls[0].arguments)
    return _validate_truthfulness_check_payload(parsed_output)
