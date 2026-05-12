from fastapi.testclient import TestClient

import app.main as main_module
from app.llm.base import LLMRequestError
from app.schemas import (
    ChangeLogItem,
    JDAnalysis,
    MatchAnalysis,
    OptimizeResumeRequest,
    OptimizationResult,
    ResumeRewriteResult,
    StructuredProfile,
    TruthfulnessCheckResult,
)
from app.utils.json_utils import JSONParseError


client = TestClient(main_module.app)


def build_request_payload() -> dict:
    return {
        "job_description": "Backend engineer JD",
        "current_resume": "Current resume content",
        "experience_materials_raw": "Raw materials content",
    }


def build_structured_profile() -> StructuredProfile:
    return StructuredProfile(
        skills=["Python", "FastAPI"],
        evidence_map=[
            {
                "field_path": "skills[0]",
                "extracted_value": "Python",
                "source_text": "Python",
                "confidence": 0.95,
            }
        ],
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
        weak_points=["Needs stronger deployment evidence"],
        material_can_add=["FastAPI project details"],
        missing_information=["No deployment evidence"],
        risk_points=["Do not claim AWS experience"],
        optimization_strategy={"focus": "Highlight API work"},
    )


def build_rewrite_result() -> ResumeRewriteResult:
    return ResumeRewriteResult(
        optimized_resume="# Draft Resume\n- Built FastAPI APIs",
        change_log=[
            ChangeLogItem(
                before="Built backend service",
                after="Built FastAPI APIs",
                reason="Closer to JD requirement",
                evidence="Built APIs for Resume Agent",
                risk_level="low",
            )
        ],
    )


def build_truthfulness_result() -> TruthfulnessCheckResult:
    return TruthfulnessCheckResult(
        optimized_resume="# Final Resume\n- Built FastAPI APIs",
        change_log=[
            ChangeLogItem(
                before="Built backend service",
                after="Built FastAPI APIs",
                reason="Closer to JD requirement",
                evidence="Built APIs for Resume Agent",
                risk_level="low",
            )
        ],
        follow_up_questions=["Can you confirm deployment experience?"],
        risk_points=["Do not claim AWS experience"],
    )


def test_health_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_optimize_resume_missing_required_field_returns_422() -> None:
    payload = build_request_payload()
    payload.pop("job_description")

    response = client.post("/optimize_resume", json=payload)

    assert response.status_code == 422
    assert response.json()["error_code"] == "REQUEST_VALIDATION_ERROR"
    assert "message" in response.json()


def test_optimize_resume_returns_complete_result_and_uses_expected_order(monkeypatch) -> None:
    call_order: list[str] = []

    monkeypatch.setattr(main_module, "create_llm_client", lambda: object())

    async def fake_structure_materials_async(current_resume, experience_materials_raw, llm_factory):
        call_order.append("structure_materials")
        return build_structured_profile()

    async def fake_analyze_jd_async(job_description, llm_factory):
        call_order.append("analyze_jd")
        return build_jd_analysis()

    def fake_analyze_match(llm, jd_analysis, structured_profile):
        call_order.append("analyze_match")
        return build_match_analysis()

    def fake_rewrite_resume(llm, request, jd_analysis, structured_profile, match_analysis):
        call_order.append("rewrite_resume")
        assert isinstance(request, OptimizeResumeRequest)
        return build_rewrite_result()

    def fake_check_truthfulness(
        llm,
        draft_resume,
        current_resume,
        experience_materials_raw,
        structured_profile,
        change_log,
    ):
        call_order.append("check_truthfulness")
        return build_truthfulness_result()

    def fake_check_keyword_coverage(optimized_resume, jd_analysis):
        call_order.append("check_keyword_coverage")
        return {"required_skills": {"covered": ["Python"], "missing": ["FastAPI"]}}

    def fake_format_output(
        structured_profile,
        jd_analysis,
        match_analysis,
        optimized_resume,
        change_log,
        follow_up_questions,
        keyword_result,
    ):
        call_order.append("format_output")
        return OptimizationResult(
            structured_profile=structured_profile,
            jd_analysis=jd_analysis,
            match_analysis=match_analysis,
            optimized_resume=optimized_resume,
            change_log=change_log,
            follow_up_questions=follow_up_questions,
        )

    monkeypatch.setattr(main_module, "structure_materials_async", fake_structure_materials_async)
    monkeypatch.setattr(main_module, "analyze_jd_async", fake_analyze_jd_async)
    monkeypatch.setattr(main_module, "analyze_match", fake_analyze_match)
    monkeypatch.setattr(main_module, "rewrite_resume", fake_rewrite_resume)
    monkeypatch.setattr(main_module, "check_truthfulness", fake_check_truthfulness)
    monkeypatch.setattr(main_module, "check_keyword_coverage", fake_check_keyword_coverage)
    monkeypatch.setattr(main_module, "format_output", fake_format_output)

    response = client.post("/optimize_resume", json=build_request_payload())

    assert response.status_code == 200
    body = response.json()
    assert "structured_profile" in body
    assert "optimized_resume" in body
    assert "change_log" in body
    assert "follow_up_questions" in body
    assert body["optimized_resume"] == "# Final Resume\n- Built FastAPI APIs"
    assert set(call_order[:2]) == {
        "structure_materials",
        "analyze_jd",
    }
    assert call_order[2:] == [
        "analyze_match",
        "rewrite_resume",
        "check_truthfulness",
        "check_keyword_coverage",
        "format_output",
    ]


def test_optimize_resume_returns_clear_error_for_json_parse_failure(monkeypatch) -> None:
    monkeypatch.setattr(main_module, "create_llm_client", lambda: object())

    async def fake_structure_materials_async(current_resume, experience_materials_raw, llm_factory):
        raise JSONParseError("Failed to parse JSON output: invalid json", raw_output="bad")

    monkeypatch.setattr(main_module, "structure_materials_async", fake_structure_materials_async)

    response = client.post("/optimize_resume", json=build_request_payload())

    assert response.status_code == 502
    assert response.json() == {
        "error_code": "LLM_JSON_PARSE_ERROR",
        "message": "Failed to parse JSON output: invalid json",
    }


def test_optimize_resume_does_not_expose_api_key_in_error_message(monkeypatch) -> None:
    monkeypatch.setattr(main_module, "create_llm_client", lambda: object())

    async def fake_structure_materials_async(current_resume, experience_materials_raw, llm_factory):
        raise LLMRequestError("LLM request failed: sk-secret-test-key")

    monkeypatch.setattr(main_module, "structure_materials_async", fake_structure_materials_async)

    response = client.post("/optimize_resume", json=build_request_payload())

    assert response.status_code == 502
    assert response.json()["error_code"] == "LLM_REQUEST_ERROR"
    assert "sk-secret-test-key" not in response.json()["message"]
