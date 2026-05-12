from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictBaseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OptimizeResumeRequest(StrictBaseModel):
    job_description: str
    current_resume: str
    experience_materials_raw: str
    target_language: str = "zh"
    resume_style: Literal["conservative", "balanced", "aggressive"] = "balanced"
    output_format: Literal["markdown", "plain_text"] = "markdown"
    position_level: str = "auto"
    constraints: dict[str, Any] = Field(default_factory=dict)

    @field_validator(
        "job_description",
        "current_resume",
        "experience_materials_raw",
        "target_language",
        "position_level",
    )
    @classmethod
    def validate_non_empty_string(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("must not be empty")
        return value


class EvidenceItem(StrictBaseModel):
    field_path: str
    extracted_value: str
    source_text: str
    confidence: float


class EducationItem(StrictBaseModel):
    school: str
    major: str | None = None
    degree: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    gpa: str | None = None
    notable_courses: list[str] = Field(default_factory=list)


class ProjectExperienceItem(StrictBaseModel):
    name: str
    start_time: str | None = None
    end_time: str | None = None
    description: str | None = None
    highlights: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    my_contribution: str | None = None


class ResearchExperienceItem(StrictBaseModel):
    title: str
    start_time: str | None = None
    end_time: str | None = None
    role: str | None = None
    institution: str | None = None
    description: str | None = None
    highlights: list[str] = Field(default_factory=list)


class InternshipExperienceItem(StrictBaseModel):
    company: str
    position: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    description: str | None = None
    highlights: list[str] = Field(default_factory=list)


class WorkExperienceItem(StrictBaseModel):
    company: str
    position: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    description: str | None = None
    highlights: list[str] = Field(default_factory=list)


class AwardItem(StrictBaseModel):
    name: str
    level: str | None = None
    year: str | None = None


class CompetitionItem(StrictBaseModel):
    name: str
    level: str | None = None
    year: str | None = None
    result: str | None = None


class SocialExperienceItem(StrictBaseModel):
    organization: str
    position: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    description: str | None = None
    highlights: list[str] = Field(default_factory=list)


class CertificateItem(StrictBaseModel):
    name: str
    issuer: str | None = None
    issue_time: str | None = None
    expiry_time: str | None = None


class StructuredProfile(StrictBaseModel):
    education: list[EducationItem] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    project_experience: list[ProjectExperienceItem] = Field(default_factory=list)
    research_experience: list[ResearchExperienceItem] = Field(default_factory=list)
    internship_experience: list[InternshipExperienceItem] = Field(default_factory=list)
    work_experience: list[WorkExperienceItem] = Field(default_factory=list)
    awards: list[AwardItem] = Field(default_factory=list)
    competitions: list[CompetitionItem] = Field(default_factory=list)
    social_experience: list[SocialExperienceItem] = Field(default_factory=list)
    certificates: list[CertificateItem] = Field(default_factory=list)
    courses: list[str] = Field(default_factory=list)
    self_evaluation: str | None = None
    uncertain_information: list[str] = Field(default_factory=list)
    evidence_map: list[EvidenceItem] = Field(default_factory=list)


class JDAnalysis(StrictBaseModel):
    target_role: str
    seniority: str
    core_responsibilities: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    hidden_expectations: list[str] = Field(default_factory=list)


class MatchAnalysis(StrictBaseModel):
    matched_points: list[str] = Field(default_factory=list)
    weak_points: list[str] = Field(default_factory=list)
    material_can_add: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    risk_points: list[str] = Field(default_factory=list)
    keyword_coverage: dict[str, Any] = Field(default_factory=dict)
    optimization_strategy: dict[str, Any] = Field(default_factory=dict)


class ChangeLogItem(StrictBaseModel):
    before: str | None = None
    after: str
    reason: str
    evidence: str | None = None
    risk_level: Literal["low", "medium", "high"] = "low"


class ResumeRewriteResult(StrictBaseModel):
    optimized_resume: str
    change_log: list[ChangeLogItem] = Field(default_factory=list)


class RewriteJDFocus(StrictBaseModel):
    target_role: str
    seniority: str
    top_responsibilities: list[str] = Field(default_factory=list)
    top_required_skills: list[str] = Field(default_factory=list)
    top_keywords: list[str] = Field(default_factory=list)
    hidden_expectations: list[str] = Field(default_factory=list)


class RewriteMaterialCard(StrictBaseModel):
    title: str
    source_type: str
    relevance: list[str] = Field(default_factory=list)
    must_include: list[str] = Field(default_factory=list)
    optional_include: list[str] = Field(default_factory=list)
    avoid_overclaim: list[str] = Field(default_factory=list)


class RewriteContext(StrictBaseModel):
    jd_focus: RewriteJDFocus
    selected_projects: list[RewriteMaterialCard] = Field(default_factory=list)
    selected_internships: list[RewriteMaterialCard] = Field(default_factory=list)
    selected_research: list[RewriteMaterialCard] = Field(default_factory=list)
    selected_other_materials: list[RewriteMaterialCard] = Field(default_factory=list)
    section_limits: dict[str, int] = Field(default_factory=dict)
    supporting_materials: list[str] = Field(default_factory=list)
    risk_constraints: list[str] = Field(default_factory=list)
    writing_strategy: dict[str, Any] = Field(default_factory=dict)


class TruthfulnessCheckResult(StrictBaseModel):
    optimized_resume: str
    change_log: list[ChangeLogItem] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    risk_points: list[str] = Field(default_factory=list)


class TruthfulnessChangedClaim(StrictBaseModel):
    after: str
    reason: str
    evidence: str | None = None
    keywords: list[str] = Field(default_factory=list)
    risk_keywords: list[str] = Field(default_factory=list)


class TruthfulnessEvidenceCard(StrictBaseModel):
    topic: str
    keywords: list[str] = Field(default_factory=list)
    claims_supported: list[str] = Field(default_factory=list)
    source_type: str
    evidence_hint: str


class TruthfulnessSourceSnippet(StrictBaseModel):
    topic: str
    keywords: list[str] = Field(default_factory=list)
    snippet: str


class TruthfulnessContext(StrictBaseModel):
    changed_claims: list[TruthfulnessChangedClaim] = Field(default_factory=list)
    current_resume_keywords: list[str] = Field(default_factory=list)
    supported_keywords: list[str] = Field(default_factory=list)
    evidence_cards: list[TruthfulnessEvidenceCard] = Field(default_factory=list)
    source_snippets: list[TruthfulnessSourceSnippet] = Field(default_factory=list)
    risk_keywords: list[str] = Field(default_factory=list)


class OptimizationResult(StrictBaseModel):
    structured_profile: StructuredProfile
    jd_analysis: JDAnalysis
    match_analysis: MatchAnalysis
    optimized_resume: str
    change_log: list[ChangeLogItem]
    follow_up_questions: list[str]
